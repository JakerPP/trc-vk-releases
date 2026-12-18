"""Owner-only bounded search and dialog navigation. No sending or arbitrary script."""
import json
import re
import time
from pathlib import Path
from vk_readonly import messenger_url, openable_url, execute
from contacts_book import resolve_candidates, contact_command, route, candidate_route, profile, time_value

ROOT=Path(__file__).resolve().parent
def fail(error):
    return dict(ok=False,error=error,send_authorized=False)
def find_dialog(client,request):
    if not isinstance(request,dict):return fail('invalid_request')
    action=request.get('action')
    local_inspection=action=='owner_inspect_local_candidate'
    inspecting=action=='owner_inspect_candidate' or local_inspection
    fields={'action','query','conversation'}|({'candidate_index','expected_count'} if inspecting else set())
    if set(request)!=fields or action not in ('owner_find_dialog','owner_recipient_details','owner_inspect_candidate','owner_inspect_local_candidate'):
        return fail('invalid_request')
    if inspecting and (type(request['candidate_index']) is not int or type(request['expected_count']) is not int or not 0<=request['candidate_index']<request['expected_count']<=10):
        return fail('invalid_candidate_index')
    query,label=request['query'],request['conversation']
    if any(not isinstance(v,str) or not v.strip() or len(v)>200 or any(ord(c)<32 for c in v) or v!=' '.join(v.split()) for v in (query,label)):
        return fail('invalid_search')
    try:
        def current():
            matches=[c for c in client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[]) if isinstance(c,dict) and messenger_url(c.get('url',''))]
            if len(matches)!=1:raise ValueError('one_messenger_tab_required')
            return matches[0]
        tab=current()
        context,url=tab['context'],tab['url']
        if not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im(?:/?(?:\?entrypoint=list_all)?|/convo/[0-9]{1,20}/?(?:\?entrypoint=list_all)?|/convo/[0-9]{1,20}\?entrypoint=conversations_search)',url):
            return fail('search_context_not_verified')
        source=(ROOT/'recipient_search.js').read_text(encoding='utf-8')
        def command(action,expected_signature=None):
            now=current()
            if now.get('context')!=context or now.get('url')!=url:raise ValueError('search_context_changed')
            payload=dict(query=query,conversation=label,url=url)
            if inspecting:payload.update(candidate_index=request['candidate_index'],expected_count=request['expected_count'])
            if expected_signature is not None:payload['expected_signature']=expected_signature
            expression='(()=>{'+source+'\nreturn JSON.stringify(recipientSearch('+json.dumps(action)+','+json.dumps(payload)+'));})()'
            raw=client.call('script.evaluate',{'expression':expression,'target':{'context':context},'awaitPromise':False,'resultOwnership':'none'})
            value=raw.get('result',{}).get('value')
            if raw.get('type')!='success' or not isinstance(value,str) or len(value)>16000:raise ValueError('search_result_not_verified')
            result=json.loads(value)
            if not isinstance(result,dict) or type(result.get('ok')) is not bool:raise ValueError('search_result_not_verified')
            if result['ok'] is False:
                if not re.fullmatch('[a-z_]{1,80}',str(result.get('error',''))):raise ValueError('search_result_not_verified')
                error=fail(result['error'])
                if result['error'] in ('search_results_not_verified','search_results_loading'):
                    reason=result.get('reason')
                    if reason in ('tab_count','container_count','section_boundary','row_nesting_or_limit','visible_loading_indicator','title_count','title_parts','title_value','row_structure_limit'):error['reason']=reason
                if result['error']=='candidate_set_changed':
                    for key in ('exact_count','visible_exact_count','rendered_count'):
                        value=result.get(key)
                        if type(value) is int and 0<=value<=100:error[key]=value
                return error
            return result
        entry=command('open_search')
        if not entry['ok']:return entry
        if entry.get('state') not in ('already_open','opening'):return fail('search_entry_not_verified')
        for _ in range(4):
            ready=command('inspect')
            if ready.get('ok') and ready.get('field_count')==1:break
            time.sleep(.3)
        else:return fail('search_field_not_verified')
        entered=command('set_query')
        if not entered.get('ok') or entered.get('state')!='query_set':return fail(entered.get('error','search_query_not_verified'))
        details_only=action=='owner_recipient_details'
        stable=None
        consecutive=0
        observed=[]
        observations=[]
        last=None
        # A delayed search response can transiently show a subset. Require
        # four consecutive identical snapshots across ~2.1 seconds. Reset
        # on loading, unreadable state or any count/visibility/shape change.
        for _ in range(8):
            time.sleep(.7)
            candidates=command('candidates')
            if not candidates.get('ok'):
                if candidates.get('error') not in ('search_results_not_verified','search_results_loading'):return candidates
                observations.append(dict(state='rejected',error=candidates['error'],reason=candidates.get('reason','unknown')))
                stable=None;consecutive=0
                continue
            names=candidates.get('labels')
            count=candidates.get('exact_count')
            visible_count=candidates.get('visible_exact_count')
            total=candidates.get('rendered_count')
            signature=candidates.get('signature')
            if (candidates.get('scope')!='rendered_search_candidates_only' or candidates.get('complete') is not False or
                candidates.get('send_authorized') is not False or any(type(v) is not int for v in (count,visible_count,total)) or
                not 0<=visible_count<=count<=total<=100 or not isinstance(signature,str) or not re.fullmatch('[0-9a-f]{16}',signature) or
                not isinstance(names,list) or len(names)>25 or any(not isinstance(n,str) or not n or len(n)>200 for n in names)):
                return fail('search_result_not_verified')
            local_count=candidates.get('local_exact_count',0)
            if type(local_count) is not int or not 0<=local_count<=count:return fail('search_result_not_verified')
            local_boundary=candidates.get('local_boundary_verified',False)
            if type(local_boundary) is not bool:return fail('search_result_not_verified')
            key=(signature,count,visible_count,total,local_count,local_boundary,tuple(names))
            last=dict(exact_count=count,visible_exact_count=visible_count,rendered_count=total,local_exact_count=local_count,local_boundary_verified=local_boundary)
            observed.append(count)
            observations.append(dict(state='accepted',exact_count=count,visible_exact_count=visible_count,rendered_count=total,same_as_previous=stable==key))
            consecutive=consecutive+1 if stable==key else 1
            stable=key
            if consecutive>=4:break
        else:return dict(fail('candidate_set_unstable'),observed_exact_counts=observed,observations=observations,complete=False,**(last or {}))
        if inspecting:
            if local_inspection and not local_boundary:return fail('local_boundary_not_verified')
            if (local_count if local_inspection else count)!=request['expected_count'] or (not local_inspection and visible_count!=count):
                return dict(fail('candidate_set_changed'),expected_count=request['expected_count'],observed_exact_counts=observed,observations=observations,**last)
        elif not details_only:
            if count>1 and not 1<=local_count<=count:
                return dict(fail('ambiguous_recipient'),**last)
            if count<=1 and (count!=1 or visible_count!=1):return dict(fail('recipient_not_uniquely_visible'),**last)
        if details_only:
            details=command('details',signature)
            if not details.get('ok'):return details
            rows=details.get('candidates')
            if not isinstance(rows,list) or len(rows)!=count or sum(isinstance(r,dict) and r.get('visible') is True for r in rows)!=visible_count:return dict(fail('candidate_set_changed'),**last)
            resolved=resolve_candidates(details,label)
            if resolved.get('ok'):resolved.update(last,observed_exact_counts=observed,observations=observations,stable_observations=consecutive)
            return resolved
        recent=not inspecting and count>1
        opened=command('inspect_local_match' if local_inspection else 'inspect_match' if inspecting else 'open_recent' if recent else 'open_match',signature)
        if not opened.get('ok'):return opened
        if opened.get('state')!=('opening_for_inspection' if inspecting else 'opening_match') or opened.get('send_authorized') is not False:return fail('navigation_outcome_unverified')
        selection={}
        if recent:
            if (opened.get('selection_rule')!='latest_verified_message' or not candidate_route(opened.get('selected_url'))
                or not time_value(opened.get('last_message_at')) or type(opened.get('compared_count')) is not int
                or opened['compared_count']!=local_count):
                return fail('navigation_outcome_unverified')
            selection={k:opened[k] for k in ('selection_rule','last_message_at','compared_count')}
        # Read-only bounded diagnostics after a single click; never repeat it.
        post_open=[]
        for _ in range(5):
            time.sleep(.35)
            now=current()
            if now.get('context')!=context:return fail('navigation_context_changed')
            if not candidate_route(now.get('url','')):
                post_open.append('route_not_verified')
                continue
            actual=execute(client,{'action':'current_dialog'})
            if actual.get('ok') and actual.get('conversation')==label and actual.get('dialog_url')==now['url']:
                if inspecting:
                    return inspect_open_candidate(client,context,now['url'],label,request['candidate_index'])
                if recent and now['url'].split('?')[0]!=opened['selected_url'].split('?')[0]:
                    return fail('selected_dialog_mismatch')
                return dict(ok=True,scope='owner_dialog_opened_only',**selection,conversation=label,dialog_url=now['url'],account_identity_verified=False,recipient_profile_verified=False,send_authorized=False)
            if actual.get('ok') is True:
                post_open.append('title_or_route_mismatch')
            else:
                reason=actual.get('error')
                post_open.append(reason if reason in ('dialog_url_not_verified','dialog_url_mismatch','conversation_not_verified','message_region_not_verified','authentication_screen','invalid_ui_result') else 'current_dialog_unverified')
        return dict(fail('opened_dialog_not_verified'),post_open_observations=post_open)
    except Exception:return fail('search_operation_unverified')

