"""Offline, per-user send-operation journal prototype (POSIX).
No browser adapter or network access. Never point at a legacy journal.
The caller must commit begin_attempt BEFORE any irreversible action.
An interrupted attempt is permanently non-retryable through this API.
"""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS send_operations_v1(
    operation_id TEXT PRIMARY KEY,
    binding TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('prepared','attempting','observed','uncertain')),
    ticket_hash TEXT,
    CHECK((state='prepared' AND ticket_hash IS NULL) OR
          (state='attempting' AND ticket_hash IS NOT NULL) OR
          (state IN ('observed','uncertain') AND ticket_hash IS NULL))
);
"""
def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()

def binding(target, message, *, kind='text'):
    # Length delimiters avoid ambiguous target/message concatenation.
    if not isinstance(target,str) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im/convo/[0-9]{1,20}',target):
        raise ValueError('invalid_target')
    if not isinstance(message,str) or not message.strip() or len(message)>4000 or '\x00' in message:
        raise ValueError('invalid_message')
    if kind not in ('text','attachment-v1'):raise ValueError('invalid_operation_kind')
    prefix='' if kind=='text' else 'attachment-v1:'
    return digest(prefix+str(len(target))+':'+target+message)

def check_id(operation_id):
    if not isinstance(operation_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',operation_id):
        raise ValueError('invalid_operation_id')

class Journal:
    def __init__(self,directory):
        if os.name!='posix': raise RuntimeError('posix_private_storage_required')
        self.directory=Path(directory).absolute()
        self.directory.mkdir(mode=0o700,exist_ok=True)
        if not self._private(self.directory,True): raise RuntimeError('unsafe_journal_directory')
        self.path=self.directory/'send-operations-v1.sqlite3'
        if not self.path.exists():
            try:
                fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                os.close(fd)
            except FileExistsError: pass
        if not self._private(self.path): raise RuntimeError('unsafe_journal_file')
        with self._transaction() as db:
            db.execute(SCHEMA)
    @staticmethod
    def _private(path,directory=False):
        try:
            s=path.lstat()
            return (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1) and s.st_uid==os.getuid() and not s.st_mode&0o077
        except OSError:return False
    @contextmanager
    def _transaction(self):
        if not self._private(self.directory,True) or not self._private(self.path):
            raise RuntimeError('unsafe_journal_storage')
        db=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.execute('COMMIT')
        except BaseException:
            if db.in_transaction:db.execute('ROLLBACK')
            raise
        finally:db.close()
    @staticmethod
    def _row(db,op):
        return db.execute('SELECT binding,state,ticket_hash FROM send_operations_v1 WHERE operation_id=?',(op,)).fetchone()
    @staticmethod
    def _status(row):
        if row is None:return {'ok':False,'error':'operation_not_found','automatic_retry_allowed':False}
        return {'ok':True,'state':row[1],'history_observed':row[1]=='observed','delivery_confirmed':False,'automatic_retry_allowed':False}
    def status(self,operation_id):
        check_id(operation_id)
        with self._transaction() as db:return self._status(self._row(db,operation_id))
    def prepare(self,operation_id,target,message,*,kind='text'):
        check_id(operation_id);fingerprint=binding(target,message,kind=kind)
        with self._transaction() as db:
            row=self._row(db,operation_id)
            if row:
                if row[0]!=fingerprint:return {'ok':False,'error':'operation_binding_conflict'}
                return self._status(row)
            # No new key may silently replace an unresolved same-message attempt.
            if db.execute("SELECT 1 FROM send_operations_v1 WHERE binding=? AND state IN ('attempting','uncertain') LIMIT 1",(fingerprint,)).fetchone():
                return {'ok':False,'error':'unresolved_matching_attempt'}
            db.execute("INSERT INTO send_operations_v1 VALUES(?,?,'prepared',NULL)",(operation_id,fingerprint))
            return self._status(self._row(db,operation_id))
    def begin_attempt(self,operation_id,target,message,*,kind='text'):
        check_id(operation_id);fingerprint=binding(target,message,kind=kind)
        with self._transaction() as db:
            row=self._row(db,operation_id)
            if not row or row[0]!=fingerprint:return {'ok':False,'error':'operation_binding_conflict'}
            if row[1]!='prepared':return {'ok':False,'error':'attempt_already_reserved','automatic_retry_allowed':False}
            if db.execute("SELECT 1 FROM send_operations_v1 WHERE operation_id<>? AND binding=? AND state IN ('attempting','uncertain') LIMIT 1",(operation_id,fingerprint)).fetchone():
                return {'ok':False,'error':'unresolved_matching_attempt'}
            ticket=secrets.token_hex(32)
            db.execute("UPDATE send_operations_v1 SET state='attempting',ticket_hash=? WHERE operation_id=?",(digest(ticket),operation_id))
            result={'ok':True,'state':'attempting','ticket':ticket,'automatic_retry_allowed':False}
        # Transaction is committed before caller receives the one-time ticket.
        return result
    def finish(self,operation_id,ticket,target,message,evidence=None,*,kind='text'):
        check_id(operation_id);fingerprint=binding(target,message,kind=kind)
        if not isinstance(ticket,str) or not re.fullmatch(r'[0-9a-f]{64}',ticket):
            return {'ok':False,'error':'invalid_attempt_ticket'}
        with self._transaction() as db:
            row=self._row(db,operation_id)
            if not row or row[0]!=fingerprint or row[1]!='attempting' or not hmac.compare_digest(row[2],digest(ticket)):
                return {'ok':False,'error':'attempt_not_verified'}
            # These are adapter assertions, not independent server receipts.
            # Any missing or inconsistent assertion is an uncertain outcome.
            proof={'binding':fingerprint,'before_count':0,'after_count':1,'recipient_verified':True,'outgoing_author_verified':True,'editor_cleared':True,'single_click':True}
            valid=isinstance(evidence,dict) and set(evidence)==set(proof) and all(type(evidence[k]) is type(v) and evidence[k]==v for k,v in proof.items())
            db.execute('UPDATE send_operations_v1 SET state=?,ticket_hash=NULL WHERE operation_id=?',('observed' if valid else 'uncertain',operation_id))
            return self._status(self._row(db,operation_id))
