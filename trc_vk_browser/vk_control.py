"""Restricted command handler for the Supervisor ingress proxy."""

import hmac
import json
import os
import re
import socketserver
import sys
import threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from vk_readonly import Bidi, execute, messenger_url, openable_url, inspect_send_button, inspect_sent_marker
from browser_gate import BrowserGate
from document_intake import DocumentIntake, MAX_INTAKE_BODY
from recovery_owner import OwnerRecoveryCommands, ACTIONS as DOCUMENT_JOB_ACTIONS
from attachment_preview import inspect_attachment
from recipient_search import find_dialog, open_saved_contact
from contacts_book import contact_command
from live_text import owner_text_preflight, owner_structured_history, owner_send_text, owner_send_status, validate as validate_send
from legacy_test_status import ACTIONS as LEGACY_ACTIONS, dispatch as legacy_dispatch

SOCKET = "/run/trc-vk/control.sock"
COMMAND_PATH = "/control/command"
INTAKE_PATH = "/control/document"
MAX_BODY = 2048
USER_ID = re.compile(r"[0-9a-f]{32}")


def configured_user():
    try:
        data = json.loads(Path("/data/options.json").read_text(encoding="utf-8"))
        user = data.get("control_user_id", "") if isinstance(data, dict) else ""
    except (OSError, ValueError):
        return ""
    return user if isinstance(user, str) and USER_ID.fullmatch(user) else ""


def bridge_enabled():
    try:
        return json.loads(Path("/data/options.json").read_text(encoding="utf-8")).get("bridge_enabled") is True
    except (OSError, ValueError, AttributeError):
        return False


def navigation_enabled():
    try:
        options = json.loads(Path("/data/options.json").read_text(encoding="utf-8"))
        return options.get("bridge_enabled") is True and options.get("bridge_navigation_enabled") is True
    except (OSError, ValueError, AttributeError):
        return False


def search_enabled():
    try:
        options = json.loads(Path("/data/options.json").read_text(encoding="utf-8"))
        return all(options.get(flag) is True for flag in ("bridge_enabled", "bridge_navigation_enabled", "bridge_search_enabled"))
    except (OSError, ValueError, AttributeError):
        return False


def dialog_url(value):
    if not isinstance(value, str) or len(value) > 512 or any(c.isspace() for c in value):
        return False
    if not messenger_url(value):
        return False
    parsed = urlparse(value)
    query = parse_qs(parsed.query)
    selectors = [item for key in ("sel", "peer") for item in query.get(key, [])]
    explicit_path = parsed.path.removeprefix("/im/").strip("/")
    return (len(selectors) == 1 and bool(selectors[0])) or (
        not selectors and parsed.path.startswith("/im/") and bool(explicit_path)
    )


