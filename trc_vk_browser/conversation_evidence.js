'use strict';
// Read-only live UI evidence. Profile paths must be independently configured;
// this module never authenticates a user or proves delivery.
function profilePath(href,origin){
  if(typeof href!=='string'||!href.trim()||!['https://vk.ru','https://vk.com'].includes(origin))return null;
  try{
    const u=new URL(href,origin);
    if(u.origin!==origin||u.username||u.password||u.search||u.hash||!/^\/[A-Za-z0-9_.]{1,100}$/.test(u.pathname)||['/.','/..'].includes(u.pathname))return null;
    if(['/im','/feed','/settings','/login','/join','/friends','/photo','/video','/docs','/groups'].includes(u.pathname.toLowerCase()))return null;
    return u.pathname;
  }catch{return null;}
}
function classifyDirection(author,icons,owner,recipient){
  if(!Array.isArray(icons)||icons.some(x=>typeof x!=='string'))return 'unknown';
  if(typeof owner!=='string'||typeof recipient!=='string'||!owner||!recipient||owner===recipient||!author)return 'unknown';
  const check=icons.length===1&&['vkuiIcon--check_outline_16','vkuiIcon--check_double_outline_16'].includes(icons[0]);
  if(author===owner&&check)return 'outgoing_evidence';
  if(author===recipient&&icons.length===0)return 'incoming_evidence';
  return 'unknown';
}
function scanConversationEvidence(expected,expectedURL,profiles={},doc=document,win=window){
  const fail=error=>({ok:false,error});
  if(typeof expected!=='string'||!expected.trim()||typeof expectedURL!=='string'||win.location.href!==expectedURL)return fail('context_not_verified');
  let u;try{u=new URL(expectedURL);}catch{return fail('context_not_verified');}
  if(!['https://vk.ru','https://vk.com'].includes(u.origin)||!/^\/im\/convo\/\d+$/.test(u.pathname)||u.hash||u.username||u.password)return fail('context_not_verified');
  const owner=profilePath(profiles.owner,u.origin),recipient=profilePath(profiles.recipient,u.origin);
  const visible=e=>{
    if(!e?.isConnected||!e.getClientRects().length)return false;
    let r=e.getBoundingClientRect(),l=Math.max(0,r.left),t=Math.max(0,r.top),right=Math.min(win.innerWidth,r.right),bottom=Math.min(win.innerHeight,r.bottom);
    for(let a=e;a;a=a.parentElement){
      const s=win.getComputedStyle(a),b=a.getBoundingClientRect();
      if(a.hidden||a.inert||a.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;
      if(a!==e&&['auto','scroll','clip','hidden'].includes(s.overflowX)){l=Math.max(l,b.left+a.clientLeft);right=Math.min(right,b.left+a.clientLeft+a.clientWidth);}
      if(a!==e&&['auto','scroll','clip','hidden'].includes(s.overflowY)){t=Math.max(t,b.top+a.clientTop);bottom=Math.min(bottom,b.top+a.clientTop+a.clientHeight);}
    }return right>l&&bottom>t;
  };
  const one=(root,selector)=>{const a=[...root.querySelectorAll(selector)].filter(visible);return a.length===1?a[0]:null;};
  const main=one(doc,'.ConvoMain');
  const head=main&&one(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
  const log=main&&one(main,'.ConvoHistory__content');
  const comp=main&&one(main,'.ConvoMain__composer');
  if(!main||!head||head.innerText.trim()!==expected||!log||!comp)return fail('context_not_verified');
  const rows=[...log.querySelectorAll('.ConvoHistory__flow .ConvoHistory__messageBlock .ConvoHistory__messageWrapper .ConvoMessageWithoutBubble')].filter(visible);
  if(rows.length>250)return fail('scan_limit');
  const result=[],ids=new Set();
  for(const row of rows){
    if(!row.id||ids.has(row.id)||row.closest('.ConvoMain')!==main||row.parentElement.closest('.ConvoMessageWithoutBubble'))return fail('row_not_verified');
    ids.add(row.id);
    const own=sel=>[...row.querySelectorAll(sel)].filter(e=>e.closest('.ConvoMessageWithoutBubble')===row&&visible(e));
    const authors=own('a.ConvoMessageHeader__authorLink[href]'),status=own('.ConvoMessageInfoWithoutBubbles__statusIcon');
    const author=authors.length===1?profilePath(authors[0].getAttribute('href'),u.origin):null;
    const icons=status.length===1?[...status[0].querySelectorAll('[class]')].filter(visible).flatMap(e=>[...e.classList].filter(c=>/^vkuiIcon--(?:check|clock|error)/.test(c))):status.length>1?['ambiguous']: [];
    // Missing visible icon inside a status container is not incoming evidence.
    if(status.length&&icons.length===0)icons.push('unrecognized');
    const groups=own('.ConvoMessageWithoutBubble__mediaAttachments');
    const media=groups.map(g=>{
      const photos=[...g.querySelectorAll('a.AttachPhotos__link')].filter(e=>visible(e)&&e.closest('.ConvoMessageWithoutBubble__mediaAttachments')===g&&e.closest('.ConvoMessageWithoutBubble')===row);
      const verified=photos.filter(a=>a.querySelectorAll('.PhotoItem img.PhotoItem__img').length===1);
      return {kind:photos.length&&verified.length===photos.length?'photo_candidates':'unknown',photo_count:verified.length,complete:false};
    });
    result.push({dom_id:row.id,author_link_present:author!==null,status_icon_observed:status.length>0,direction:classifyDirection(author,icons,owner,recipient),media});
  }
  const inputs=[...comp.querySelectorAll('input[type=file]')];
  const chooser=inputs.length===1&&!inputs[0].disabled?{observed:true,multiple:inputs[0].multiple,accept:inputs[0].accept.slice(0,200),selected_count:inputs[0].files?.length??null}:{observed:false};
  if(win.location.href!==expectedURL||!main.isConnected||head.innerText.trim()!==expected)return fail('context_changed');
  return {ok:true,scope:'visible_conversation_evidence_only',rows:result,chooser,profile_bindings_supplied:!!owner&&!!recipient&&owner!==recipient,account_identity_verified:false,delivery_confirmed:false,complete:false};
}
if(typeof module!=='undefined'&&module.exports)module.exports={profilePath,classifyDirection,scanConversationEvidence};
