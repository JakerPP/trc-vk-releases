'use strict';
// Only dialog navigation: never edit composer, upload or submit messages.
function recipientSearch(action,request,doc=document,win=window){
  const fail=error=>({ok:false,error});
  if(!['inspect','open_search','set_query','candidates','open_match'].includes(action)||
    typeof request?.query!=='string'||!request.query.trim()||request.query.length>200||
    typeof request?.conversation!=='string'||!request.conversation.trim()||request.conversation.length>200||
    request.url!==win.location.href)return fail('search_context_not_verified');
  let u;try{u=new URL(request.url);}catch{return fail('search_context_not_verified');}
  if(!['https://vk.ru','https://vk.com'].includes(u.origin)||u.username||u.password||u.hash||
     !/^\/im(?:\/convo\/[0-9]{1,20})?\/?$/.test(u.pathname)||!['','?entrypoint=list_all'].includes(u.search))return fail('search_context_not_verified');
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
  const norm=s=>typeof s==='string'?s.trim().replace(/\s+/g,' '):'';
  const all=(root,sel)=>[...root.querySelectorAll(sel)].filter(vis);
  const safe=e=>e&&!e.closest('.ConvoMain,.ConvoMain__composer,.ConvoHistory__content,[role="dialog"],[role="menu"]')&&!e.matches(':disabled,[aria-disabled="true"]');
  if(all(doc,'input[type=password],input[autocomplete="one-time-code"],[aria-modal="true"],[role="dialog"],.Clip__ActionsMenu').length)return fail('modal_or_auth_active');
  const panes=all(doc,'.ConvoList');
  if(panes.length!==1)return fail('search_list_not_verified');
  const pane=panes[0], inPane=e=>safe(e)&&e.closest('.ConvoList')===pane;
  const fields=all(pane,'.vkuiSearch__host input.vkuiSearch__nativeInput').filter(e=>inPane(e)&&['text','search'].includes(e.type)&&!e.readOnly);
  const searchButton=e=>{
    const label=norm(e.getAttribute('aria-label')||e.getAttribute('title')||e.innerText).toLowerCase();
    return inPane(e)&&['поиск','поиск по сообщениям','search','search messages'].includes(label)&&
      !!e.querySelector('.vkuiIcon--search_outline_16,.vkuiIcon--search_outline_24');
  };
  const buttons=all(pane,'button,[role="button"]').filter(searchButton);
  if(action==='inspect')return {ok:true,scope:'search_entry_structure_only',field_count:fields.length,button_count:buttons.length,send_authorized:false};
  if(action==='open_search'){
    if(fields.length===1)return {ok:true,state:'already_open'};
    if(fields.length!==0||buttons.length!==1)return fail('search_entry_not_verified');
    buttons[0].click();return {ok:true,state:'opening'};
  }
  if(fields.length!==1)return fail('search_field_not_verified');
  const input=fields[0];
  if(action==='set_query'){
    if(input.value!==request.query){
      Object.getOwnPropertyDescriptor(win.HTMLInputElement.prototype,'value').set.call(input,request.query);
      input.dispatchEvent(new win.InputEvent('input',{bubbles:true,composed:true,inputType:'insertReplacementText',data:request.query}));
    }
    return input.isConnected&&input.value===request.query?{ok:true,state:'query_set'}:fail('search_query_not_verified');
  }
  if(input.value!==request.query)return fail('search_query_not_verified');
  const tabs=all(pane,'.SearchTabs__tabPanel .SearchConvoTab').filter(e=>e.closest('.ConvoList')===pane);
  if(tabs.length!==1)return fail('search_results_not_verified');
  const containers=all(tabs[0],'.SearchConvoTab__resultsContainer').filter(e=>e.closest('.SearchConvoTab')===tabs[0]);
  if(containers.length!==1)return fail('search_results_not_verified');
  const container=containers[0];
  const rows=[...container.querySelectorAll('.SearchResult')];
  if(rows.length>100||rows.some(e=>e.parentElement.closest('.SearchResult')||e.closest('.SearchConvoTab__resultsContainer')!==container))return fail('search_results_not_verified');
  const matches=[],labels=[];
  for(const row of rows){
    const titles=[...row.querySelectorAll('.SearchResult__title')].filter(e=>e.closest('.SearchResult')===row);
    if(titles.length!==1)return fail('search_results_not_verified');
    const parts=[...titles[0].querySelectorAll('.ConvoTitle__title')];
    if(parts.length>1)return fail('search_results_not_verified');
    const label=norm((parts[0]||titles[0]).textContent);
    if(!label||label.length>200)return fail('search_results_not_verified');
    if(vis(row)&&vis(titles[0]))labels.push(label);
    // Count matching rendered rows even if clipped or hidden. No unique claim
    // about unloaded results or other VK tabs.
    if(label===request.conversation)matches.push({row,title:titles[0]});
  }
  if(action==='candidates')return {ok:true,scope:'rendered_search_candidates_only',labels:labels.slice(0,25),exact_count:matches.length,complete:false,send_authorized:false};
  if(matches.length!==1)return fail(matches.length?'ambiguous_recipient':'recipient_not_found');
  const {row,title}=matches[0];
  if(!vis(row)||!vis(title)||!inPane(row))return fail('recipient_not_visible');
  const opens=all(row,'.SearchResult__open').filter(e=>e.closest('.SearchResult')===row&&inPane(e));
  if(opens.length!==1)return fail('search_open_control_not_verified');
  const control=opens[0];
  if(control.matches('a[href]')){
    let link;try{link=new URL(control.getAttribute('href'),u.origin);}catch{return fail('search_open_control_not_verified');}
    if(link.origin!==u.origin||!/^\/im\/convo\/[0-9]{1,20}$/.test(link.pathname)||!['','?entrypoint=list_all'].includes(link.search)||link.hash||link.username||link.password)return fail('search_open_control_not_verified');
  }else if(!control.matches('button,[role="button"]'))return fail('search_open_control_not_verified');
  if(control.querySelector('input,textarea,[contenteditable],button,[role="button"],a[href]'))return fail('search_open_control_not_verified');
  if(win.location.href!==request.url||input.value!==request.query||!row.isConnected||!control.isConnected)return fail('search_context_changed');
  control.click();return {ok:true,state:'opening_match',send_authorized:false};
}
