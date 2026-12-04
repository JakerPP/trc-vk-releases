"""Owner-only read-only document preview inspection. No upload or send."""
import json
import re
from pathlib import Path
from vk_readonly import messenger_url

SOURCE=Path(__file__).with_name('attachment_preview.js')
ERRORS={'invalid_route','invalid_request','context_not_verified','editor_not_verified','preview_not_verified','file_input_not_verified','context_changed'}
KEYS={'ok','scope','state','preview_count','exact_name_count','loading_count','display_size','editor_empty','submit_count','modal_count','upload_integrity_verified','send_authorized','delivery_confirmed'}
def fail(code):return {'ok':False,'error':code,'send_authorized':False}
def inspect_attachment(client,request):
    if not isinstance(request,dict) or set(request)!={'action','conversation','dialog_url','filename'} or request['action']!='inspect_attachment':
        return fail('invalid_request_fields')
    url,label,name=(request[k] for k in ('dialog_url','conversation','filename'))
    if not isinstance(url,str) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im/convo/[0-9]{1,20}(?:\?entrypoint=(?:list_all|popular_suggestions))?',url):
        return fail('invalid_route')
    if not isinstance(label,str) or not label.strip() or len(label)>200 or any(ord(c)<32 for c in label):
        return fail('invalid_request')
    if not isinstance(name,str) or not 1<=len(name)<=255 or any(ord(c)<32 or c in '/\\' for c in name):
        return fail('invalid_request')
    contexts=client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
    matches=[c for c in contexts if messenger_url(c.get('url',''))]
    if len(matches)!=1:return fail('one_messenger_tab_required')
    if matches[0].get('url')!=url:return fail('dialog_url_mismatch')
    expression='(()=>{'+SOURCE.read_text(encoding='utf-8')+'\nreturn JSON.stringify(readAttachmentPreview('+','.join(json.dumps(x) for x in (label,url,name))+'));})()'
    result=client.call('script.evaluate',{'expression':expression,'target':{'context':matches[0]['context']},'awaitPromise':False,'resultOwnership':'none'})
    try:
        raw=result.get('result',{}).get('value')
        data=json.loads(raw) if result.get('type')=='success' and isinstance(raw,str) and len(raw)<=3000 else None
    except (ValueError,TypeError):return fail('invalid_ui_result')
    if not isinstance(data,dict):return fail('invalid_ui_result')
    if data.get('ok') is False:
        return fail(data['error']) if set(data)=={'ok','error','send_authorized'} and data['error'] in ERRORS and data['send_authorized'] is False else fail('invalid_ui_result')
    if set(data)!=KEYS or data['ok'] is not True or data['scope']!='live_attachment_preview_only' or data['state'] not in ('absent','loading','failed','ui_ready','unverified'):
        return fail('invalid_ui_result')
    if any(data[k] is not False for k in ('send_authorized','upload_integrity_verified','delivery_confirmed')) or type(data['editor_empty']) is not bool:return fail('invalid_ui_result')
    if any(type(data[k]) is not int or not 0<=data[k]<=100 for k in ('preview_count','exact_name_count','loading_count','submit_count','modal_count')):return fail('invalid_ui_result')
    n=data['preview_count']
    if n>20 or data['exact_name_count']>n or data['loading_count']>n:return fail('invalid_ui_result')
    if data['display_size'] is not None and (not isinstance(data['display_size'],str) or len(data['display_size'])>80 or n!=1 or data['exact_name_count']!=1):return fail('invalid_ui_result')
    if data['state']!='unverified' and (not data['editor_empty'] or data['modal_count']!=0):return fail('invalid_ui_result')
    if data['state']=='absent' and n!=0:return fail('invalid_ui_result')
    if data['state'] in ('loading','failed','ui_ready') and (n!=1 or data['exact_name_count']!=1):return fail('invalid_ui_result')
    if data['state']=='loading' and data['loading_count']!=1:return fail('invalid_ui_result')
    if data['state']=='ui_ready' and (data['loading_count'] or data['submit_count']!=1):return fail('invalid_ui_result')
    # Size text is unnecessary at the control boundary; never export raw DOM text.
    data.pop('display_size')
    return data
