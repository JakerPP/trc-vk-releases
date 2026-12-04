"""Internal isolated document recovery rehearsal (not an Ingress action).

One fresh local synthetic document; private staging, durable reservation,
exclusive cooperative lease, direct Bidi selection and tracked retry.
Never invokes message send, never reloads, never reconnects.
The production account/authorization lifecycle is intentionally not wired.
"""
import fcntl
import hashlib
import json
import os
import re
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from attachment_stage import stage_bytes,verify_staged
from bidi_document_tracker import BidiDocumentTracker

DELAYS=(5,10,20)
@dataclass(frozen=True)
class FixtureRequest:
    operation_id:str
    target:str
    conversation:str='Synthetic recipient'
    def validate(self):
        if not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',self.operation_id) or not re.fullmatch(r'https://vk\.ru/im/convo/[0-9]{1,20}',self.target) or self.conversation!='Synthetic recipient':raise ValueError('invalid_fixture_request')

def result(state,attempts=0):
    return dict(ok=state=='ui_ready',state=state,attempts=attempts,send_authorized=False,delivery_confirmed=False,automatic_replay_allowed=False)

def recover_fixture(client,root,request,filename,data,browser_url,*,authorized=False,cancelled=lambda:False,wait=time.sleep):
    if authorized is not True:return result('not_authorized')
    request.validate()
    root=Path(root)
    s=root.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:return result('unsafe_storage')
    fd=os.open(root/'document-operation.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    attempts=0;selected=False
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or s.st_mode&0o077:return result('unsafe_lock')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return result('browser_busy')
        if cancelled():return result('cancelled')
        with stage_bytes(root,filename,data) as staged:
            payload=json.dumps([request.target,staged.name,staged.size,staged.sha256,staged.mime],separators=(',',':'))
            marker=root/('document-recovery-'+hashlib.sha256(payload.encode()).hexdigest()+'.once')
            if os.path.lexists(marker):return result('previous_plan_reserved')
            a=BidiDocumentTracker(client,request,staged,fixture=True,browser_url=browser_url,authorized=True,retry_authorized=True)
            try:
                if not a.open_fixture_picker(cancelled):return result('cancelled')
                a.arm()
                # Reserve before selecting a file or allowing retries. Crash or
                # lost response blocks replay under every operation ID.
                if cancelled():return result('cancelled')
                m=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                try:
                    os.write(m,b'reserved document rehearsal; no replay\n');os.fsync(m)
                finally:os.close(m)
                d=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(d)
                finally:os.close(d)
                if cancelled():return result('cancelled')
                selected=True
                a.select_fixture_once()
                for _ in range(20):
                    if cancelled():return result('cancelled')
                    s=a.observe()
                    if s['state'] in ('failed','ui_ready'):break
                    wait(.5)
                else:return result('selection_timeout')
                if s['state']=='ui_ready':return result('ui_ready')
                bound=a.snapshot(request,a.descriptor)
                if bound.state!='failed' or bound.retry_count!=0:return result('unverified')
                for delay in DELAYS:
                    wait(delay)
                    if cancelled():return result('cancelled',attempts)
                    s=a.snapshot(request,a.descriptor)
                    if s.draft_id!=bound.draft_id or s.retry_count!=attempts or not verify_staged(staged):return result('unverified',attempts)
                    if s.state=='ui_ready':return result('ui_ready',attempts)
                    if s.state!='failed':return result('loading',attempts)
                    if cancelled():return result('cancelled',attempts)
                    attempts+=1
                    a.retry_once(request,a.descriptor,bound.draft_id,attempts-1)
                    for _ in range(20):
                        if cancelled():return result('cancelled',attempts)
                        s=a.snapshot(request,a.descriptor)
                        if s.draft_id!=bound.draft_id or s.retry_count!=attempts:return result('uncertain',attempts)
                        if s.state=='ui_ready':return result('ui_ready',attempts)
                        if s.state=='failed':break
                        wait(.5)
                    else:return result('loading_timeout',attempts)
                return result('retry_limit',attempts)
            finally:a.close()
    except Exception:return result('uncertain' if selected else 'unverified',attempts)
    finally:os.close(fd)
