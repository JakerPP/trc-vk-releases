"""Owner-local, fixed Saved Messages test. Never add these actions to the bridge.
The UI must obtain explicit consent; history observation is not delivery proof.
"""
import json
import re
import secrets
import time
import uuid
from pathlib import Path
from vk_send_guard import Intent, Journal, SendBlocked
from vk_readonly import messenger_url
from receipt_observation import Observation, record_observation

# Private owner-specific experiment; not part of the portable distribution.
URL = 'https://vk.ru/im/convo/55747495?entrypoint=list_all'
LABEL = 'Избранное'
TEXT = 'TRC VK TEST 002'
BASELINE = 'TRC VK TEST 001'
OP = str(uuid.uuid5(uuid.NAMESPACE_URL, URL + '\n' + TEXT))
INTENT = Intent(OP, LABEL, URL, TEXT)
ACTIONS = frozenset({'owner_test_preview', 'owner_test_submit', 'owner_test_status'})
SCRIPT = r'''(p => {
 const fail=error=>JSON.stringify({ok:false,error});
 if(location.href!==p.url) return fail('dialog_url_mismatch');
 const visible=e=>{
   if(!e||!e.isConnected||!e.getClientRects().length) return false;
   let r=e.getBoundingClientRect(),l=Math.max(0,r.left),t=Math.max(0,r.top),right=Math.min(innerWidth,r.right),bottom=Math.min(innerHeight,r.bottom);
   for(let a=e;a;a=a.parentElement){const s=getComputedStyle(a),b=a.getBoundingClientRect();
     if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;
     if(a!==e&&s.overflowX!=='visible'){l=Math.max(l,b.left+a.clientLeft);right=Math.min(right,b.left+a.clientLeft+a.clientWidth);}
     if(a!==e&&s.overflowY!=='visible'){t=Math.max(t,b.top+a.clientTop);bottom=Math.min(bottom,b.top+a.clientTop+a.clientHeight);}
   }return right>l&&bottom>t;
 };
 const all=(root,s)=>[...root.querySelectorAll(s)].filter(visible);
 const one=(root,s)=>{const a=all(root,s);return a.length===1?a[0]:null;};
 if(all(document,'input[type=password],input[autocomplete=one-time-code]').length)return fail('authentication_screen');
 const main=one(document,'.ConvoMain');if(!main)return fail('conversation_not_verified');
 const head=one(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
 const log=one(main,'.ConvoHistory__content .ConvoHistory__flow');
 const wrap=one(main,'.ConvoMain__composerWrapper');
 const composer=wrap&&one(wrap,'.ConvoMain__composer');
 const editor=composer&&one(composer,'[contenteditable]');
 if(!head||head.innerText.trim()!==p.label||!log||!editor||!editor.isContentEditable||editor.matches(':disabled,[aria-disabled=true]'))return fail('conversation_or_editor_not_verified');
 const expected=p.mode==='observe'?'':p.text;
 if(editor.innerText.trim()!==expected || (expected&&editor.innerText!==expected))return fail('draft_not_verified');
 // Fail closed on unexpected visible content or known attachment/edit/reply markers.
 if(wrap.innerText.trim()!==expected || [...wrap.querySelectorAll('input[type=file]')].some(e=>e.files?.length) ||
 all(wrap,'.ConvoMessageWithoutBubble__mediaAttachments,[contenteditable=false] img,video,audio,iframe').length ||
 all(wrap,'[class]').some(e=>[...e.classList].some(c=>/reply|editmessage|forward|attach(?:ment)?preview|mediaattachment|uploadpreview|quotedmessage/i.test(c))))return fail('composer_has_extra_content');
 const walker=document.createTreeWalker(log,NodeFilter.SHOW_TEXT),found={old:[],new:[]};let n=0;
 for(let node=walker.nextNode();node;node=walker.nextNode()){
   if(++n>5000)return fail('message_scan_limit');
   let k=node.nodeValue===p.baseline?'old':node.nodeValue===p.text?'new':null;if(!k)continue;
   const e=node.parentElement;if(!e||e.closest('button,input,textarea,[contenteditable],script,style'))return fail('marker_not_verified');
   const row=e.closest('.ConvoMessageWithoutBubble'),w=row?.closest('.ConvoHistory__messageWrapper'),b=w?.closest('.ConvoHistory__messageBlock');
   if(!row||!w||!b||!log.contains(b)||!visible(e)||!visible(row))return fail('marker_not_verified');
   const ids=[row,w,b].filter(x=>x.hasAttribute('id'));
   if(ids.length!==1||!ids[0].id||ids[0].id.length>128||!/^[-_a-zA-Z0-9:]+$/.test(ids[0].id)||document.querySelectorAll('[id]').length>10000||[...document.querySelectorAll('[id]')].filter(x=>x.id===ids[0].id).length!==1)return fail('identifier_not_verified');
   if(all(w,'.ConvoMessageInfoWithoutBubbles__statusIcon').length!==1)return fail('status_not_verified');
   found[k].push(ids[0].id);
 }
 if(found.old.length!==1)return fail('baseline_not_verified');
 if(p.mode==='observe'){
   if(found.old[0]!==p.baseline_id||found.new.length!==1||found.old[0]===found.new[0])return fail('new_history_not_verified');
   return JSON.stringify({ok:true,history_observed:true,delivery_confirmed:false});
 }
 if(found.new.length!==0)return fail('test_already_present');
 const button=one(composer,'button.ConvoComposer__button.ConvoComposer__sendButton--submit');
 if(!button||button.disabled||button.matches('[aria-disabled=true]')||!['отправить','отправить сообщение','send','send message'].includes((button.getAttribute('aria-label')||button.title||'').trim().toLowerCase()))return fail('send_control_not_verified');
 const r=button.getBoundingClientRect(),hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
 if(!hit||!button.contains(hit))return fail('send_control_obscured');
 if(p.mode==='preview')return JSON.stringify({ok:true,baseline_id:found.old[0]});
 if(p.mode!=='submit'||found.old[0]!==p.baseline_id)return fail('state_changed');
 // All checks above and the single click execute synchronously in one evaluation.
 button.click();return JSON.stringify({ok:true,click_invoked:true});
})'''

