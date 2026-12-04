'use strict';
// Read-only live VK attachment preview. Never select, remove, upload or send.
// "ui_ready" is a UI observation only, not proof of file identity or upload.
function classifyAttachmentPreview(s,expectedName){
  if(!s||typeof expectedName!=='string'||!expectedName||expectedName.length>255||
     !Array.isArray(s.items)||s.items.length>20||typeof s.editorEmpty!=='boolean'||
     !Number.isSafeInteger(s.submitCount)||s.submitCount<0||
     !Number.isSafeInteger(s.modalCount)||s.modalCount<0)return 'unverified';
  if(s.modalCount!==0||!s.editorEmpty)return 'unverified';
  if(!s.items.length)return 'absent';
  if(s.items.length!==1)return 'unverified';
  const x=s.items[0];
  if(!x||x.name!==expectedName||typeof x.loading!=='boolean'||typeof x.error!=='boolean')return 'unverified';
  if(x.error)return 'failed';
  if(x.loading)return 'loading';
  return s.submitCount===1?'ui_ready':'unverified';
}
function readAttachmentPreview(expected,expectedURL,expectedName,doc=document,win=window){
  const reject=error=>({ok:false,error,send_authorized:false});
  let u;try{u=new URL(expectedURL);}catch{return reject('invalid_route');}
  if(!['https://vk.ru','https://vk.com'].includes(u.origin)||!/^\/im\/convo\/[0-9]{1,20}$/.test(u.pathname)||u.hash||u.username||u.password||win.location.href!==expectedURL)return reject('invalid_route');
  if(typeof expected!=='string'||!expected.trim()||expected.length>200||typeof expectedName!=='string'||!expectedName||expectedName.length>255)return reject('invalid_request');
  const vis=e=>{
    if(!e?.isConnected||!e.getClientRects().length)return false;
    let r=e.getBoundingClientRect(),l=Math.max(0,r.left),t=Math.max(0,r.top),right=Math.min(win.innerWidth,r.right),bottom=Math.min(win.innerHeight,r.bottom);
    for(let a=e;a;a=a.parentElement){
      const s=win.getComputedStyle(a),b=a.getBoundingClientRect();
      if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;
      if(a!==e&&['auto','scroll','clip','hidden'].includes(s.overflowX)){l=Math.max(l,b.left+a.clientLeft);right=Math.min(right,b.left+a.clientLeft+a.clientWidth);}
      if(a!==e&&['auto','scroll','clip','hidden'].includes(s.overflowY)){t=Math.max(t,b.top+a.clientTop);bottom=Math.min(bottom,b.top+a.clientTop+a.clientHeight);}
    }return right>l&&bottom>t;
  };
  const one=(root,selector)=>{const a=[...root.querySelectorAll(selector)].filter(vis);return a.length===1?a[0]:null;};
  const main=one(doc,'.ConvoMain'),head=main&&one(main,'.ConvoHeader .ConvoTitle__author'),comp=main&&one(main,'.ConvoMain__composer');
  if(!head||head.innerText.trim()!==expected||!comp)return reject('context_not_verified');
  const editor=one(comp,'.ConvoComposer__input[contenteditable="true"]');
  if(!editor||!editor.isContentEditable)return reject('editor_not_verified');
  const raw=[...comp.querySelectorAll('.ComposerAttaches__item')];
  // Hidden or duplicate preview rows are not silently omitted.
  if(raw.length>20||raw.some(e=>!vis(e)||e.parentElement.closest('.ComposerAttaches__item')))return reject('preview_not_verified');
  const items=raw.map(e=>{
    const name=one(e,'.ComposerAttachCard__main'),secondary=one(e,'.ComposerAttachCard__secondary');
    return {name:name?.innerText.trim()??null,loading:e.matches('.ComposerAttaches__itemLoading')||!!e.querySelector('.ComposerAttaches__itemLoading,.ComposerAttaches__loader'),error:e.matches('[aria-invalid="true"]')||!!e.querySelector('[aria-invalid="true"],[role="alert"],.Loader--retry,button.Loader__button[aria-label="Повторить попытку"]'),display_size:secondary?.innerText.trim().slice(0,80)??null};
  });
  const inputs=[...comp.querySelectorAll('input[type=file]')];
  if(inputs.length!==1||!inputs[0].files||inputs[0].files.length!==0)return reject('file_input_not_verified');
  const buttons=[...comp.querySelectorAll('button.ConvoComposer__sendButton--submit[aria-label="Отправить сообщение"]')].filter(e=>vis(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true');
  const modals=[...doc.querySelectorAll('[role="dialog"],[aria-modal="true"]')].filter(vis);
  const s={items,editorEmpty:!editor.innerText.trim()&&!editor.textContent.trim()&&!editor.querySelector('img,[contenteditable="false"]'),submitCount:buttons.length,modalCount:modals.length};
  if(win.location.href!==expectedURL||!main.isConnected||!head.isConnected||head.innerText.trim()!==expected||!editor.isConnected)return reject('context_changed');
  return {ok:true,scope:'live_attachment_preview_only',state:classifyAttachmentPreview(s,expectedName),preview_count:items.length,exact_name_count:items.filter(x=>x.name===expectedName).length,loading_count:items.filter(x=>x.loading).length,display_size:items.length===1&&items[0].name===expectedName?items[0].display_size:null,editor_empty:s.editorEmpty,submit_count:s.submitCount,modal_count:s.modalCount,upload_integrity_verified:false,send_authorized:false,delivery_confirmed:false};
}
if(typeof module!=='undefined'&&module.exports)module.exports={classifyAttachmentPreview,readAttachmentPreview};
