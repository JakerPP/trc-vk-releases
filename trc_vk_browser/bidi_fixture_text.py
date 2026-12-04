"""Direct Firefox BiDi adapter for a single isolated synthetic text-send fixture.
No production VK writes, navigation, or caller-provided JavaScript.
"""
import json
import re
import time
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlsplit
from send_coordinator import Snapshot

class BidiFixtureTextAdapter:
    def __init__(self,client,request,url):
        request.validate()
        if not isinstance(url,str) or not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/im/convo/[0-9]{1,20}',url):
            raise ValueError('fixture_origin_required')
        if request.target!='https://vk.ru'+urlsplit(url).path or request.conversation!='Synthetic recipient':
            raise ValueError('fixture_binding_required')
        self.client=client;self.request=request;self.url=url;self.context=None;self.clicked=False
        root=Path(__file__).resolve().parent
        self.source=(root/'history_scan.js').read_text(encoding='utf-8')+'\n'+(root/'fixture_send_dom.js').read_text(encoding='utf-8')
    def _context(self):
        from bidi_document_tracker import is_vk_messenger
        rows=self.client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
        if not isinstance(rows,list):raise RuntimeError('fixture_context_not_verified')
        if any(is_vk_messenger(x.get('url','')) for x in rows if isinstance(x,dict)):
            raise RuntimeError('live_context_present')
        matches=[x for x in rows if isinstance(x,dict) and x.get('url')==self.url]
        if len(matches)!=1:raise RuntimeError('fixture_context_not_verified')
        ctx=matches[0].get('context')
        if not isinstance(ctx,str) or not ctx or len(ctx)>512 or self.context is not None and ctx!=self.context:
            raise RuntimeError('fixture_context_changed')
        self.context=ctx
        return ctx
    def _call(self,action,request):
        if request!=self.request or action not in ('snapshot','draft','click'):raise RuntimeError('fixture_binding_required')
        ctx=self._context()
        expr='(()=>{if(location.href!=='+json.dumps(self.url)+')return null;'+self.source+'\nreturn JSON.stringify(fixtureSendCommand('+json.dumps(action)+','+json.dumps(asdict(request))+',"Synthetic owner"));})()'
        if action=='click':
            if self.clicked:raise RuntimeError('click_already_invoked')
            self.clicked=True
        result=self.client.call('script.evaluate',{'expression':expr,'target':{'context':ctx},'awaitPromise':False,'resultOwnership':'none'})
        value=result.get('result',{}).get('value')
        if result.get('type')!='success' or not isinstance(value,str) or len(value)>12000:raise RuntimeError('fixture_result_not_verified')
        data=json.loads(value)
        if not isinstance(data,dict) or data.get('ok') is not True:raise RuntimeError('fixture_dom_command_failed')
        if set(data)!=({'ok','snapshot'} if action=='snapshot' else {'ok'}):raise RuntimeError('fixture_result_not_verified')
        return data
    def snapshot(self,request):
        return Snapshot(**self._call('snapshot',request)['snapshot'])
    def prepare_draft(self,request):
        self._call('draft',request)
    def click_once(self,request):
        self._call('click',request)
    def observe(self,request):
        for _ in range(6):
            state=self.snapshot(request)
            if state.draft=='' and state.matching_messages==1 and state.matching_outgoing==1:return state
            time.sleep(.1)
        return state
