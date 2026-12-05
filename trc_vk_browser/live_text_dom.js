'use strict';
// Strict live owner-bound text adapter. Unknown account/navigation layout fails closed.
function liveTextCommand(action,r,profiles,doc=document,win=window,observedURL=r?.target){
  const reject=error=>({ok:false,error});
  if(!r||!['https://vk.ru','https://vk.com'].includes(win.location.origin)||
    observedURL!==win.location.href||r.target!=='https://vk.ru'+win.location.pathname||!/^\/im\/convo\/[0-9]{1,20}$/.test(win.location.pathname)||!['','?entrypoint=list_all'].includes(win.location.search)||win.location.hash||win.location.username||win.location.password||
    typeof r.conversation!=='string'||!r.conversation||typeof r.message!=='string'||!r.message||r.message.length>1000)
    return reject('request_not_verified');
  const owner=profilePath(profiles?.owner,win.location.origin),recipient=profilePath(profiles?.recipient,win.location.origin);
  if(!owner||!recipient||owner===recipient)return reject('profile_binding_required');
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
  // Independently inspect a visible self-profile navigation control. A matching
  // historical outgoing author or a caller-supplied profile alone is not enough.
  // The exact live navigation layout is not yet verified; fail closed if absent.
  const ownProfile=()=>{
    const links=[...doc.querySelectorAll('nav a[href],[role="navigation"] a[href]')].filter(e=>visible(e)&&!e.closest('.ConvoMain,.ConvoList,[role="dialog"],[role="menu"]')&&['Моя страница','My profile','Мой профиль'].includes((e.getAttribute('aria-label')||e.innerText).trim()));
    return links.length===1&&profilePath(links[0].getAttribute('href'),win.location.origin)===owner;
  };
  if(!ownProfile())return reject('account_profile_not_verified');
  if([...doc.querySelectorAll('input[type=password],input[autocomplete="one-time-code"],[role="dialog"],[aria-modal="true"],.Clip__ActionsMenu')].some(visible))return reject('modal_or_auth_active');
  const main=one(doc,'.ConvoMain');
  const heading=main&&one(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
  const log=main&&one(main,'.ConvoHistory__content');
  const comp=main&&one(main,'.ConvoMain__composer');
  const editor=comp&&one(comp,'[contenteditable="true"].ConvoComposer__input');
  if(!main||!heading||heading.innerText.trim()!==r.conversation||!log||!comp||!editor||
     !editor.isContentEditable||editor.matches('[aria-disabled=true]'))return reject('context_not_verified');
  const current=()=>win.location.href===original&&main.isConnected&&heading.isConnected&&heading.innerText.trim()===r.conversation&&editor.isConnected&&ownProfile();
  // Require an exact profile link in the conversation header as well as
  // a matching visible author. Do not infer recipient identity from a name
  // or from numeric route conventions (which can include group conversations).
  const recipientEvidence=()=>{
    const link=heading.closest('a[href]');
    return !!link&&visible(link)&&profilePath(link.getAttribute('href'),win.location.origin)===recipient&&
      [...log.querySelectorAll('a.ConvoMessageHeader__authorLink[href]')].some(e=>visible(e)&&profilePath(e.getAttribute('href'),win.location.origin)===recipient);
  };
  if(!recipientEvidence())return reject('recipient_profile_not_verified');
  function inspect(){
    if(!current()||!recipientEvidence())return reject('context_changed');
    const inputs=[...comp.querySelectorAll('input[type=file]')];
    const attachment=!!comp.querySelector('.ComposerAttaches__item,.ConvoMessageWithoutBubble__mediaAttachments,.ConvoComposer__attachment,.ComposerSelecting,[class*="Composer"][class*="Reply"],[class*="Composer"][class*="Forward"],[class*="Composer"][class*="EditMessage"]')||
        inputs.length!==1||inputs[0].files?.length!==0;
    const draft=reconstructMessageText(editor,visible);
    if(!draft.ok||editor.querySelector('[contenteditable="false"],img,textarea,input')||(editor.innerText!==draft.text&&!(draft.text===''&&editor.innerText==='\n'&&editor.textContent==='')))return reject('editor_text_not_verified');
    const rows=[...log.querySelectorAll('.ConvoHistory__flow .ConvoHistory__messageBlock .ConvoHistory__messageWrapper .ConvoMessageWithoutBubble')].filter(visible);
    if(!rows.length||rows.length>250)return reject('history_limit');
    let matches=0,outgoing=0;const ids=new Set();
    for(const row of rows){
      if(!row.id||ids.has(row.id)||row.closest('.ConvoMain')!==main||row.parentElement.closest('.ConvoMessageWithoutBubble'))return reject('history_identity_not_verified');
      ids.add(row.id);
      const parts=[...row.querySelectorAll('.ConvoMessageWithoutBubble__text')].filter(e=>visible(e)&&e.closest('.ConvoMessageWithoutBubble')===row);
      if(parts.length>1)return reject('history_text_not_verified');
      if(!parts.length)continue;
      const text=reconstructMessageText(parts[0],visible);
      if(!text.ok)return reject('history_text_not_verified');
      if(text.text!==r.message)continue;
      matches++;
      const author=one(row,'a.ConvoMessageHeader__authorLink[href]');
      const status=one(row,'.ConvoMessageInfoWithoutBubbles__statusIcon');
      const icons=status?[...status.querySelectorAll('[class]')].filter(visible).flatMap(e=>[...e.classList].filter(c=>/^vkuiIcon--(?:check|clock|error)/.test(c))):[];
      if(author&&classifyDirection(profilePath(author.getAttribute('href'),win.location.origin),icons,owner,recipient)==='outgoing_evidence')outgoing++;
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
    if(!current()||!recipientEvidence()||doc.activeElement!==editor)return reject('focus_not_verified');
    const fresh=inspect();if(!fresh.ok||fresh.snapshot.draft!==''||fresh.snapshot.attachment_present||fresh.snapshot.matching_messages!==0)return reject('draft_context_changed');
    const range=doc.createRange();range.selectNodeContents(editor);
    const selection=win.getSelection();selection.removeAllRanges();selection.addRange(range);
    if(!doc.execCommand('insertText',false,r.message))return reject('draft_insert_failed');
    s=inspect();if(!s.ok||s.snapshot.draft!==r.message)return reject('draft_not_verified');
    return {ok:true};
  }
  if(s.snapshot.draft!==r.message||!s.button||!current()||!recipientEvidence())return reject('final_preflight_failed');
  s.button.click(); // single invocation, no automatic retry
  return {ok:true};
}
