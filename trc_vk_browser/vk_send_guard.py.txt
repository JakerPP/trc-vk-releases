"""Offline candidate: persistent send orchestration. No VK/HTTP/bridge adapter.
Use one private journal per VK account. Owner approval is a separate local action,
never exposed through the machine bridge. No automatic retries after reservation.
"""
from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import time
import uuid
from typing import Protocol
from urllib.parse import urlsplit
import re


class SendBlocked(Exception):
    """Reason code only; never include message contents in logs."""


def valid_url(value):
    # Deliberately support only the verified path format in this first candidate.
    if not isinstance(value, str) or len(value) > 512 or any(ord(c) <= 32 or ord(c) == 127 for c in value):
        return False
    try:
        p = urlsplit(value)
        return (p.scheme == 'https' and p.netloc in ('vk.ru', 'vk.com', 'www.vk.com')
                and re.fullmatch(r'/im/convo/[0-9]{1,20}', p.path) is not None
                and not p.fragment and p.query in ('', 'entrypoint=list_all', 'entrypoint=popular_suggestions'))
    except ValueError:
        return False


@dataclass(frozen=True)
class Intent:
    operation_id: str
    conversation: str
    dialog_url: str
    text: str

    def __post_init__(self):
        try:
            if str(uuid.UUID(self.operation_id)) != self.operation_id:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise SendBlocked('invalid_operation_id') from None
        if not valid_url(self.dialog_url):
            raise SendBlocked('invalid_dialog_url')
        if (not isinstance(self.conversation, str) or not self.conversation.strip()
                or len(self.conversation) > 200 or any(ord(c) < 32 for c in self.conversation)):
            raise SendBlocked('invalid_conversation')
        if (not isinstance(self.text, str) or not self.text.strip() or len(self.text) > 1000
                or any((ord(c) < 32 and c != '\n') or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in self.text)):
            raise SendBlocked('invalid_text')
        # No trim/normalization of text: approval binds the exact bytes.

    @property
    def fingerprint(self):
        # URL is bound to the approval; stable peer key prevents duplicate aliases.
        return hashlib.sha256(json.dumps([self.conversation, self.dialog_url, self.text],
                ensure_ascii=True, separators=(',', ':')).encode('ascii')).hexdigest()

    @property
    def duplicate_key(self):
        peer = str(int(urlsplit(self.dialog_url).path.rsplit('/', 1)[-1]))
        return hashlib.sha256(json.dumps([peer, self.text], ensure_ascii=True,
                separators=(',', ':')).encode('ascii')).hexdigest()


@dataclass(frozen=True)
class Snapshot:
    conversation: str
    dialog_url: str
    verified: bool
    composer: str | None
    attachments: bool
    reply_or_edit: bool
    outgoing_ids: frozenset[str]


@dataclass(frozen=True)
class Receipt:
    conversation: str
    dialog_url: str
    message_id: str
    text: str
    outgoing: bool
    # Must be based on positive UI evidence, not merely a cleared composer.
    verified_sent: bool


class BrowserAdapter(Protocol):
    """Future live implementation must revalidate atomically before a single click.
    It must never navigate implicitly, infer identity, send on Enter, or retry.
    The current package implements no live adapter.
    """
    def snapshot(self) -> Snapshot: ...
    def prepare_exact_draft(self, intent: Intent, expected: Snapshot) -> None: ...
    def submit_once(self, intent: Intent, expected: Snapshot) -> None: ...
    def observe_receipt(self, intent: Intent, prior_ids: frozenset[str]) -> Receipt | None: ...


