"""Owner-only document operation controls; no start, upload or send action.

Production exposes read-existing status only. Cancel may signal the exact
in-memory job of this owner if an internal worker is explicitly supplied.
The owner identity is from authenticated server configuration, not JSON.
"""
import os
import re
from pathlib import Path
from recovery_ledger import RecoveryLedger,ID,STATES
ACTIONS=frozenset(('document_job_status','document_job_cancel'))
OWNER=re.compile(r'[0-9a-f]{32}')
BASE=Path('/data/browser/document-jobs-v1')

def failure(code):return dict(ok=False,error=code,send_authorized=False,automatic_replay_allowed=False)
class OwnerRecoveryCommands:
    def __init__(self,owner,*,base=BASE,active_job=None):
        if not isinstance(owner,str) or not OWNER.fullmatch(owner):raise ValueError('invalid_owner')
        self.base=Path(base)
        self.root=self.base/owner
        self.job=active_job
    def dispatch(self,request):
        if not isinstance(request,dict) or set(request)!={'action','operation_id'} or not isinstance(request.get('action'),str) or request['action'] not in ACTIONS:
            return failure('invalid_request_fields')
        op=request['operation_id']
        if not isinstance(op,str) or not ID.fullmatch(op):return failure('invalid_operation_id')
        try:
            if not os.path.lexists(self.base):
                if self.job is not None:raise RuntimeError('job_storage_unavailable')
                return failure('job_not_found')
            RecoveryLedger._check(self.base,True)
            if self.job is not None:
                # No external callback, path, or job owner can be supplied
                # by HTTP clients. Worker and storage must belong to this owner.
                if self.job._root.absolute()!=self.root.absolute():raise RuntimeError('job_owner_mismatch')
                if request['action']=='document_job_cancel':
                    data=self.job.cancel(op)
                else:data=self.job.status(op)
            else:
                data=RecoveryLedger.read_existing(self.root,op)
                if request['action']=='document_job_cancel':
                    if data.get('ok') is not True:return failure(data.get('error','job_not_found'))
                    # Historical status is not a live cancel handle.
                    return failure('no_active_job_to_cancel')
            if not isinstance(data,dict) or data.get('ok') is not True:return failure('job_not_found')
            if data.get('operation_id')!=op or data.get('send_authorized') is not False or data.get('automatic_replay_allowed') is not False:return failure('job_status_unverified')
            state=data.get('state')
            if state not in ('running','cancel_requested','finished','uncertain'):return failure('job_status_unverified')
            result=data.get('result')
            if state=='finished':
                if not isinstance(result,dict) or result.get('state') not in STATES or type(result.get('attempts')) is not int or not 0<=result['attempts']<=3 or result.get('delivery_confirmed') is not False or result.get('send_authorized') is not False or result.get('automatic_replay_allowed') is not False:return failure('job_status_unverified')
                result=dict(ok=result['state']=='ui_ready',state=result['state'],attempts=result['attempts'],send_authorized=False,delivery_confirmed=False,automatic_replay_allowed=False)
            elif result is not None:return failure('job_status_unverified')
            return dict(ok=True,scope='owner_document_job_metadata_only',operation_id=op,state=state,result=result,send_authorized=False,automatic_replay_allowed=False)
        except Exception:return failure('job_journal_unavailable')
