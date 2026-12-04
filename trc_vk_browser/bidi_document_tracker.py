"""Firefox BiDi transport candidate for a single authorized document tracker.

No connection creation, live file selection, message send or production endpoint.
Use one caller-owned BiDi session and the shared browser lease. The fixture
scope is separate from live scope; neither permits arbitrary JavaScript.
"""
import json
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit
from attachment_stage import verify_staged
from dataclasses import dataclass
@dataclass(frozen=True)
class RetrySnapshot:
    draft_id: str
    state: str
    retry_count: int
    file_verified: bool

SOURCE=Path(__file__).with_name('document_selection_tracker.js')
ENTRY=Path(__file__).with_name('document_entry.js')
STATES=frozenset(('awaiting_selection','verifying_selection','awaiting_preview','failed','loading','ui_ready','unverified'))
UUID=re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}')
def is_vk_messenger(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in ('vk.ru','vk.com','www.vk.com','m.vk.com','web.vk.me','vk.me') and (p.path=='/im' or p.path.startswith('/im/') or p.hostname=='web.vk.me')
    except (ValueError,TypeError):return False

class BidiDocumentTracker:
    def __init__(self,client,request,staged,*,browser_url=None,authorized=False,retry_authorized=False,fixture=False):
        if authorized is not True:raise ValueError('selection_not_authorized')
        if type(fixture) is not bool or type(retry_authorized) is not bool:raise ValueError('invalid_mode')
        request.validate()
        if not verify_staged(staged) or staged.mime not in ('application/pdf','text/plain'):raise ValueError('document_not_verified')
        self.client=client;self.request=request;self.staged=staged
        self.descriptor=dict(name=staged.name,size=staged.size,type=staged.mime,sha256=staged.sha256)
        self.fixture=fixture;self.retry_authorized=retry_authorized
        self.url=browser_url if fixture else request.target
        if fixture:
            if not isinstance(self.url,str) or not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/im/convo/[0-9]{1,20}',self.url) or request.target!='https://vk.ru'+urlsplit(self.url).path or request.conversation!='Synthetic recipient':raise ValueError('fixture_origin_required')
        elif browser_url is not None:raise ValueError('live_url_must_be_request_target')
        self.key='__trcDocumentTracker_'+secrets.token_hex(16)
        self.context=None;self.armed=False;self.closed=False;self.selection_attempted=False
    def current_context(self):
        contexts=self.client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
        if not isinstance(contexts,list):raise RuntimeError('invalid_context_result')
        matches=[c for c in contexts if isinstance(c,dict) and (c.get('url')==self.url if self.fixture else is_vk_messenger(c.get('url','')))]
        if len(matches)!=1 or matches[0].get('url')!=self.url:raise RuntimeError('document_context_not_verified')
        ctx=matches[0].get('context')
        if not isinstance(ctx,str) or not ctx or len(ctx)>512 or self.context is not None and ctx!=self.context:raise RuntimeError('document_context_changed')
        return ctx
    def evaluate(self,body):
        if self.closed:raise RuntimeError('tracker_closed')
        ctx=self.current_context()
        self.context=ctx
        # Fixed action expressions, with JSON-encoded data; never caller JS.
        expression='(()=>{if(location.href!=='+json.dumps(self.url)+')return JSON.stringify({ok:false});'+body+'})()'
        result=self.client.call('script.evaluate',{'expression':expression,'target':{'context':ctx},'awaitPromise':False,'resultOwnership':'none'})
        raw=result.get('result',{}).get('value')
        if result.get('type')!='success' or not isinstance(raw,str) or len(raw)>3000:raise RuntimeError('tracker_result_not_verified')
        data=json.loads(raw)
        if not isinstance(data,dict) or data.get('ok') is not True or data.get('send_authorized') is not False:raise RuntimeError('tracker_result_not_verified')
        return data
    def inspect_entry(self):
        return self._entry('inspect')
    def _entry(self,action):
        if action not in ('inspect','open_menu','open_picker') or action!='inspect' and not self.fixture:
            raise RuntimeError('entry_action_not_authorized')
        r=dict(target=self.request.target,conversation=self.request.conversation,authorized=self.fixture)
        mode='fixture' if self.fixture else 'live'
        data=self.evaluate(ENTRY.read_text(encoding='utf-8')+'\nreturn JSON.stringify(documentEntry('+json.dumps(mode)+','+json.dumps(r)+','+json.dumps(action)+'));')
        if data.get('account_identity_verified') is not False:raise RuntimeError('entry_identity_not_verified')
        return data
    def open_fixture_picker(self,cancelled):
        if not self.fixture or self.armed or self.closed:raise RuntimeError('entry_action_not_authorized')
        if cancelled():return False
        if self.inspect_entry().get('state')!='closed':raise RuntimeError('entry_not_closed')
        if cancelled():return False
        if self._entry('open_menu').get('state')!='menu_click_invoked':raise RuntimeError('entry_menu_not_invoked')
        if cancelled():return False
        if self.inspect_entry().get('state')!='menu':raise RuntimeError('entry_menu_not_verified')
        if cancelled():return False
        if self._entry('open_picker').get('state')!='picker_click_invoked':raise RuntimeError('entry_picker_not_invoked')
        if cancelled():return False
        if self.inspect_entry().get('state')!='picker':raise RuntimeError('entry_picker_not_verified')
        return True
    def arm(self):
        if self.armed or self.closed:raise RuntimeError('tracker_already_used')
        if not verify_staged(self.staged):raise RuntimeError('staged_file_not_verified')
        # Never repeat arm after a lost response; the prior observer expires.
        self.armed=True
        key=json.dumps(self.key)
        r=dict(target=self.request.target,conversation=self.request.conversation,authorized=True,retry_authorized=self.retry_authorized)
        fn='trackFixtureDocumentSelection' if self.fixture else 'trackLiveDocumentSelection'
        data=self.evaluate(SOURCE.read_text(encoding='utf-8')+'\nif(Object.prototype.hasOwnProperty.call(window,'+key+'))return JSON.stringify({ok:false});const tracker='+fn+'('+json.dumps(r)+','+json.dumps(self.descriptor)+');if(!tracker.ok)return JSON.stringify({ok:false});Object.defineProperty(window,'+key+',{value:tracker,configurable:true});return JSON.stringify({ok:true,send_authorized:false});')
        if set(data)!={'ok','send_authorized'}:raise RuntimeError('tracker_arm_not_verified')
    def select_fixture_once(self):
        # The selector is supplied by the same in-page tracker, not a generic
        # caller path/selector. This method is deliberately fixture-only.
        if not self.fixture or not self.armed or self.closed or self.selection_attempted or not verify_staged(self.staged):
            raise RuntimeError('selection_not_verified')
        ctx=self.current_context()
        key=json.dumps(self.key)
        expression='(()=>{if(location.href!=='+json.dumps(self.url)+')return null;const t=window['+key+'];return t?t.selectionNode():null;})()'
        result=self.client.call('script.evaluate',{'expression':expression,'target':{'context':ctx},'awaitPromise':False,'resultOwnership':'none'})
        node=result.get('result',{})
        shared=node.get('sharedId')
        if result.get('type')!='success' or node.get('type')!='node' or not isinstance(shared,str) or not shared or len(shared)>512:
            raise RuntimeError('selection_node_not_verified')
        if self.current_context()!=ctx or not verify_staged(self.staged):raise RuntimeError('selection_context_changed')
        self.selection_attempted=True
        # No retry after a lost setFiles response.
        result=self.client.call('input.setFiles',{'context':ctx,'element':{'sharedId':shared},'files':[str(self.staged.path.absolute())]})
        if not isinstance(result,dict):raise RuntimeError('selection_receipt_not_verified')
    def command(self,action,args=()):
        if not self.armed or self.closed:raise RuntimeError('tracker_not_armed')
        key=json.dumps(self.key)
        if action=='read':call='t.read()'
        elif action=='retry':call='t.retryOnce('+','.join(json.dumps(x) for x in args)+')'
        else:raise ValueError('unsupported_tracker_action')
        return self.evaluate('const t=window['+key+'];if(!t)return JSON.stringify({ok:false});return JSON.stringify('+call+');')
    def observe(self):
        s=self.command('read')
        if s.get('state') not in STATES:raise RuntimeError('unknown_tracker_state')
        if s['state'] in ('awaiting_selection','verifying_selection','awaiting_preview'):
            return s
        if s.get('selection_hash_verified') is not True or s.get('preview_continuity_observed') is not True or s.get('upload_integrity_verified') is not False or s.get('delivery_confirmed') is not False:
            raise RuntimeError('tracker_evidence_missing')
        if not isinstance(s.get('draft_id'),str) or not UUID.fullmatch(s['draft_id']) or type(s.get('retry_count')) is not int or not 0<=s['retry_count']<=3 or type(s.get('retry_control_verified')) is not bool:
            raise RuntimeError('invalid_tracker_identity')
        return s
    def checked(self,r,d):
        if r!=self.request or d!=self.descriptor:raise RuntimeError('tracker_binding_mismatch')
    def snapshot(self,r,d):
        self.checked(r,d);s=self.observe()
        if s['state'] not in ('failed','loading','ui_ready') or s['state']=='failed' and s['retry_control_verified'] is not True:raise RuntimeError('retry_state_not_verified')
        return RetrySnapshot(s['draft_id'],s['state'],s['retry_count'],True)
    def retry_once(self,r,d,draft_id,count):
        self.checked(r,d)
        if not self.retry_authorized or not isinstance(draft_id,str) or not UUID.fullmatch(draft_id) or type(count) is not int or not 0<=count<3:raise RuntimeError('retry_not_authorized')
        if not verify_staged(self.staged):raise RuntimeError('staged_file_not_verified')
        result=self.command('retry',(draft_id,count))
        if type(result.get('retry_count')) is not int or result['retry_count']!=count+1:raise RuntimeError('retry_receipt_not_verified')
    def close(self):
        if self.closed:return
        try:
            if self.armed:
                key=json.dumps(self.key)
                self.evaluate('const t=window['+key+'];if(t){t.cancel();delete window['+key+'];}return JSON.stringify({ok:true,send_authorized:false});')
        except Exception:
            # Context loss is never repaired by navigation or retry.
            pass
        finally:self.closed=True
