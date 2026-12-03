"""Opt-in local machine access. No TCP listener, HA user impersonation or API keys."""
import hmac
import json
import os
import re
import secrets
import socketserver
import stat
from http.server import BaseHTTPRequestHandler
from pathlib import Path

PATH = '/v1/command'
DIR = Path('/config/trc-vk-bridge')
ACTIONS = frozenset({'status', 'current_dialog', 'check_marker', 'inspect_dialog',
                     'read_visible_dialog', 'read_history', 'search_history'})
MAX_BODY = 2048
TOKEN = re.compile(rb'Bearer [0-9a-f]{64}')


def provision(directory):
    # Directory provisioned by the app owner at startup. No public path access.
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('bridge directory missing or unsafe')
    st = directory.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError('bridge directory permissions unsafe')
    p = directory / 'auth.header'
    try:
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, 'wb') as f:
            f.write(b'Authorization: Bearer ' + secrets.token_hex(32).encode('ascii') + b'\n')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise ValueError('bridge credential permissions unsafe')
        raw = f.read(128)
    prefix = b'Authorization: '
    if not raw.startswith(prefix) or not raw.endswith(b'\n') or not TOKEN.fullmatch(raw[len(prefix):-1]):
        raise ValueError('bridge credential invalid')
    return raw[len(prefix):-1]


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(4)
        super().setup()

    def log_message(self, *_):
        pass

    def reply(self, status, data):
        body = json.dumps(data, ensure_ascii=True).encode('ascii')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != PATH:
            return self.reply(404, {'ok': False, 'error': 'unknown_path'})
        auth = self.headers.get_all('Authorization', [])
        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode('latin-1'), self.server.secret):
            return self.reply(403, {'ok': False, 'error': 'bridge_unauthorized'})
        if self.headers.get_all('Content-Type', []) != ['application/json'] or self.headers.get('Transfer-Encoding'):
            return self.reply(415, {'ok': False, 'error': 'json_command_required'})
        sizes = self.headers.get_all('Content-Length', [])
        if len(sizes) != 1 or not re.fullmatch(r'[0-9]{1,4}', sizes[0]) or not 0 < int(sizes[0]) <= MAX_BODY:
            return self.reply(400, {'ok': False, 'error': 'invalid_request_size'})
        try:
            raw = self.rfile.read(int(sizes[0]))
            if len(raw) != int(sizes[0]):
                raise ValueError()
            req = json.loads(raw.decode('utf-8'))
        except (ValueError, OSError):
            return self.reply(400, {'ok': False, 'error': 'invalid_json'})
        if not isinstance(req, dict) or not isinstance(req.get('action'), str) or req['action'] not in self.server.actions:
            return self.reply(403, {'ok': False, 'error': 'bridge_action_not_allowed'})
        try:
            result = self.server.command(req)
        except Exception:
            return self.reply(503, {'ok': False, 'error': 'controller_unavailable'})
        return self.reply(200, result)


class Bridge(socketserver.UnixStreamServer):
    def __init__(self, path, secret, command, *, navigation_enabled=False, search_enabled=False):
        self.actions = ACTIONS | ({'open_dialog'} if navigation_enabled is True else set())
        if navigation_enabled is True and search_enabled is True:
            self.actions |= {'prepare_vk_search', 'read_vk_search_results', 'read_vk_search_candidates', 'diagnose_ui'}
        self.secret = secret
        self.command = command
        super().__init__(str(path), Handler)
        os.chmod(path, 0o600)

    def handle_error(self, *_):
        # Never log request values or credentials.
        pass


def create_bridge(command, directory=DIR, *, navigation_enabled=False, search_enabled=False):
    secret = provision(directory)
    path = directory / 'bridge.sock'
    if path.exists() or path.is_symlink():
        if not stat.S_ISSOCK(path.lstat().st_mode):
            raise ValueError('bridge path is not a socket')
        path.unlink()
    return Bridge(path, secret, command, navigation_enabled=navigation_enabled, search_enabled=search_enabled)
