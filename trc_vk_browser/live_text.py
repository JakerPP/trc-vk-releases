"""Owner-only, explicit live text send. No arbitrary script or navigation.
Requires verified self-profile navigation and recipient history profile.
No automatic retry; all operations share the existing owner BrowserGate.
"""
import json
import re
from pathlib import Path
from dataclasses import asdict
from bidi_fixture_text import BidiFixtureTextAdapter
from send_coordinator import Request,execute_send
from send_journal import Journal, check_id
from vk_readonly import messenger_url

ROOT=Path(__file__).resolve().parent
PROFILE=re.compile(r'/[A-Za-z0-9_.]{1,100}')
def fail(error):
    return dict(ok=False,error=error,delivery_confirmed=False,automatic_retry_allowed=False)

def validate(request):
    if not isinstance(request,dict) or set(request)!={'action','operation_id','dialog_url','conversation','text','owner_profile','recipient_profile','confirmed'} or request['action']!='owner_send_text' or request['confirmed'] is not True:
        raise ValueError('explicit_confirmation_required')
    url=request['dialog_url']
    m=re.fullmatch(r'https://(?:vk\.ru|vk\.com)(/im/convo/[0-9]{1,20})(?:\?entrypoint=list_all)?',url) if isinstance(url,str) else None
    if not m:raise ValueError('invalid_target')
    # Stable journal key across the two supported host aliases and the optional
    # list_all provenance query. The adapter still verifies the exact live URL.
    r=Request(request['operation_id'],'https://vk.ru'+m.group(1),request['conversation'],request['text'])
    r.validate()
    if len(r.message)>500 or len(r.message.encode('utf-8'))>1000 or any(ord(c)<32 or ord(c)==127 for c in r.message) or any(ord(c)<32 for c in r.conversation):
        raise ValueError('invalid_text')
    profiles={k:request[k+'_profile'] for k in ('owner','recipient')}
    if any(not isinstance(v,str) or not PROFILE.fullmatch(v) or v in ('/.','/..') for v in profiles.values()) or profiles['owner']==profiles['recipient']:
        raise ValueError('profile_binding_required')
    return r,profiles

class LiveTextAdapter(BidiFixtureTextAdapter):
    def __init__(self,client,r,profiles,observed_url):
        self.client=client;self.request=r;self.url=observed_url;self.context=None;self.clicked=False;self.profiles=profiles
        self.source='\n'.join((ROOT/name).read_text(encoding='utf-8') for name in ('history_scan.js','conversation_evidence.js','live_text_dom.js'))
    def _context(self):
        rows=self.client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
        matches=[x for x in rows if isinstance(x,dict) and messenger_url(x.get('url',''))]
        if len(matches)!=1 or matches[0].get('url')!=self.url:raise RuntimeError('one_exact_messenger_required')
        ctx=matches[0].get('context')
        if not isinstance(ctx,str) or not ctx or self.context is not None and ctx!=self.context:raise RuntimeError('context_changed')
        self.context=ctx
        return ctx
    def _call(self,action,request):
        if request!=self.request or action not in ('snapshot','draft','click'):raise RuntimeError('binding_changed')
        ctx=self._context()
        expr='(()=>{if(location.href!=='+json.dumps(self.url)+')return null;'+self.source+'\nreturn JSON.stringify(liveTextCommand('+json.dumps(action)+','+json.dumps(asdict(request))+','+json.dumps(self.profiles)+',document,window,'+json.dumps(self.url)+'));})()'
        if action=='click':
            if self.clicked:raise RuntimeError('click_already_invoked')
            self.clicked=True
        result=self.client.call('script.evaluate',{'expression':expr,'target':{'context':ctx},'awaitPromise':False,'resultOwnership':'none'})
        value=result.get('result',{}).get('value')
        if result.get('type')!='success' or not isinstance(value,str) or len(value)>12000:raise RuntimeError('result_not_verified')
        data=json.loads(value)
        if not isinstance(data,dict) or data.get('ok') is not True:raise RuntimeError('live_dom_command_failed')
        if set(data)!=({'ok','snapshot'} if action=='snapshot' else {'ok'}):raise RuntimeError('result_not_verified')
        return data

