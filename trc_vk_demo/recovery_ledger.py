"""Durable metadata-only journal for isolated document recovery jobs.

Each operation ID is reserved once, before a worker starts. A reserved but
unfinished record is uncertain when queried outside that worker. No automatic
resume or reset. This is separate from the retired legacy send journal.
"""
import hashlib
import json
import os
import re
import sqlite3
import stat
from pathlib import Path
from contextlib import contextmanager

ID=re.compile(r'[A-Za-z0-9_-]{16,128}')
HASH=re.compile(r'[0-9a-f]{64}')
STATES=frozenset(('ui_ready','not_authorized','cancelled','uncertain','unverified','unsafe_storage','unsafe_lock','browser_busy','previous_plan_reserved','selection_timeout','loading','loading_timeout','retry_limit'))

class RecoveryLedger:
    def __init__(self,root):
        self.root=Path(root).absolute()
        self.path=self.root/'document-jobs-v1.sqlite3'
        self._check(self.root,True)
        try:
            fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            os.close(fd)
            d=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(d)
            finally:os.close(d)
        except FileExistsError:pass
        self._check(self.path)
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS document_jobs_v1(
              operation_id TEXT PRIMARY KEY,binding TEXT NOT NULL,
              state TEXT NOT NULL CHECK(state IN ('reserved','finished')),
              outcome TEXT,attempts INTEGER,
              CHECK((state='reserved' AND outcome IS NULL AND attempts IS NULL)
                 OR (state='finished' AND outcome IS NOT NULL AND attempts BETWEEN 0 AND 3))
            )""")
    @staticmethod
    def _check(path,directory=False):
        s=path.lstat()
        if s.st_uid!=os.getuid() or s.st_mode&0o077 or not (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1):
            raise RuntimeError('unsafe_job_journal')
    @contextmanager
    def transaction(self):
        self._check(self.root,True);self._check(self.path)
        db=sqlite3.connect(self.path,timeout=1,isolation_level=None)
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
    def fingerprint(binding):
        return hashlib.sha256(json.dumps(binding,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()
    @staticmethod
    def _id(op):
        if not isinstance(op,str) or not ID.fullmatch(op):raise ValueError('invalid_operation_id')
    @staticmethod
    def _view(op,row):
        if row is None:return dict(ok=False,error='job_not_found',send_authorized=False)
        binding,state,outcome,attempts=row
        if not isinstance(binding,str) or not HASH.fullmatch(binding):raise RuntimeError('invalid_job_record')
        if state=='reserved' and outcome is None and attempts is None:
            return dict(ok=True,operation_id=op,state='uncertain',result=None,send_authorized=False,automatic_replay_allowed=False)
        if state!='finished' or outcome not in STATES or type(attempts) is not int or not 0<=attempts<=3:raise RuntimeError('invalid_job_record')
        return dict(ok=True,operation_id=op,state='finished',result=dict(ok=outcome=='ui_ready',state=outcome,attempts=attempts,send_authorized=False,delivery_confirmed=False,automatic_replay_allowed=False),send_authorized=False,automatic_replay_allowed=False)
    def reserve(self,op,binding):
        self._id(op)
        if not isinstance(binding,str) or not HASH.fullmatch(binding):raise ValueError('invalid_binding')
        with self.transaction() as db:
            row=db.execute('SELECT binding,state,outcome,attempts FROM document_jobs_v1 WHERE operation_id=?',(op,)).fetchone()
            if row:
                if row[0]!=binding:return False,dict(ok=False,error='operation_binding_conflict',send_authorized=False)
                return False,self._view(op,row)
            db.execute("INSERT INTO document_jobs_v1 VALUES(?,?,'reserved',NULL,NULL)",(op,binding))
            return True,None
    def status(self,op):
        self._id(op)
        with self.transaction() as db:
            row=db.execute('SELECT binding,state,outcome,attempts FROM document_jobs_v1 WHERE operation_id=?',(op,)).fetchone()
            return self._view(op,row)
    @classmethod
    def read_existing(cls,root,op):
        """Read a stable existing rollback-mode DB without initialization.

        A concurrent writer or recovery sidecar yields an unavailable result.
        Never use immutable mode on a database with an active writer.
        """
        cls._id(op)
        root=Path(root).absolute()
        path=root/'document-jobs-v1.sqlite3'
        missing=dict(ok=False,error='job_not_found',send_authorized=False)
        if not os.path.lexists(root):return missing
        cls._check(root,True)
        if not os.path.lexists(path):return missing
        cls._check(path)
        def sidecars():
            return any(os.path.lexists(str(path)+suffix) for suffix in ('-journal','-wal','-shm'))
        if sidecars():raise RuntimeError('job_journal_busy')
        before=path.stat()
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1,isolation_level=None)
        try:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            row=db.execute('SELECT binding,state,outcome,attempts FROM document_jobs_v1 WHERE operation_id=?',(op,)).fetchone()
            data=cls._view(op,row)
            db.execute('COMMIT')
        finally:db.close()
        cls._check(path)
        after=path.stat()
        if sidecars() or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
            raise RuntimeError('job_journal_changed')
        return data
    def finish(self,op,binding,outcome,attempts):
        self._id(op)
        if outcome not in STATES or type(attempts) is not int or not 0<=attempts<=3:raise ValueError('invalid_job_result')
        with self.transaction() as db:
            cursor=db.execute("UPDATE document_jobs_v1 SET state='finished',outcome=?,attempts=? WHERE operation_id=? AND binding=? AND state='reserved'",(outcome,attempts,op,binding))
            if cursor.rowcount!=1:raise RuntimeError('job_finish_not_verified')