class OwnerTest:
    def __init__(self, directory=Path('/data/browser/trc-vk-owner-test')):
        self.directory=directory
        self.preview=None
    def evaluate(self, client, mode, baseline_id=None):
        contexts=client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
        matches=[c for c in contexts if messenger_url(c.get('url',''))]
        if len(matches)!=1 or matches[0].get('url')!=URL:
            return {'ok':False,'error':'dialog_url_mismatch'}
        p=dict(mode=mode,url=URL,label=LABEL,text=TEXT,baseline=BASELINE,baseline_id=baseline_id)
        raw=client.call('script.evaluate',{'expression':f'({SCRIPT})({json.dumps(p)})','target':{'context':matches[0]['context']},'awaitPromise':False,'resultOwnership':'none'})
        value=raw.get('result',{}).get('value')
        if raw.get('type')!='success' or not isinstance(value,str) or len(value)>2000: raise SendBlocked('invalid_browser_result')
        data=json.loads(value)
        if not isinstance(data,dict):raise SendBlocked('invalid_browser_result')
        return data
    def command(self, request, bidi):
        action=request.get('action')
        expected={'action','confirmation'} if action=='owner_test_submit' else {'action'}
        if action not in ACTIONS or set(request)!=expected:return {'ok':False,'error':'invalid_request_fields'}
        try:
            journal=Journal(self.directory)
            state=journal.status(OP)
            if action=='owner_test_status':
                evidence=None
                with journal.connect() as db:
                    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'").fetchone():
                        row=db.execute('SELECT history_observed FROM observations WHERE operation_id=?',(OP,)).fetchone()
                        if row is not None:evidence=bool(row[0])
                return {'ok':True,'state':state or 'not_attempted','history_observed':evidence,'delivery_confirmed':False,'automatic_retry_allowed':False}
            if state in ('attempting','uncertain','sent'):return {'ok':False,'error':'test_already_attempted','state':state}
            if action=='owner_test_preview':
                self.preview=None
                with bidi() as c: result=self.evaluate(c,'preview')
                i=result.get('baseline_id')
                if set(result)!={'ok','baseline_id'} or result['ok'] is not True or not isinstance(i,str) or not re.fullmatch(r'[-_a-zA-Z0-9:]{1,128}',i):return {'ok':False,'error':'preview_not_verified'}
                self.preview=(secrets.token_hex(16),time.monotonic()+300,i)
                return {'ok':True,'conversation':LABEL,'dialog_url':URL,'text':TEXT,'confirmation':self.preview[0],'expires_seconds':300}
            saved=self.preview;self.preview=None
            token=request['confirmation']
            if not saved or time.monotonic()>=saved[1] or not isinstance(token,str) or not secrets.compare_digest(token,saved[0]):return {'ok':False,'error':'confirmation_missing_or_expired'}
            # Check again before reserving. A restart invalidates the preview.
            with bidi() as c:
                result=self.evaluate(c,'preview')
                if result!={'ok':True,'baseline_id':saved[2]}:return {'ok':False,'error':'state_changed'}
                # Local explicit confirmation only; persistent reservation precedes mutation.
                journal.register(INTENT)
                journal.approve_locally(INTENT)
                journal.reserve(INTENT)
                observed=False
                try:
                    result=self.evaluate(c,'submit',saved[2])
                    if result=={'ok':True,'click_invoked':True}:
                        time.sleep(0.7)
                        observed=self.evaluate(c,'observe',saved[2])=={'ok':True,'history_observed':True,'delivery_confirmed':False}
                finally:
                    # Never mark delivery confirmed from UI structure alone.
                    journal.finish(INTENT,'uncertain')
                    record_observation(journal,INTENT,Observation(observed,reason='new_history_item_status_meaning_unverified' if observed else 'history_not_verified'))
                return {'ok':False,'state':'uncertain','history_observed':observed,'delivery_confirmed':False,'automatic_retry_allowed':False}
        except Exception:
            return {'ok':False,'error':'owner_test_unavailable_or_uncertain','automatic_retry_allowed':False}