def owner_send_text(client,request,root=Path('/data/browser')):
    try:r,profiles=validate(request)
    except (ValueError,TypeError):return fail('invalid_or_unconfirmed_send_request')
    # A single installation journal conservatively prevents an unresolved
    # operation from being retried under a different profile alias.
    try:
        folder=Path(root)/'text-send-v2'
        folder.mkdir(mode=0o700,exist_ok=True)
        if not Journal._private(folder,True):return fail('unsafe_journal_directory')
        return execute_send(Journal(folder),LiveTextAdapter(client,r,profiles,request['dialog_url']),r)
    except Exception:
        return fail('send_result_unverified_check_journal')

def owner_send_status(request,root=Path('/data/browser')):
    if not isinstance(request,dict) or set(request)!={'action','operation_id'} or request.get('action')!='owner_send_status':
        return fail('invalid_status_request')
    try:
        check_id(request['operation_id'])
        folder=Path(root)/'text-send-v2'
        if not folder.exists():return fail('operation_not_found')
        if not Journal._private(folder,True) or not Journal._private(folder/'send-operations-v1.sqlite3'):
            return fail('unsafe_journal_storage')
        return dict(Journal(folder).status(request['operation_id']),scope='owner_text_send_status_only')
    except Exception:return fail('journal_status_unverified')

def owner_text_preflight(client,request):
    if not isinstance(request,dict) or request.get('action')!='owner_text_preflight':return fail('invalid_request')
    try:
        r,profiles=validate(dict(request,action='owner_send_text'))
        s=LiveTextAdapter(client,r,profiles,request['dialog_url']).snapshot(r)
        from send_coordinator import checked
        if not checked(s,r):return fail('preflight_not_verified')
        return dict(ok=True,scope='owner_text_preflight_only',draft_empty=s.draft=='',duplicate_visible=s.matching_messages!=0,attachment_present=s.attachment_present,account_profile_matches=True,recipient_profile_matches=True,send_authorized=False,delivery_confirmed=False)
    except Exception:
        return fail('preflight_not_verified')

def owner_structured_history(client,request):
    if not isinstance(request,dict) or set(request)!={'action','conversation','dialog_url'} or request['action']!='owner_structured_history':
        return fail('invalid_request')
    label,url=request['conversation'],request['dialog_url']
    if not isinstance(label,str) or not label.strip() or len(label)>200 or any(ord(c)<32 for c in label) or not isinstance(url,str) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im/convo/[0-9]{1,20}(?:\?entrypoint=list_all)?',url):
        return fail('invalid_request')
    try:
        rows=client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
        matches=[x for x in rows if isinstance(x,dict) and messenger_url(x.get('url',''))]
        if len(matches)!=1 or matches[0].get('url')!=url:return fail('one_exact_messenger_required')
        source=(ROOT/'history_scan.js').read_text(encoding='utf-8')
        expression='(()=>{'+source+'\nreturn JSON.stringify(readStructuredHistory('+json.dumps(label)+','+json.dumps(url)+'));})()'
        result=client.call('script.evaluate',{'expression':expression,'target':{'context':matches[0]['context']},'awaitPromise':False,'resultOwnership':'none'})
        value=result.get('result',{}).get('value')
        if result.get('type')!='success' or not isinstance(value,str) or len(value)>100000:return fail('history_result_not_verified')
        data=json.loads(value)
        if not isinstance(data,dict) or data.get('ok') is not True or data.get('scope')!='structured_visible_history_only' or data.get('conversation')!=label or data.get('complete') is not False or data.get('delivery_confirmed') is not False:return fail('history_not_verified')
        messages=data.get('messages')
        if not isinstance(messages,list) or len(messages)>50:return fail('history_result_not_verified')
        fields={'dom_id','kind','text','author','display_time','status_icon_present'}
        for row in messages:
            if not isinstance(row,dict) or set(row)!=fields or not isinstance(row['text'],str) or len(row['text'])>4000 or row['kind'] not in ('text','sticker','media','unknown','mixed') or type(row['status_icon_present']) is not bool:return fail('history_result_not_verified')
            if not isinstance(row['dom_id'],str) or not re.fullmatch(r'[-_a-zA-Z0-9:]{1,128}',row['dom_id']):return fail('history_result_not_verified')
            if any(row[k] is not None and (not isinstance(row[k],str) or len(row[k])>n) for k,n in (('author',200),('display_time',100))):return fail('history_result_not_verified')
        if len({row['dom_id'] for row in messages})!=len(messages) or sum(len(row['text']) for row in messages)>12000:return fail('history_result_not_verified')
        return dict(ok=True,scope='structured_visible_history_only',conversation=label,messages=messages,complete=False,delivery_confirmed=False,account_identity_verified=False)
    except Exception:return fail('history_not_verified')