class Journal:
    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=False, exist_ok=True)
        s = self.directory.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
            raise SendBlocked('unsafe_journal_directory')
        self.path = self.directory / 'operations.sqlite3'
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            s = os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077 or s.st_nlink != 1:
                raise SendBlocked('unsafe_journal_file')
        finally:
            os.close(fd)
        with self.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS operations (
              id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, duplicate_key TEXT UNIQUE NOT NULL,
              state TEXT NOT NULL CHECK(state IN ('pending','approved','attempting','sent','uncertain')),
              expires INTEGER NOT NULL, updated INTEGER NOT NULL)''')

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=5)
        try:
            c.execute('PRAGMA synchronous=FULL')
            with c:
                yield c
        finally:
            c.close()

    def register(self, intent: Intent):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row = c.execute('SELECT fingerprint,state FROM operations WHERE id=?', (intent.operation_id,)).fetchone()
            if row:
                if row[0] != intent.fingerprint:
                    raise SendBlocked('operation_payload_changed')
                return row[1]
            if c.execute('SELECT 1 FROM operations WHERE duplicate_key=?', (intent.duplicate_key,)).fetchone():
                raise SendBlocked('duplicate_payload_requires_manual_review')
            c.execute('INSERT INTO operations VALUES (?,?,?,?,?,?)',
                      (intent.operation_id, intent.fingerprint, intent.duplicate_key, 'pending', 0, int(time.time())))
        return 'pending'

    def approve_locally(self, intent: Intent, *, ttl=300):
        """Trusted local owner interface only; must show exact name, URL and text.
        This method itself is NOT an authentication mechanism. Never expose it
        to the bridge or call it automatically on behalf of a remote request.
        """
        if type(ttl) is not int or not 1 <= ttl <= 300:
            raise SendBlocked('invalid_approval_ttl')
        now = int(time.time())
        with self.connect() as c:
            result = c.execute("UPDATE operations SET state='approved',expires=?,updated=? WHERE id=? AND fingerprint=? AND state='pending'",
                               (now+ttl, now, intent.operation_id, intent.fingerprint))
            if result.rowcount != 1:
                raise SendBlocked('not_pending_or_payload_changed')
        return 'approved'

    def status(self, operation_id):
        with self.connect() as c:
            row = c.execute('SELECT state FROM operations WHERE id=?', (operation_id,)).fetchone()
        return row[0] if row else None

    def reserve(self, intent: Intent):
        now = int(time.time())
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            # Only one uncertain/active operation per browser account.
            if c.execute("SELECT 1 FROM operations WHERE state IN ('attempting','uncertain')").fetchone():
                raise SendBlocked('unresolved_operation_requires_manual_review')
            result = c.execute("UPDATE operations SET state='attempting',updated=? WHERE id=? AND fingerprint=? AND state='approved' AND expires>?",
                               (now, intent.operation_id, intent.fingerprint, now))
            if result.rowcount != 1:
                raise SendBlocked('approval_missing_expired_or_consumed')
        # Durable commit before touching the browser.

    def finish(self, intent: Intent, state: str):
        if state not in ('sent', 'uncertain'):
            raise ValueError('invalid_terminal_state')
        with self.connect() as c:
            result = c.execute("UPDATE operations SET state=?,updated=? WHERE id=? AND fingerprint=? AND state='attempting'",
                               (state, int(time.time()), intent.operation_id, intent.fingerprint))
            if result.rowcount != 1:
                raise SendBlocked('journal_state_not_verified')


def verify_snapshot(snapshot: Snapshot, intent: Intent, expected_text: str):
    if (type(snapshot) is not Snapshot or snapshot.verified is not True
            or snapshot.conversation != intent.conversation or snapshot.dialog_url != intent.dialog_url
            or snapshot.composer != expected_text or snapshot.attachments is not False
            or snapshot.reply_or_edit is not False or not isinstance(snapshot.outgoing_ids, frozenset)
            or not all(isinstance(i,str) and i for i in snapshot.outgoing_ids)):
        raise SendBlocked('dialog_or_composer_not_verified')


def send_approved(journal: Journal, intent: Intent, browser: BrowserAdapter, *, enabled=False):
    if enabled is not True:
        raise SendBlocked('sending_disabled')
    # Reserve before any browser mutation. All subsequent errors require manual review.
    journal.reserve(intent)
    try:
        initial = browser.snapshot()
        verify_snapshot(initial, intent, '')
        browser.prepare_exact_draft(intent, initial)
        draft = browser.snapshot()
        verify_snapshot(draft, intent, intent.text)
        prior_ids = initial.outgoing_ids | draft.outgoing_ids
        browser.submit_once(intent, draft)
        receipt = browser.observe_receipt(intent, prior_ids)
        if (type(receipt) is not Receipt or receipt.verified_sent is not True or receipt.outgoing is not True
                or receipt.conversation != intent.conversation or receipt.dialog_url != intent.dialog_url
                or receipt.text != intent.text or not isinstance(receipt.message_id, str) or not receipt.message_id
                or receipt.message_id in prior_ids):
            raise SendBlocked('outgoing_receipt_not_verified')
    except Exception:
        journal.finish(intent, 'uncertain')
        return {'ok': False, 'state': 'uncertain', 'operation_id': intent.operation_id}
    journal.finish(intent, 'sent')
    return {'ok': True, 'state': 'sent', 'operation_id': intent.operation_id}
