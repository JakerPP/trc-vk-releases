"""Offline integration of the durable journal and browser adapter contract.

No live adapter is included. Caller must authorize the exact operation, keep
its ID stable across retries, and use one journal directory per VK account.
All cooperating browser operations must use the same exclusive lease.
"""
import fcntl
import os
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from send_journal import binding,check_id,Journal

@dataclass(frozen=True)
class Request:
    operation_id:str
    target:str
    conversation:str
    message:str
    def validate(self):
        check_id(self.operation_id)
        binding(self.target,self.message)
        if not isinstance(self.conversation,str) or not self.conversation.strip() or len(self.conversation)>200:
            raise ValueError('invalid_conversation')
        # First integration only accepts exact, nonempty text. Never silently
        # normalize what the user intended to send.
        if self.message!=self.message.strip() or '\r' in self.message:
            raise ValueError('noncanonical_message')

@dataclass(frozen=True)
class Snapshot:
    target:str
    conversation:str
    identity_verified:bool
    history_verified:bool
    editor_verified:bool
    draft:str
    attachment_present:bool
    submit_ready:bool
    matching_messages:int
    matching_outgoing:int

class BrowserAdapter(Protocol):
    def snapshot(self,request:Request)->Snapshot: ...
    def prepare_draft(self,request:Request)->None: ...
    def click_once(self,request:Request)->None: ...
    def observe(self,request:Request)->Snapshot: ...

class Busy(Exception):pass

@contextmanager
def browser_lease(journal):
    """Nonblocking process-wide cooperative lease, including preflight."""
    path=journal.directory/'browser-operation.lock'
    if not journal._private(journal.directory,True):
        raise RuntimeError('unsafe_lease_directory')
    fd=os.open(path,os.O_CREAT|os.O_NOFOLLOW|os.O_RDWR,0o600)
    try:
        if not journal._private(path) or os.fstat(fd).st_ino!=path.lstat().st_ino:
            raise RuntimeError('unsafe_lease')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Busy() from None
        yield
    finally:os.close(fd)

def fail(error,**fields):
    return dict(ok=False,error=error,delivery_confirmed=False,automatic_retry_allowed=False,**fields)

def checked(s,r):
    return (
        isinstance(s,Snapshot) and s.target==r.target and s.conversation==r.conversation
        and s.identity_verified is True and s.history_verified is True
        and s.editor_verified is True and isinstance(s.draft,str)
        and s.attachment_present is False and type(s.submit_ready) is bool
        and type(s.matching_messages) is int and type(s.matching_outgoing) is int
        and 0<=s.matching_outgoing<=s.matching_messages<=250
    )

def ready(s,r):
    return checked(s,r) and s.draft==r.message and s.submit_ready is True and s.matching_messages==0

def execute_send(journal:Journal,adapter:BrowserAdapter,request:Request):
    """Single explicit invocation, never a retry loop or network operation.

    A prepared draft may remain on failure; it is never cleared or overwritten
    automatically. A reserved attempt can only end observed/uncertain.
    """
    request.validate()
    try:
        with browser_lease(journal):
            return _execute(journal,adapter,request)
    except Busy:
        return fail('browser_busy',clicked=False)

def _execute(journal,adapter,r):
    # Consult durable state before accessing the browser at all.
    prior=journal.prepare(r.operation_id,r.target,r.message)
    if prior.get('ok') is not True:
        return fail(prior.get('error','journal_prepare_failed'),clicked=False)
    if prior['state']!='prepared':
        if prior['state']=='observed':
            return dict(prior,executed_now=False,clicked=False)
        return dict(prior,ok=False,error='previous_attempt_unresolved',executed_now=False,clicked=False)
    try:
        before=adapter.snapshot(r)
        if not checked(before,r):return fail('preflight_not_verified',clicked=False)
        if before.draft!='':return fail('existing_draft',clicked=False)
        if before.matching_messages!=0:return fail('matching_message_already_visible',clicked=False)
        adapter.prepare_draft(r)
        if not ready(adapter.snapshot(r),r):return fail('draft_not_verified',clicked=False)
    except Exception:
        return fail('preflight_failed',clicked=False)
    claim=journal.begin_attempt(r.operation_id,r.target,r.message)
    if claim.get('ok') is not True:
        return fail(claim.get('error','attempt_not_reserved'),clicked=False)
    # The transaction is durable at this point. Nothing may reset it, even
    # if the final preflight fails before a click or the process dies.
    ticket=claim['ticket']
    evidence=None
    click_invoked=False
    reason='final_preflight_not_verified'
    try:
        if ready(adapter.snapshot(r),r):
            click_invoked=True
            reason='outcome_not_verified'
            adapter.click_once(r)
            after=adapter.observe(r)
            if checked(after,r) and after.draft=='' and after.matching_messages==1 and after.matching_outgoing==1:
                evidence=dict(binding=binding(r.target,r.message),before_count=0,after_count=1,recipient_verified=True,outgoing_author_verified=True,editor_cleared=True,single_click=True)
    except Exception:
        reason='adapter_failed_after_reservation'
    try:
        result=journal.finish(r.operation_id,ticket,r.target,r.message,evidence)
    except Exception:
        return fail('journal_finish_failed',state='attempting_or_terminal',clicked=None if click_invoked else False)
    # "clicked" is an invocation, not proof of an actual browser event.
    if result.get('ok') is not True:
        return fail('journal_finish_not_verified',clicked=None if click_invoked else False)
    result=dict(result,executed_now=True,click_invoked=click_invoked)
    if result['state']!='observed':result.update(ok=False,error=reason)
    return result
