'use strict';
// Read-only live entry evidence; mutation is exclusively a loopback fixture.
// Neither a matching title nor a logged-in-looking UI proves account identity.
function documentEntry(scope, request, action='inspect', doc=document, win=window) {
  const fail=error=>({ok:false,error,send_authorized:false,account_identity_verified:false});
  const loc=win.location;
  if(!request||typeof request.conversation!=='string'||!request.conversation.trim()||
     !/^\/im\/convo\/[0-9]{1,20}$/.test(loc.pathname)||loc.search||loc.hash)return fail('invalid_route');
  const fixture=scope==='fixture'&&loc.protocol==='http:'&&loc.hostname==='127.0.0.1'&&request.target==='https://vk.ru'+loc.pathname&&request.conversation==='Synthetic recipient';
  const live=scope==='live'&&['https://vk.ru','https://vk.com'].includes(loc.origin)&&loc.href===request.target;
  if(!fixture&&!live)return fail('wrong_origin');
  if(action!=='inspect'&&(!fixture||request.authorized!==true))return fail('entry_action_not_authorized');
  const vis=e=>{
    if(!e?.isConnected||!e.getClientRects().length)return false;
    for(let a=e;a;a=a.parentElement){const s=win.getComputedStyle(a);if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;}
    const r=e.getBoundingClientRect();return r.right>0&&r.bottom>0&&r.left<win.innerWidth&&r.top<win.innerHeight;
  };
  const all=(r,s)=>[...r.querySelectorAll(s)].filter(vis);
  const one=(r,s)=>{const a=all(r,s);return a.length===1?a[0]:null;};
  const enabled=e=>!!e&&!e.disabled&&e.getAttribute('aria-disabled')!=='true';
  const main=one(doc,'.ConvoMain'),head=main&&one(main,'.ConvoHeader .ConvoTitle__author'),comp=main&&one(main,'.ConvoMain__composer');
  const editor=comp&&one(comp,'.ConvoComposer__input[contenteditable="true"]');
  const inputs=comp?[...comp.querySelectorAll('input[type=file]')]:[];
  if(!main||!head||!comp||!editor||head.innerText.trim()!==request.conversation||!editor.isContentEditable||
    editor.innerText.trim()||editor.textContent.trim()||editor.querySelector('img,[contenteditable="false"]')||
    inputs.length!==1||inputs[0].files?.length!==0||comp.querySelector('.ComposerAttaches__item'))return fail('composer_not_verified');
  // The fixture models the observed classes, not a verified live click selector.
  const clip=one(comp,'.ConvoComposer__clip button,button.ConvoComposer__clip');
  const menus=all(doc,'.Clip__ActionsMenu'),modals=all(doc,'[role="dialog"],[aria-modal="true"]');
  const modal=modals.length===1&&modals[0].matches('.FilePicker__panel')?modals[0]:null;
  const title=modal&&one(modal,'h2,[role="heading"]'),uploader=modal&&one(modal,'.FilePicker__uploaderText');
  const chooser=modal?[...modal.querySelectorAll('input[type=file]')]:[];
  const picker=modal&&title?.innerText.trim()==='Файлы'&&uploader?.innerText.trim()==='Загрузить файл'&&chooser.length===1&&enabled(chooser[0])&&chooser[0].files?.length===0;
  const fileItems=menus.length===1?all(menus[0],'button,[role="menuitem"]').filter(e=>e.innerText.trim()==='Файл'):[];
  const state=menus.length===0&&modals.length===0&&enabled(clip)?'closed':
    menus.length===1&&modals.length===0&&fileItems.length===1&&enabled(fileItems[0])?'menu':
    menus.length===0&&picker?'picker':'unverified';
  if(state==='unverified')return fail('entry_state_not_verified');
  if(action==='inspect')return {ok:true,state,dialog_verified:true,account_identity_verified:false,send_authorized:false};
  if(action==='open_menu'&&state==='closed'){clip.click();return {ok:true,state:'menu_click_invoked',account_identity_verified:false,send_authorized:false};}
  if(action==='open_picker'&&state==='menu'){fileItems[0].click();return {ok:true,state:'picker_click_invoked',account_identity_verified:false,send_authorized:false};}
  return fail('entry_transition_not_verified');
}
