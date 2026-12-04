"""One owner-local, loopback-only recovery job; no network API.

The caller owns this instance and the dedicated synthetic Firefox session.
No user/account identity is inferred here. There is no restart/resume logic.
The worker's durable selection/retry reservation belongs to document_recovery.
"""
import hashlib
import re
import threading
from pathlib import Path
from urllib.parse import urlsplit
from attachment_stage import valid_name,MAX_BYTES
from document_recovery import FixtureRequest,recover_fixture,result
from vk_readonly import Bidi
from browser_gate import BrowserGate,BrowserBusy
from recovery_ledger import RecoveryLedger

TERMINAL=frozenset(('ui_ready','not_authorized','cancelled','uncertain','unverified','unsafe_storage','unsafe_lock','browser_busy','previous_plan_reserved','selection_timeout','loading','loading_timeout','retry_limit'))

class RecoveryJob:
    def __init__(self,root,*,session_factory=Bidi,recover=recover_fixture,gate=None):
        # Internal dependency injection only; never exposed through Ingress.
        self._root=Path(root)
        self._gate=BrowserGate() if gate is None else gate
        self._session_factory=session_factory
        self._recover=recover
        self._lock=threading.Lock()
        self._cancel=threading.Event()
        self._thread=None
        self._operation_id=None
        self._binding=None
        self._ledger=None
        self._fingerprint=None
        self._state='idle'
        self._result=None

    def _view(self):
        return dict(ok=True,operation_id=self._operation_id,state=self._state,
                    result=None if self._result is None else dict(self._result),
                    send_authorized=False,automatic_replay_allowed=False)

    def start(self,request,filename,data,browser_url,*,authorized=False):
        if authorized is not True:return dict(ok=False,error='not_authorized',send_authorized=False)
        if not isinstance(request,FixtureRequest):raise ValueError('fixture_request_required')
        request.validate()
        valid_name(filename)
        if not isinstance(data,bytes) or not 0<len(data)<=MAX_BYTES or not filename.endswith(('.txt','.pdf')):
            raise ValueError('invalid_document')
        if not isinstance(browser_url,str) or not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/im/convo/[0-9]{1,20}',browser_url) or request.target!='https://vk.ru'+urlsplit(browser_url).path:
            raise ValueError('fixture_origin_required')
        binding=(request.target,request.conversation,filename,len(data),hashlib.sha256(data).hexdigest(),browser_url)
        with self._lock:
            # Single-use instance: repeated start is a status read, not replay.
            if self._operation_id is not None:
                if request.operation_id==self._operation_id:
                    if binding!=self._binding:return dict(ok=False,error='operation_binding_conflict',send_authorized=False)
                    return self._view()
                return dict(ok=False,error='job_already_used',send_authorized=False)
            # Durable reservation precedes creation of any worker or session.
            try:
                ledger=RecoveryLedger(self._root)
                fingerprint=ledger.fingerprint(binding)
                fresh,prior=ledger.reserve(request.operation_id,fingerprint)
                if not fresh:return prior
            except Exception:
                return dict(ok=False,error='job_journal_unavailable',send_authorized=False)
            self._ledger=ledger
            self._fingerprint=fingerprint
            self._operation_id=request.operation_id
            self._binding=binding
            self._state='running'
            self._thread=threading.Thread(target=self._run,args=(request,filename,data,browser_url),name='trc-fixture-document-recovery',daemon=False)
            try:self._thread.start()
            except Exception:
                self._complete(result('uncertain'))
            return self._view()

    def _run(self,request,filename,data,browser_url):
        final=result('uncertain')
        try:
            if self._cancel.is_set():
                final=result('cancelled')
            else:
                with self._gate.hold():
                    if self._cancel.is_set():
                        final=result('cancelled')
                    else:
                        with self._session_factory(budget=110) as client:
                            final=self._recover(client,self._root,request,filename,data,browser_url,authorized=True,cancelled=self._cancel.is_set,wait=self._cancel.wait)
                if (not isinstance(final,dict) or final.get('state') not in TERMINAL or
                    final.get('send_authorized') is not False or final.get('delivery_confirmed') is not False or
                    final.get('automatic_replay_allowed') is not False or type(final.get('attempts')) is not int or not 0<=final['attempts']<=3):
                    final=result('uncertain')
        except BrowserBusy:
            final=result('browser_busy')
        except Exception:
            final=result('uncertain')
        finally:
            # Do not claim cancellation undid an in-flight selection/retry.
            with self._lock:
                self._complete(final)

    def _complete(self,final):
        # Called with the in-memory lock. If the persistent commit fails,
        # preserve the reservation and report uncertainty, never replay.
        try:
            self._ledger.finish(self._operation_id,self._fingerprint,final['state'],final['attempts'])
        except Exception:
            final=result('uncertain')
        self._result=final
        self._state='finished'

    def status(self,operation_id):
        with self._lock:
            if self._operation_id is not None and operation_id==self._operation_id:return self._view()
            if not isinstance(operation_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',operation_id):return dict(ok=False,error='job_not_found',send_authorized=False)
            # No new journal on an ordinary status read of a fresh root.
            try:return RecoveryLedger.read_existing(self._root,operation_id)
            except Exception:return dict(ok=False,error='job_journal_unavailable',send_authorized=False)

    def cancel(self,operation_id):
        with self._lock:
            if self._operation_id is None or operation_id!=self._operation_id:
                return dict(ok=False,error='job_not_found',send_authorized=False)
            if self._state=='running':
                self._cancel.set()
                self._state='cancel_requested'
            return self._view()

    def join(self,timeout=None):
        # Internal test/shutdown hook. No status command waits for the worker.
        t=self._thread
        if t is not None and t.ident is not None:t.join(timeout)
        return t is None or not t.is_alive()