# Recheck the actual authenticated owner's navigation and the recipient header
# against the confirmed local record. No name-only route guess or sending.
CONTACT_IDENTITY_SCRIPT=r'''((expected,owner,recipient,stage)=>{
 const fail=()=>JSON.stringify({ok:false});
 if(location.href!==expected)return fail();
 const vis=e=>{if(!e?.isConnected||!e.getClientRects().length)return false;
   const r=e.getBoundingClientRect();if(r.bottom<=0||r.right<=0||r.top>=innerHeight||r.left>=innerWidth)return false;
   for(let a=e;a;a=a.parentElement){const s=getComputedStyle(a);if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;}return true;};
 if([...document.querySelectorAll('input[type=password],input[autocomplete="one-time-code"],[role="dialog"],[aria-modal="true"]')].some(vis))return fail();
 const path=e=>{try{const x=new URL(e.getAttribute('href'),location.origin);return x.origin===location.origin&&!x.username&&!x.password&&!x.hash&&!x.search&&/^\/id[1-9][0-9]{0,19}$/.test(x.pathname)?x.pathname:null;}catch{return null;}};
 const own=[...document.querySelectorAll('nav a[href],[role="navigation"] a[href]')].filter(e=>vis(e)&&!e.closest('.ConvoMain,.ConvoList,[role="menu"]')&&['Моя страница','My profile','Мой профиль'].includes((e.getAttribute('aria-label')||e.innerText).trim()));
 if(own.length!==1||path(own[0])!==owner)return fail();
 if(stage==='before')return JSON.stringify({ok:true,owner_verified:true});
 const mains=[...document.querySelectorAll('.ConvoMain')].filter(vis);
 if(mains.length!==1)return fail();
 const heads=[...mains[0].querySelectorAll('.ConvoHeader .ConvoHeader__title .ConvoTitle__author')].filter(vis);
 if(heads.length!==1)return fail();
 const link=heads[0].closest('a[href]');
 if(!link||!vis(link)||path(link)!==recipient)return fail();
 const label=heads[0].innerText.trim().replace(/\s+/g,' ');
 if(!label||label.length>200)return fail();
 return JSON.stringify({ok:true,owner_verified:true,recipient_verified:true,conversation:label});
})'''
def open_saved_contact(client,request):
    if not isinstance(request,dict) or set(request)!={'action','owner_profile','alias'} or request.get('action')!='owner_contact_open':return fail('invalid_contact_request')
    saved=contact_command(dict(request,action='owner_contact_lookup'))
    if not saved.get('ok'):return saved
    try:
        def current():
            matches=[c for c in client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[]) if isinstance(c,dict) and messenger_url(c.get('url',''))]
            if len(matches)!=1:raise ValueError('one_messenger_tab_required')
            return matches[0]
        before=current();context=before['context'];target=saved['dialog_url']
        if not route(target) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im(?:/?(?:\?entrypoint=list_all)?|/convo/[0-9]{1,20}/?(?:\?entrypoint=list_all)?|/convo/[0-9]{1,20}\?entrypoint=conversations_search)',before['url']):return fail('contact_route_not_verified')
        def identity(url,stage):
            args=[url,saved['owner_profile'],saved['recipient_profile'],stage]
            expression=CONTACT_IDENTITY_SCRIPT+'('+','.join(json.dumps(x) for x in args)+')'
            raw=client.call('script.evaluate',{'expression':expression,'target':{'context':context},'awaitPromise':False,'resultOwnership':'none'})
            value=raw.get('result',{}).get('value')
            if raw.get('type')!='success' or not isinstance(value,str) or len(value)>4000:return None
            result=json.loads(value)
            return result if isinstance(result,dict) and result.get('ok') is True else None
        if identity(before['url'],'before')!={'ok':True,'owner_verified':True}:return fail('owner_profile_not_verified')
        if before['url']!=target:
            navigated=client.call('browsingContext.navigate',{'context':context,'url':target,'wait':'interactive'})
            if navigated.get('url')!=target:return fail('contact_navigation_not_verified')
        for _ in range(4):
            now=current()
            if now.get('context')!=context or now.get('url')!=target:return fail('contact_navigation_not_verified')
            proof=identity(target,'after')
            if proof and set(proof)=={'ok','owner_verified','recipient_verified','conversation'} and proof['owner_verified'] is True and proof['recipient_verified'] is True and isinstance(proof['conversation'],str) and 0<len(proof['conversation'])<=200:
                actual=execute(client,{'action':'current_dialog'})
                if actual.get('ok') and actual.get('dialog_url')==target and actual.get('conversation')==proof['conversation']:
                    return dict(ok=True,scope='owner_saved_contact_opened_only',conversation=proof['conversation'],dialog_url=target,owner_profile=saved['owner_profile'],recipient_profile=saved['recipient_profile'],account_identity_verified=True,recipient_profile_verified=True,send_authorized=False)
            time.sleep(.3)
        return fail('saved_recipient_not_verified')
    except Exception:return fail('contact_open_unverified')

