'use strict';
// Browser lab: structured visible history, no navigation, sending or download.
const clean=s=>typeof s==='string'?s.trim():'';

// Reconstruct recognized inline content; arbitrary image descriptions are not text.
const emojiPattern=/^(?:\p{Extended_Pictographic}[\uFE0E\uFE0F]?\p{Emoji_Modifier}?|[0-9#*]\uFE0F?\u20E3|\p{Regional_Indicator}{2})(?:\u200D(?:\p{Extended_Pictographic}[\uFE0E\uFE0F]?\p{Emoji_Modifier}?|[0-9#*]\uFE0F?\u20E3|\p{Regional_Indicator}{2}))*$/u;
function reconstructMessageText(root,visible=()=>true){
  if(!root||typeof visible!=='function')return {ok:false,error:'message_text_not_verified'};
  const inline=new Set(['SPAN','A','B','STRONG','I','EM','U','S','DEL','CODE','MARK','SMALL','SUB','SUP','BDI','BDO']);
  let text='',visited=0;
  const walk=(node,depth)=>{
    if(++visited>2000||depth>32)throw Error('message_text_limit');
    if(node.nodeType===3){text+=node.nodeValue||'';}
    else if(node.nodeType===1){
      if(node!==root&&!visible(node))return;
      if(node.tagName==='IMG'){
        const alt=node.getAttribute('alt');
        if(typeof alt!=='string'||alt.length>64||!emojiPattern.test(alt))throw Error('unsupported_inline_image');
        text+=alt;
      }else if(node.tagName==='BR')text+='\n';
      else{
        if(node!==root&&!inline.has(node.tagName))throw Error('unsupported_message_markup');
        for(const child of node.childNodes)walk(child,depth+1);
      }
    }else if(node.nodeType!==8)throw Error('unsupported_message_node');
    if(text.length>4000)throw Error('message_text_limit');
  };
  try{walk(root,0);return {ok:true,text:text.replace(/\r\n?/g,'\n').replace(/\u00a0/g,' ').trim()};}
  catch(e){return {ok:false,error:e.message};}
}

function validateHistory(rows,limit=50){
  if(!Number.isInteger(limit)||limit<1||limit>50||!Array.isArray(rows)||rows.length>250)return {ok:false,error:'invalid_history_rows'};
  const seen=new Set(),messages=[];let chars=0;
  for(const row of rows){
    if(!row||typeof row.dom_id!=='string'||!/^[-_a-zA-Z0-9:]{1,128}$/.test(row.dom_id)||seen.has(row.dom_id)||!['text','sticker','media','unknown','mixed'].includes(row.kind)||typeof row.text!=='string'||row.text.length>4000||(row.author!==null&&(typeof row.author!=='string'||row.author.length>200))||(row.display_time!==null&&(typeof row.display_time!=='string'||row.display_time.length>100))||typeof row.status_icon_present!=='boolean')return {ok:false,error:'history_row_not_verified'};
    if(row.kind==='text'&&!row.text.trim())return {ok:false,error:'history_row_not_verified'};
    if(['sticker','media','unknown'].includes(row.kind)&&row.text!=='')return {ok:false,error:'history_row_not_verified'};
    seen.add(row.dom_id);
    if(messages.length<limit&&chars+row.text.length<=12000){messages.push({...row});chars+=row.text.length;}
    else break;
  }
  return {ok:true,scope:'structured_visible_history_only',messages,complete:false,delivery_confirmed:false};
}
function readStructuredHistory(expected,expectedURL,doc=document,win=window){
  const fail=error=>({ok:false,error});
  if(typeof expected!=='string'||!expected.trim()||expected.length>200||typeof expectedURL!=='string'||expectedURL!==win.location.href)return fail('dialog_identity_not_verified');
  let url;try{url=new URL(expectedURL);}catch{return fail('dialog_identity_not_verified');}
  if(!['https://vk.ru','https://vk.com'].includes(url.origin)||!/^\/im\/convo\/\d+$/.test(url.pathname)||url.hash||url.username||url.password||!['','?entrypoint=list_all'].includes(url.search))return fail('dialog_identity_not_verified');
  const visible=e=>{
    if(!e?.isConnected||!e.getClientRects().length)return false;
    let r=e.getBoundingClientRect(),left=Math.max(0,r.left),right=Math.min(win.innerWidth,r.right),top=Math.max(0,r.top),bottom=Math.min(win.innerHeight,r.bottom);
    for(let p=e;p;p=p.parentElement){const s=win.getComputedStyle(p),b=p.getBoundingClientRect();
      if(p.hidden||p.inert||p.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0)return false;
      if(p!==e&&['auto','scroll','hidden','clip'].includes(s.overflowX)){left=Math.max(left,b.left+p.clientLeft);right=Math.min(right,b.left+p.clientLeft+p.clientWidth);}
      if(p!==e&&['auto','scroll','hidden','clip'].includes(s.overflowY)){top=Math.max(top,b.top+p.clientTop);bottom=Math.min(bottom,b.top+p.clientTop+p.clientHeight);}
    }
    return right>left&&bottom>top;
  };
  const mains=[...doc.querySelectorAll('.ConvoMain')].filter(visible);
  if(mains.length!==1)return fail('dialog_identity_not_verified');
  const main=mains[0],head=[...main.querySelectorAll('.ConvoHeader .ConvoHeader__title .ConvoTitle__author')].filter(visible);
  const logs=[...main.querySelectorAll('.ConvoHistory__content')].filter(visible);
  if(head.length!==1||clean(head[0].innerText)!==expected||logs.length!==1)return fail('dialog_identity_not_verified');
  const log=logs[0],raw=[...log.querySelectorAll('.ConvoHistory__flow .ConvoHistory__messageBlock .ConvoHistory__messageWrapper .ConvoMessageWithoutBubble')].filter(visible);
  const ids=new Map();for(const e of doc.querySelectorAll('[id]'))ids.set(e.id,(ids.get(e.id)||0)+1);
  if(raw.length>250)return fail('history_scan_limit');
  const rows=[];
  for(const row of raw){
    if(ids.get(row.id)!==1||row.closest('.ConvoMain')!==main||row.parentElement.closest('.ConvoMessageWithoutBubble'))return fail('history_row_not_verified');
    const parts=sel=>[...row.querySelectorAll(sel)].filter(e=>visible(e)&&e.closest('.ConvoMessageWithoutBubble')===row);
    const body=parts('.ConvoMessageWithoutBubble__text'),sticker=parts('.ConvoMessageWithoutBubble__sticker'),media=parts('.ConvoMessageWithoutBubble__mediaAttachments');
    if(body.length>1||sticker.length>1)return fail('history_row_not_verified');
    // Avoid returning a clipped body as a complete message.
    if(body.length===1){const r=body[0].getBoundingClientRect(),b=log.getBoundingClientRect();if(r.top<Math.max(0,b.top)||r.bottom>Math.min(win.innerHeight,b.bottom)||r.left<Math.max(0,b.left)||r.right>Math.min(win.innerWidth,b.right))continue;}
    const reconstructed=body.length?reconstructMessageText(body[0],visible):{ok:true,text:''};
    if(!reconstructed.ok)return fail(reconstructed.error);
    const text=reconstructed.text;
    const kind=text&&(sticker.length||media.length)?'mixed':text?'text':sticker.length?'sticker':media.length?'media':'unknown';
    const authors=parts('.ConvoMessageHeader__authorLink'),dates=parts('.ConvoMessageInfoWithoutBubbles__date'),status=parts('.ConvoMessageInfoWithoutBubbles__statusIcon');
    rows.push({dom_id:row.id,kind,text,author:authors.length===1?clean(authors[0].innerText):null,display_time:dates.length===1?clean(dates[0].innerText):null,status_icon_present:status.length===1});
  }
  if(win.location.href!==expectedURL||!log.isConnected||clean(head[0].innerText)!==expected)return fail('dialog_identity_changed');
  const result=validateHistory(rows);
  return result.ok?{...result,conversation:expected}:result;
}
if(typeof module!=='undefined'&&module.exports)module.exports={validateHistory,readStructuredHistory,reconstructMessageText};
