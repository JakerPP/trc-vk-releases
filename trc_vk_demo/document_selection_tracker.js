'use strict';
// Candidate for a single in-page document selection session. Never selects,
// reloads or sends. Native retry is separately authorized and bounded. A preview match is continuity evidence, NOT remote
// file-integrity or recipient-account proof. Keep the controller in memory.
function documentSelectionTracker(scope,request,expected,doc=document,win=window){
  const fail=error=>({ok:false,error,send_authorized:false,upload_integrity_verified:false});
  if(!request||!expected||typeof request.conversation!=='string'||!request.conversation.trim()||
     !/^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$/.test(expected.name)||expected.name.includes('..')||
     !Number.isSafeInteger(expected.size)||expected.size<1||expected.size>5*1024*1024||
     !/^[0-9a-f]{64}$/.test(expected.sha256)||
     !((expected.name.endsWith('.pdf')&&expected.type==='application/pdf')||
       (expected.name.endsWith('.txt')&&expected.type==='text/plain')))return fail('invalid_descriptor');
  const url=win.location.href,origin=win.location.origin,path=win.location.pathname;
  if(!/^\/im\/convo\/[0-9]{1,20}$/.test(path)||win.location.search||win.location.hash)return fail('invalid_route');
  const live=scope==='live'&&['https://vk.ru','https://vk.com'].includes(origin)&&request.target===url;
  const fixture=scope==='fixture'&&win.location.protocol==='http:'&&win.location.hostname==='127.0.0.1'&&request.target==='https://vk.ru'+path&&request.conversation==='Synthetic recipient';
  if(!live&&!fixture)return fail('wrong_origin');
  if(request.authorized!==true)return fail('not_authorized');
  const vis=e=>{
    if(!e?.isConnected||!e.getClientRects().length)return false;
    for(let a=e;a;a=a.parentElement){
      const s=win.getComputedStyle(a);
      if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;
    }
    const r=e.getBoundingClientRect();
    return r.right>0&&r.bottom>0&&r.left<win.innerWidth&&r.top<win.innerHeight;
  };
  const one=(root,sel)=>{const es=[...root.querySelectorAll(sel)].filter(vis);return es.length===1?es[0]:null;};
  const main=one(doc,'.ConvoMain'),head=main&&one(main,'.ConvoHeader .ConvoTitle__author'),comp=main&&one(main,'.ConvoMain__composer');
  const editor=comp&&one(comp,'.ConvoComposer__input[contenteditable="true"]');
  const modal=one(doc,'.FilePicker__panel[role="dialog"],.FilePicker__panel[aria-modal="true"]');
  const title=modal&&one(modal,'h2,[role="heading"]'),uploader=modal&&one(modal,'.FilePicker__uploaderText');
  const chooser=modal&&[...modal.querySelectorAll('input[type=file]')];
  const modals=()=>[...doc.querySelectorAll('[role="dialog"],[aria-modal="true"]')].filter(vis);
  const inputs=()=>comp?[...comp.querySelectorAll('input[type=file]')]:[];
  const empty=()=>!!editor&&editor.isContentEditable&&!editor.innerText.trim()&&!editor.textContent.trim()&&!editor.querySelector('img,[contenteditable="false"]');
  const items=()=>comp?[...comp.querySelectorAll('.ComposerAttaches__item')]:[];
  const context=()=>win.location.href===url&&one(doc,'.ConvoMain')===main&&one(main,'.ConvoHeader .ConvoTitle__author')===head&&head.innerText.trim()===request.conversation&&one(main,'.ConvoMain__composer')===comp&&one(comp,'.ConvoComposer__input[contenteditable="true"]')===editor&&empty()&&inputs().length===1&&inputs()[0].files?.length===0;
  if(!main||!head||!comp||!editor||!modal||!title||title.innerText.trim()!=='Файлы'||!uploader||uploader.innerText.trim()!=='Загрузить файл'||chooser.length!==1||chooser[0].disabled||chooser[0].files?.length!==0||modals().length!==1||!context()||items().length!==0)return fail('initial_context_not_verified');
  const input=chooser[0],started=win.performance.now(),ttl=120000;
  const allowRetry=request.retry_authorized===true;
  const draftId=win.crypto.randomUUID();
  // Bind request/descriptor values at construction rather than to mutable caller objects.
  request=Object.freeze({...request});expected=Object.freeze({...expected});
  let retryCount=0,pending=null,ownClick=null,timer=null;
  let error=null,chosen=false,hashVerified=false,card=null,cardName=null,displaySize=null;
  let observer;
  function stop(reason){
    error=error||reason;
    if(timer!==null)win.clearTimeout(timer);
    doc.removeEventListener('click',onClick,true);
    doc.removeEventListener('change',onChange,true);
    win.removeEventListener('pagehide',onPageHide);
    observer?.disconnect();
  }
  function onPageHide(){stop('page_left');}
  function onClick(ev){
    // Do not allow user activity on the bound draft to be confused with
    // a program-owned retry. Ignore only this exact synchronous click.
    if(ev.target===ownClick&&ownClick!==null)return;
    if(chosen&&(comp.contains(ev.target)||modal.contains(ev.target)))stop('external_interaction');
  }
  // Capture only the one explicitly expected modal input; no network, no
  // persistent content, no interception of other uploads or private messages.
  function onChange(ev){
    if(ev.target?.type!=='file')return;
    if(chosen||ev.target!==input||!ev.isTrusted||!context()||modals().length!==1||modals()[0]!==modal||items().length!==0){stop('unexpected_selection');return;}
    chosen=true;
    const files=input.files;
    if(!files||files.length!==1){stop('wrong_file_count');return;}
    const f=files[0];
    if(f.name!==expected.name||f.size!==expected.size||f.type!==expected.type){stop('metadata_mismatch');return;}
    (async()=>{
      try{
        const bytes=await f.arrayBuffer();
        if(bytes.byteLength!==expected.size){stop('size_mismatch');return;}
        const digest=await win.crypto.subtle.digest('SHA-256',bytes);
        const hash=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
        if(hash!==expected.sha256){stop('hash_mismatch');return;}
        if(!error&&win.performance.now()-started<=ttl)hashVerified=true;
      }catch{stop('hash_not_verified');}
    })();
  }
  observer=new win.MutationObserver(records=>{
    if(error)return;
    // A bound card or conversation node removed even briefly invalidates the
    // session. Replacement with identical name/size is not accepted.
    const watched=[main,head,comp,editor,card,cardName].filter(Boolean);
    for(const r of records)for(const n of r.removedNodes)if(watched.some(e=>n===e||n.contains?.(e))){stop('bound_node_removed');return;}
    if(!context()){stop('context_changed');return;}
    const found=items();
    if(!chosen&&found.length){stop('unexpected_preview');return;}
    if(found.length>1){stop('multiple_previews');return;}
    if(chosen&&found.length===1){
      const item=found[0],name=one(item,'.ComposerAttachCard__main'),size=one(item,'.ComposerAttachCard__secondary');
      if(card&&item!==card){stop('preview_replaced');return;}
      if(!name||!size||name.innerText.trim()!==expected.name||!size.innerText.trim()){stop('preview_not_verified');return;}
      if(card&&(name!==cardName||size.innerText.trim()!==displaySize)){stop('preview_identity_changed');return;}
      card=item;cardName=name;displaySize=size.innerText.trim();
      if(pending&&!item.querySelector('.Loader--retry'))pending.sawTransition=true;
    }
  });
  observer.observe(doc.documentElement,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['class','hidden','aria-hidden','aria-disabled','contenteditable','style']});
  doc.addEventListener('change',onChange,true);
  win.addEventListener('pagehide',onPageHide,{once:true});
  doc.addEventListener('click',onClick,true);
  timer=win.setTimeout(()=>stop('expired'),ttl);
  function read(){
    if(error)return fail(error);
    if(win.performance.now()-started>ttl){stop('expired');return fail(error);}
    if(!context()){stop('context_changed');return fail(error);}
    if(!chosen)return {ok:true,state:'awaiting_selection',send_authorized:false};
    if(!hashVerified)return {ok:true,state:'verifying_selection',send_authorized:false};
    if(!card)return {ok:true,state:'awaiting_preview',send_authorized:false};
    if(items().length!==1||items()[0]!==card||!vis(card)||one(card,'.ComposerAttachCard__main')!==cardName||cardName.innerText.trim()!==expected.name||one(card,'.ComposerAttachCard__secondary')?.innerText.trim()!==displaySize||modals().length!==0){stop('preview_context_changed');return fail(error);}
    const retry=[...card.querySelectorAll('.Loader--retry button.Loader__button[aria-label="Повторить попытку"]')].filter(e=>vis(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true');
    const loading=card.matches('.ComposerAttaches__itemLoading')||!!card.querySelector('.ComposerAttaches__loader,.ComposerAttaches__itemLoading');
    const failed=!!card.querySelector('.Loader--retry,[aria-invalid="true"],[role="alert"]')||card.matches('[aria-invalid="true"]');
    const submits=[...comp.querySelectorAll('button.ConvoComposer__sendButton--submit[aria-label="Отправить сообщение"]')].filter(e=>vis(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true');
    let state=failed?'failed':loading?'loading':submits.length===1?'ui_ready':'unverified';
    if(pending){
      if(state==='ui_ready')pending=null;
      else if(state==='failed'&&retry.length===1&&submits.length===0&&
              (pending.sawTransition||retry[0]!==pending.button))pending=null;
      else if(state==='failed')state='loading'; // unchanged old failure is not a new failure
    }
    return {ok:true,state,draft_id:draftId,retry_count:retryCount,selection_hash_verified:true,preview_continuity_observed:true,retry_control_verified:state==='failed'&&!pending&&retry.length===1&&submits.length===0,send_authorized:false,upload_integrity_verified:false,delivery_confirmed:false};
  }
  function retryOnce(id,count){
    if(!allowRetry||id!==draftId||!Number.isSafeInteger(count)||count!==retryCount||retryCount>=3)return fail('retry_not_authorized');
    const s=read();
    if(!s.ok||s.state!=='failed'||s.retry_control_verified!==true)return fail('retry_not_verified');
    const buttons=[...card.querySelectorAll('.Loader--retry button.Loader__button[aria-label="Повторить попытку"]')].filter(e=>vis(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true');
    if(buttons.length!==1)return fail('retry_not_unique');
    const button=buttons[0];
    retryCount++;pending={button,sawTransition:false};ownClick=button;
    try{button.click();}catch{stop('retry_outcome_uncertain');return fail(error);}finally{ownClick=null;}
    return {ok:true,retry_count:retryCount,send_authorized:false};
  }
  function selectionNode(){
    if(error||chosen||win.performance.now()-started>ttl||!context()||items().length!==0||modals().length!==1||modals()[0]!==modal||one(modal,'.FilePicker__uploaderText')!==uploader||modal.querySelectorAll('input[type=file]').length!==1||modal.querySelector('input[type=file]')!==input||!input.isConnected||input.disabled||input.files?.length!==0)return null;
    return input;
  }
  return Object.freeze({ok:true,read,retryOnce,selectionNode,cancel:()=>{stop('cancelled');return fail(error);}});
}
function trackLiveDocumentSelection(request,expected){return documentSelectionTracker('live',request,expected);}
function trackFixtureDocumentSelection(request,expected){return documentSelectionTracker('fixture',request,expected);}