def dispatch(request, bidi=Bidi):
    if not isinstance(request, dict):
        return {"ok": False, "error": "invalid_request"}
    action = request.get("action")
    if action in ("inspect_send_button", "inspect_sent_marker"):
        try:
            with bidi() as client:
                return (inspect_send_button if action == "inspect_send_button" else inspect_sent_marker)(client, request)
        except Exception:
            return {"ok": False, "error": "browser_unavailable"}
    if action in ("status", "diagnose_ui", "current_dialog", "list_visible_dialogs"):
        fields = {"action"}
    elif action in ("read_visible_dialog", "open_dialog", "inspect_dialog"):
        fields = {"action", "conversation", "dialog_url"}
    elif action == "check_marker":
        fields = {"action", "conversation", "dialog_url", "marker"}
    elif action == "read_history":
        fields = {"action", "conversation", "dialog_url", "pages"}
    elif action == "search_history":
        fields = {"action", "conversation", "dialog_url", "pages", "query"}
    elif action in ("prepare_vk_search", "read_vk_search_results", "read_vk_search_candidates"):
        fields = {"action", "query"}
    elif action == "prepare_draft":
        fields = {"action", "conversation", "dialog_url", "text"}
    else:
        return {"ok": False, "error": "unsupported_action"}
    if set(request) != fields:
        return {"ok": False, "error": "invalid_request_fields"}

    marker = None
    history_pages = None
    query = None
    if action not in ("status", "diagnose_ui", "prepare_vk_search", "read_vk_search_results", "read_vk_search_candidates", "current_dialog", "list_visible_dialogs"):
        if not dialog_url(request["dialog_url"]):
            return {"ok": False, "error": "dialog_url_required"}
        if action == "open_dialog" and not openable_url(request["dialog_url"]):
            return {"ok": False, "error": "invalid_open_request"}
        label = request["conversation"]
        if not isinstance(label, str) or not label.strip() or len(label) > 200 or any(ord(c) < 32 for c in label):
            return {"ok": False, "error": "conversation_required"}
        if action == "check_marker":
            marker = request["marker"]
            if not isinstance(marker, str) or not marker.strip() or len(marker) > 256 or any(ord(c) < 32 for c in marker):
                return {"ok": False, "error": "invalid_marker"}
            marker = " ".join(marker.split())
        if action in ("read_history", "search_history"):
            history_pages = request["pages"]
            if type(history_pages) is not int or not 1 <= history_pages <= 4:
                return {"ok": False, "error": "invalid_history_request"}
        if action == "search_history":
            query = request["query"]
            if not isinstance(query, str) or not query.strip() or len(query) > 200 or any(ord(c) < 32 for c in query):
                return {"ok": False, "error": "invalid_query"}
            query = " ".join(query.split()).casefold()
        expected_url = request["dialog_url"]
        browser_request = {"action": "inspect_dialog" if action == "inspect_dialog" else "read_visible_dialog",
                           "conversation": label}
        if action == "prepare_draft":
            browser_request = {"action": action, "conversation": label, "text": request["text"]}
    else:
        expected_url = None
        browser_request = request
    try:
        with bidi() as client:
            result = execute(client, browser_request, expected_url=expected_url, marker=marker,
                             history_pages=history_pages, open_dialog=action == "open_dialog")
    except Exception:
        return {"ok": False, "error": "browser_unavailable"}
    if query is None or not result["ok"]:
        return result
    return {
        "ok": True, "conversation": result["conversation"],
        "matches": [
            {"page": page, "text": line}
            for page, text in enumerate(result["pages"], start=1)
            for line in text.splitlines() if query in line.casefold()
        ],
        "pages_scanned": len(result["pages"]),
        "scope": "scrolled_visible_message_log_only", "stop_reason": result["stop_reason"],
    }


def dispatch_owner(request, bidi=Bidi):
    if isinstance(request,dict) and request.get('action')=='owner_contact_open':
        try:
            with bidi() as client:return open_saved_contact(client,request)
        except Exception:return {"ok":False,"error":"browser_unavailable","send_authorized":False}
    if isinstance(request,dict) and request.get('action') in ('owner_contact_lookup','owner_contact_save'):
        return contact_command(request)
    if isinstance(request, dict) and request.get('action') in ('owner_find_dialog','owner_recipient_details','owner_inspect_candidate','owner_inspect_local_candidate'):
        try:
            with bidi() as client:
                return find_dialog(client,request)
        except Exception:
            return {"ok":False,"error":"browser_unavailable","send_authorized":False}
    if isinstance(request, dict) and request.get('action') == 'owner_send_status':
        return owner_send_status(request)
    if isinstance(request, dict) and request.get('action') == 'owner_send_text':
        try: validate_send(request)
        except (ValueError, TypeError):
            return {"ok":False,"error":"invalid_or_unconfirmed_send_request","automatic_retry_allowed":False,"delivery_confirmed":False}
        try:
            with bidi() as client:
                return owner_send_text(client,request)
        except Exception:
            return {"ok":False,"error":"send_result_unverified_check_journal","automatic_retry_allowed":False,"delivery_confirmed":False}
    if isinstance(request, dict) and request.get('action') in ('owner_text_preflight','owner_structured_history'):
        try:
            with bidi() as client:
                return (owner_text_preflight if request['action']=='owner_text_preflight' else owner_structured_history)(client, request)
        except Exception:
            return {"ok": False, "error": "browser_unavailable", "send_authorized": False}
    if isinstance(request, dict) and request.get('action') == 'inspect_attachment':
        try:
            with bidi() as client:
                return inspect_attachment(client, request)
        except Exception:
            return {"ok": False, "error": "browser_unavailable", "send_authorized": False}
    if isinstance(request, dict) and isinstance(request.get('action'), str) and request['action'] in LEGACY_ACTIONS:
        return legacy_dispatch(request)
    return dispatch(request, bidi)


