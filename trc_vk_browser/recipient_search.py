"""Owner-only bounded search and dialog navigation. No sending or arbitrary script."""
import json
import re
import time
from pathlib import Path
from vk_readonly import messenger_url, openable_url, execute

ROOT=Path(__file__).resolve().parent
def fail(error):
    return dict(ok=False,error=error,send_authorized=False)
def find_dialog(client,request):
    if not isinstance(request,dict) or set(request)!={'action','query','conversation'} or request.get('action')!='owner_find_dialog':
        return fail('invalid_request')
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
        if not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im(?:/convo/[0-9]{1,20})?/?(?:\?entrypoint=list_all)?',url):
            return fail('search_context_not_verified')
        source=(ROOT/'recipient_search.js').read_text(encoding='utf-8')
        def command(action):
            now=current()
            if now.get('context')!=context or now.get('url')!=url:raise ValueError('search_context_changed')
            payload=dict(query=query,conversation=label,url=url)
            expression='(()=>{'+source+'\nreturn JSON.stringify(recipientSearch('+json.dumps(action)+','+json.dumps(payload)+'));})()'
            raw=client.call('script.evaluate',{'expression':expression,'target':{'context':context},'awaitPromise':False,'resultOwnership':'none'})
            value=raw.get('result',{}).get('value')
            if raw.get('type')!='success' or not isinstance(value,str) or len(value)>16000:raise ValueError('search_result_not_verified')
            result=json.loads(value)
            if not isinstance(result,dict) or type(result.get('ok')) is not bool:raise ValueError('search_result_not_verified')
            if result['ok'] is False:
                if not re.fullmatch('[a-z_]{1,80}',str(result.get('error',''))):raise ValueError('search_result_not_verified')
                return fail(result['error'])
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
        stable=None
        for _ in range(6):
            time.sleep(.4)
            candidates=command('candidates')
            if not candidates.get('ok'):
                if candidates.get('error')!='search_results_not_verified':return candidates
                continue
            names=candidates.get('labels')
            count=candidates.get('exact_count')
            if (candidates.get('scope')!='rendered_search_candidates_only' or candidates.get('complete') is not False or
                candidates.get('send_authorized') is not False or type(count) is not int or not 0<=count<=100 or
                not isinstance(names,list) or len(names)>25 or any(not isinstance(n,str) or not n or len(n)>200 for n in names)):
                return fail('search_result_not_verified')
            if count>1:return fail('ambiguous_recipient')
            if count==1 and label in names and stable==names:break
            stable=names
        else:return dict(fail('recipient_not_uniquely_visible'),candidates=stable or [],complete=False)
        opened=command('open_match')
        if not opened.get('ok'):return opened
        if opened.get('state')!='opening_match' or opened.get('send_authorized') is not False:return fail('navigation_outcome_unverified')
        for _ in range(5):
            time.sleep(.35)
            now=current()
            if now.get('context')!=context:return fail('navigation_context_changed')
            if not openable_url(now.get('url','')):continue
            actual=execute(client,{'action':'current_dialog'})
            if actual.get('ok') and actual.get('conversation')==label and actual.get('dialog_url')==now['url']:
                return dict(ok=True,scope='owner_dialog_opened_only',conversation=label,dialog_url=now['url'],account_identity_verified=False,recipient_profile_verified=False,send_authorized=False)
        return fail('opened_dialog_not_verified')
    except Exception:return fail('search_operation_unverified')
