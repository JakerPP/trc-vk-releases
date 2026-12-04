"""Portable, read-only status for the retired owner-local experiment.
No account identifier, browser operation, journal initialization or retry.
"""
import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

DIRECTORY = Path('/data/browser/trc-vk-owner-test')
ACTIONS = frozenset({'owner_test_status','owner_test_preview','owner_test_submit'})
STATES = frozenset({'pending','approved','attempting','sent','uncertain'})

def failure(error):
    return {'ok':False,'error':error,'delivery_confirmed':False,'automatic_retry_allowed':False}

def safe(path, directory=False):
    s=path.lstat()
    return (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1) and s.st_uid==os.getuid() and not s.st_mode&0o077

def sidecars(path):
    return any(os.path.lexists(str(path)+suffix) for suffix in ('-journal','-wal','-shm'))

def status(directory=DIRECTORY):
    directory=Path(directory)
    path=directory/'operations.sqlite3'
    try:
        if not os.path.lexists(directory):
            return failure('legacy_journal_absent')
        if not safe(directory,True):
            return failure('legacy_journal_unsafe')
        if not os.path.lexists(path):
            return failure('legacy_journal_absent')
        if not safe(path) or sidecars(path):
            return failure('legacy_journal_requires_review')
        before=path.stat()
        # The retired writer is not present in this package. Refuse any
        # recovery sidecars; immutable read-only mode cannot create them.
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=1)) as db:
            db.execute('PRAGMA query_only=ON')
            rows=db.execute('SELECT id,state FROM operations LIMIT 2').fetchall()
            if len(rows)!=1 or rows[0][1] not in STATES:
                return failure('legacy_journal_record_not_unique')
            operation,state=rows[0]
            evidence=None
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'").fetchone():
                observed=db.execute('SELECT history_observed FROM observations WHERE operation_id=? LIMIT 2',(operation,)).fetchall()
                if len(observed)>1 or (observed and (type(observed[0][0]) is not int or observed[0][0] not in (0,1))):
                    return failure('legacy_observation_invalid')
                if observed:evidence=bool(observed[0][0])
        after=path.stat()
        if sidecars(path) or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
            return failure('legacy_journal_changed')
        return {'ok':True,'scope':'legacy_single_journal_record_only','state':state,'history_observed':evidence,'delivery_confirmed':False,'automatic_retry_allowed':False}
    except (OSError,ValueError,sqlite3.Error):
        return failure('legacy_journal_unavailable')

def dispatch(request, directory=DIRECTORY):
    if not isinstance(request,dict) or not isinstance(request.get('action'),str) or request['action'] not in ACTIONS:
        return failure('unsupported_action')
    if request['action']!='owner_test_status':
        return failure('legacy_test_retired')
    if set(request)!={'action'}:
        return failure('invalid_request_fields')
    return status(directory)