def route_owner_command(gate, recovery_commands, request):
    # Called only behind the configured-owner Ingress header validation.
    # Metadata status/cancel must not contend for the browser session.
    if isinstance(request, dict) and isinstance(request.get('action'), str) and request['action'] in DOCUMENT_JOB_ACTIONS:
        return recovery_commands.dispatch(request)
    return gate.dispatch(dispatch_owner, request)


class CommandHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(4)
        super().setup()

    def log_message(self, *_):
        pass

    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=True).encode("ascii")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path not in (COMMAND_PATH, INTAKE_PATH):
            return self.respond(404, {"ok": False, "error": "unknown_path"})
        user = self.headers.get("X-Remote-User-Id", "")
        if not USER_ID.fullmatch(user) or not hmac.compare_digest(user, self.server.control_user):
            return self.respond(403, {"ok": False, "error": "user_not_authorized"})
        if self.headers.get("X-TRC-Control") != "1" or self.headers.get("Content-Type") != "application/json":
            return self.respond(415, {"ok": False, "error": "json_command_required"})
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length",[])) != 1:
            return self.respond(400, {"ok": False, "error": "invalid_request_size"})
        limit=MAX_INTAKE_BODY if self.path == INTAKE_PATH else MAX_BODY
        length_header = self.headers.get("Content-Length", "")
        if not length_header.isascii() or not length_header.isdecimal() or len(length_header) > len(str(limit)):
            return self.respond(400, {"ok": False, "error": "invalid_request_size"})
        length = int(length_header)
        if not 0 < length <= limit:
            return self.respond(413, {"ok": False, "error": "invalid_request_size"})
        try:
            raw=self.rfile.read(length)
            if len(raw)!=length:raise ValueError("incomplete_body")
            body = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError):
            return self.respond(400, {"ok": False, "error": "invalid_json"})
        if self.path == INTAKE_PATH:
            return self.respond(200, self.server.intake.dispatch(body))
        self.respond(200, self.server.command(body))


class ControlServer(socketserver.UnixStreamServer):
    def __init__(self, path, user, command=dispatch):
        self.control_user = user
        self.command = command
        self.intake = DocumentIntake()
        super().__init__(path, CommandHandler)

    def server_close(self):
        self.intake.close()
        super().server_close()

    def handle_error(self, request, client_address):
        # A client may close the connection before receiving the response.
        # Avoid emitting request values or browser results to the app log.
        print("TRC VK control connection closed before completion", file=sys.stderr)


if __name__ == "__main__":
    if sys.argv[1:] == ["--configured-user"]:
        print(configured_user())
    elif sys.argv[1:] == ["--bridge-enabled"]:
        print("true" if bridge_enabled() else "false")
    elif sys.argv[1:] == ["--navigation-enabled"]:
        print("true" if navigation_enabled() else "false")
    elif sys.argv[1:] == ["--search-enabled"]:
        print("true" if search_enabled() else "false")
    elif len(sys.argv) in (2, 3, 4, 5) and USER_ID.fullmatch(sys.argv[1]) and sys.argv[2:] in ([], ["--enable-bridge"], ["--enable-bridge", "--enable-navigation"], ["--enable-bridge", "--enable-navigation", "--enable-search"]):
        os.umask(0o077)
        browser_gate = BrowserGate()
        recovery_commands = OwnerRecoveryCommands(sys.argv[1])

        def serialized(request):
            return browser_gate.dispatch(dispatch, request)

        def serialized_owner(request):
            return route_owner_command(browser_gate, recovery_commands, request)

        with ControlServer(SOCKET, sys.argv[1], command=serialized_owner) as server:
            os.chmod(SOCKET, 0o660)
            bridge = None
            if "--enable-bridge" in sys.argv[2:]:
                try:
                    from vk_bridge import create_bridge
                    bridge = create_bridge(serialized, navigation_enabled="--enable-navigation" in sys.argv[2:], search_enabled="--enable-search" in sys.argv[2:])
                    threading.Thread(target=bridge.serve_forever, daemon=True).start()
                    print("TRC VK local bridge ready; navigation=%s search=%s" % ("--enable-navigation" in sys.argv[2:], "--enable-search" in sys.argv[2:]), flush=True)
                except (OSError, ValueError):
                    print("TRC VK local bridge unavailable; Ingress unchanged", file=sys.stderr)
            try:
                server.serve_forever()
            finally:
                if bridge is not None:
                    bridge.shutdown()
                    bridge.server_close()
    else:
        raise SystemExit("TRC VK control requires a configured Home Assistant user")
