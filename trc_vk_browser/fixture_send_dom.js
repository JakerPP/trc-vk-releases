'use strict';
// Concrete DOM adapter for the local browser laboratory only.
// Real VK writes are deliberately unavailable in this module.
function fixtureSendCommand(action,r,owner,doc=document,win=window){
  const reject=error=>({ok:false,error});
  if(win.location.protocol!=='http:'||win.location.hostname!=='127.0.0.1'||
     !/^\/im\/convo\/[0-9]{1,20}$/.test(win.location.pathname)||
     win.location.search||win.location.hash)return reject('fixture_origin_required');
  if(!r||r.target!=='https://vk.ru'+win.location.pathname||typeof r.conversation!=='string'||!r.conversation||
     typeof r.message!=='string'||!r.message||r.message.length>4000||typeof owner!=='string'||!owner)
    return reject('request_not_verified');
  if(!['snapshot','draft','click'].includes(action))return reject('unsupported_action');
  const original=win.location.href;
  const visible=e=>{
    if(!e?.isConnected||!e.getClientRects().length)return false;
    let q=e.getBoundingClientRect(),l=Math.max(q.left,0),t=Math.max(q.top,0),right=Math.min(q.right,win.innerWidth),bottom=Math.min(q.bottom,win.innerHeight);
    for(let a=e;a;a=a.parentElement){
      const s=win.getComputedStyle(a),b=a.getBoundingClientRect();
      if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;
      if(a!==e&&['auto','scroll','clip','hidden'].includes(s.overflowX)){l=Math.max(l,b.left+a.clientLeft);right=Math.min(right,b.left+a.clientLeft+a.clientWidth);}
      if(a!==e&&['auto','scroll','clip','hidden'].includes(s.overflowY)){t=Math.max(t,b.top+a.clientTop);bottom=Math.min(bottom,b.top+a.clientTop+a.clientHeight);}
    }
    return right>l&&bottom>t;
  };
  const one=(root,selector)=>{const a=[...root.querySelectorAll(selector)].filter(visible);return a.length===1?a[0]:null;};
  const main=one(doc,'.ConvoMain');
  const heading=main&&one(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
  const log=main&&one(main,'.ConvoHistory__content');
  const comp=main&&one(main,'.ConvoMain__composer');
  const editor=comp&&one(comp,'[contenteditable="true"].ConvoComposer__input');
  if(!main||!heading||heading.innerText.trim()!==r.conversation||!log||!comp||!editor||
     !editor.isContentEditable||editor.matches('[aria-disabled=true]'))return reject('context_not_verified');
  const current=()=>win.location.href===original&&main.isConnected&&heading.isConnected&&heading.innerText.trim()===r.conversation&&editor.isConnected;
  function inspect(){
    if(!current())return reject('context_changed');
    const attachment=!!comp.querySelector('.ConvoMessageWithoutBubble__mediaAttachments,.ConvoComposer__attachment,[data-fixture-attachment]')||
        [...comp.querySelectorAll('input[type=file]')].some(e=>e.files?.length);
    const draft=reconstructMessageText(editor,visible);
    if(!draft.ok)return reject('editor_text_not_verified');
    const rows=[...log.querySelectorAll('.ConvoHistory__flow .ConvoHistory__messageBlock .ConvoHistory__messageWrapper .ConvoMessageWithoutBubble')].filter(visible);
    if(rows.length>250)return reject('history_limit');
    let matches=0,outgoing=0;const ids=new Set();
    for(const row of rows){
      if(!row.id||ids.has(row.id)||row.closest('.ConvoMain')!==main)return reject('history_identity_not_verified');
      ids.add(row.id);
      const parts=[...row.querySelectorAll('.ConvoMessageWithoutBubble__text')].filter(visible);
      if(parts.length>1)return reject('history_text_not_verified');
      if(!parts.length)continue;
      const text=reconstructMessageText(parts[0],visible);
      if(!text.ok)return reject('history_text_not_verified');
      if(text.text!==r.message)continue;
      matches++;
      const author=one(row,'.ConvoMessageHeader__authorLink');
      // In this fixture an explicit outgoing attribute is ground truth.
      // Do NOT infer live VK outgoing identity from the author's name alone.
      if(author&&author.innerText.trim()===owner&&row.getAttribute('data-fixture-direction')==='outgoing')outgoing++;
    }
    const buttons=[...comp.querySelectorAll('button.ConvoComposer__sendButton--submit[aria-label="Отправить сообщение"]')].filter(visible);
    const button=buttons.length===1&&!buttons[0].disabled&&buttons[0].getAttribute('aria-disabled')!=='true'?buttons[0]:null;
    return {ok:true,snapshot:{target:r.target,conversation:r.conversation,identity_verified:true,history_verified:true,editor_verified:true,draft:draft.text,attachment_present:attachment,submit_ready:!!button,matching_messages:matches,matching_outgoing:outgoing},button};
  }
  let s=inspect();if(!s.ok)return s;
  if(action==='snapshot')return {ok:true,snapshot:s.snapshot};
  if(s.snapshot.attachment_present||s.snapshot.matching_messages!==0)return reject('attachment_or_duplicate');
  if(action==='draft'){
    if(s.snapshot.draft!=='')return reject('existing_draft');
    editor.focus({preventScroll:true});
    if(!current()||doc.activeElement!==editor)return reject('focus_not_verified');
    const range=doc.createRange();range.selectNodeContents(editor);
    const selection=win.getSelection();selection.removeAllRanges();selection.addRange(range);
    if(!doc.execCommand('insertText',false,r.message))return reject('draft_insert_failed');
    s=inspect();if(!s.ok||s.snapshot.draft!==r.message)return reject('draft_not_verified');
    return {ok:true};
  }
  if(s.snapshot.draft!==r.message||!s.button||!current())return reject('final_preflight_failed');
  s.button.click(); // single invocation, no automatic retry
  return {ok:true};
}