# Metadata only, no message text. The displayed time is not necessarily the
# latest message. An exact absolute timestamp is returned only when visible
# and the unique history scroller is verified at its bottom.
CANDIDATE_EVIDENCE_SCRIPT=r'''((url,label)=>{
 const fail=()=>JSON.stringify({ok:false});
 if(location.href!==url)return fail();
 const vis=e=>{if(!e?.isConnected||!e.getClientRects().length)return false;
   const r=e.getBoundingClientRect();if(r.bottom<=0||r.right<=0||r.top>=innerHeight||r.left>=innerWidth)return false;
   for(let a=e;a;a=a.parentElement){const s=getComputedStyle(a);if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;}return true;};
 const all=(root,sel)=>[...root.querySelectorAll(sel)].filter(vis);
 if(all(document,'input[type=password],input[autocomplete="one-time-code"],[role="dialog"],[aria-modal="true"]').length)return fail();
 const mains=all(document,'.ConvoMain');
 if(mains.length!==1)return fail();
 const main=mains[0],heads=all(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author'),logs=all(main,'.ConvoHistory__content');
 if(heads.length!==1||heads[0].innerText.trim().replace(/\s+/g,' ')!==label||logs.length!==1)return fail();
 const link=heads[0].closest('a[href]');let recipient=null;
 if(link&&vis(link)){try{const u=new URL(link.getAttribute('href'),location.origin);
   if(u.origin===location.origin&&!u.username&&!u.password&&!u.hash&&!u.search&&/^\/id[1-9][0-9]{0,19}$/.test(u.pathname))recipient=u.pathname;
 }catch{}}
 const log=logs[0],rows=all(log,'.ConvoHistory__flow .ConvoHistory__messageBlock .ConvoHistory__messageWrapper .ConvoMessageWithoutBubble').filter(e=>e.closest('.ConvoMain')===main&&!e.parentElement.closest('.ConvoMessageWithoutBubble'));
 if(rows.length>250||new Set(rows.map(e=>e.id)).size!==rows.length||rows.some(e=>!e.id))return fail();
 const scrollers=[log,...all(log,'*')].filter(e=>e.clientHeight>0&&e.scrollHeight>e.clientHeight+2&&['auto','scroll'].includes(getComputedStyle(e).overflowY)&&rows.every(row=>e.contains(row)));
 const bottom=scrollers.length===1&&Math.abs(scrollers[0].scrollHeight-scrollers[0].clientHeight-scrollers[0].scrollTop)<=2;
 let last=null,display=null;
 if(rows.length){
   const end=rows[rows.length-1],dates=all(end,'.ConvoMessageInfoWithoutBubbles__date').filter(e=>e.closest('.ConvoMessageWithoutBubble')===end);
   if(dates.length===1){
     const text=dates[0].innerText.trim();if(text&&text.length<=100)display=text;
     const times=all(dates[0],'time[datetime]');
     const t=dates[0].matches('time[datetime]')?dates[0].getAttribute('datetime'):times.length===1?times[0].getAttribute('datetime'):null;
     if(bottom&&typeof t==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?(?:Z|[+-]\d\d:\d\d)$/.test(t)&&Number.isFinite(Date.parse(t)))last=new Date(t).toISOString();
   }
 }
 return JSON.stringify({ok:true,profile_path:recipient,visible_message_count:rows.length,history_bottom_observed:bottom,last_visible_display_time:display,last_message_at:last});
})'''
def inspect_open_candidate(client,context,url,label,index):
    if not candidate_route(url):return fail('candidate_route_not_verified')
    try:
        expression=CANDIDATE_EVIDENCE_SCRIPT+'('+json.dumps(url)+','+json.dumps(label)+')'
        raw=client.call('script.evaluate',{'expression':expression,'target':{'context':context},'awaitPromise':False,'resultOwnership':'none'})
        value=raw.get('result',{}).get('value')
        if raw.get('type')!='success' or not isinstance(value,str) or len(value)>4000:return fail('candidate_evidence_unverified')
        evidence=json.loads(value)
        if not isinstance(evidence,dict) or set(evidence)!={'ok','profile_path','visible_message_count','history_bottom_observed','last_visible_display_time','last_message_at'} or evidence['ok'] is not True:return fail('candidate_evidence_unverified')
        if evidence['profile_path'] is not None and not profile(evidence['profile_path']):return fail('candidate_evidence_unverified')
        if type(evidence['visible_message_count']) is not int or not 0<=evidence['visible_message_count']<=250 or type(evidence['history_bottom_observed']) is not bool:return fail('candidate_evidence_unverified')
        if evidence['last_visible_display_time'] is not None and (not isinstance(evidence['last_visible_display_time'],str) or not 0<len(evidence['last_visible_display_time'])<=100):return fail('candidate_evidence_unverified')
        if evidence['last_message_at'] is not None and (not evidence['history_bottom_observed'] or not time_value(evidence['last_message_at'])):return fail('candidate_evidence_unverified')
        return dict(evidence,scope='owner_candidate_inspection_only',candidate_index=index,conversation=label,dialog_url=url,account_identity_verified=False,recipient_profile_verified=False,send_authorized=False)
    except Exception:return fail('candidate_evidence_unverified')
