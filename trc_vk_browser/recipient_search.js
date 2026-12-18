'use strict';
// Only dialog navigation: never edit composer, upload or submit messages.
function recipientSearch(action,request,doc=document,win=window){
  const fail=(error,reason)=>reason?({ok:false,error,reason}):({ok:false,error});
  if(!['inspect','open_search','set_query','candidates','details','inspect_match','inspect_local_match','open_match','open_recent'].includes(action)||
    typeof request?.query!=='string'||!request.query.trim()||request.query.length>200||
    typeof request?.conversation!=='string'||!request.conversation.trim()||request.conversation.length>200||
    request.url!==win.location.href)return fail('search_context_not_verified');
  let u;try{u=new URL(request.url);}catch{return fail('search_context_not_verified');}
  if(!['https://vk.ru','https://vk.com'].includes(u.origin)||u.username||u.password||u.hash||
     !/^\/im(?:\/convo\/[0-9]{1,20})?\/?$/.test(u.pathname)||!['','?entrypoint=list_all','?entrypoint=conversations_search'].includes(u.search)||
     (u.search==='?entrypoint=conversations_search'&&!/^\/im\/convo\/[0-9]{1,20}$/.test(u.pathname)))return fail('search_context_not_verified');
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
  if(tabs.length!==1)return fail('search_results_not_verified','tab_count');
  const tab=tabs[0];
  // Accept the existing one-container layout or the two independently
  // delimited local/global sections previously observed in the browser lab.
  // Never drop a same-name global result or a hidden rendered result.
  const containers=[...tab.querySelectorAll('.SearchConvoTab__resultsContainer')].filter(e=>e.closest('.SearchConvoTab')===tab);
  if(![1,2].includes(containers.length)||containers.some(e=>!vis(e)||e.parentElement.closest('.SearchConvoTab__resultsContainer')))return fail('search_results_not_verified','container_count');
  if(containers.length===2){
    const headers=[...tab.querySelectorAll('.SearchConvoTab__sectionHeader')].filter(e=>e.closest('.SearchConvoTab')===tab);
    if(headers.length!==1||!vis(headers[0]))return fail('search_results_not_verified','section_boundary');
    const header=headers[0];
    const title=[...header.querySelectorAll('.SearchConvoTab__sectionHeaderText')].filter(e=>e.closest('.SearchConvoTab__sectionHeader')===header);
    const follows=(a,b)=>!!(a.compareDocumentPosition(b)&4)&&!a.contains(b)&&!b.contains(a);
    if(title.length!==1||!vis(title[0])||!['глобальный поиск','global search'].includes(norm(title[0].textContent).toLowerCase())||
       !follows(containers[0],header)||!follows(header,containers[1]))return fail('search_results_not_verified','section_boundary');
  }
  const rows=[...tab.querySelectorAll('.SearchResult')];
  if(rows.length>100||rows.some(e=>e.closest('.SearchConvoTab')!==tab||e.parentElement.closest('.SearchResult')||!containers.includes(e.closest('.SearchConvoTab__resultsContainer'))))return fail('search_results_not_verified','row_nesting_or_limit');
  const matches=[],labels=[],shape=[containers.length];
  if(all(tab,'[aria-busy="true"],[role="progressbar"]').length||containers.some(e=>e.getAttribute('aria-busy')==='true')||tab.getAttribute('aria-busy')==='true')return fail('search_results_loading','visible_loading_indicator');
  for(const row of rows){
    const titles=[...row.querySelectorAll('.SearchResult__title')].filter(e=>e.closest('.SearchResult')===row);
    if(titles.length!==1)return fail('search_results_not_verified','title_count');
    const parts=[...titles[0].querySelectorAll('.ConvoTitle__title')];
    if(parts.length>1)return fail('search_results_not_verified','title_parts');
    const label=norm((parts[0]||titles[0]).textContent);
    if(!label||label.length>200)return fail('search_results_not_verified','title_value');
    const shown=vis(row)&&vis(titles[0]);
    if(shown)labels.push(label);
    // A bounded local structural fingerprint is a change detector, not identity.
    // Include subhead, image source and open-control evidence without returning
    // the raw attributes or subhead text to the caller.
    const elements=[...row.querySelectorAll('.SearchResult__open,.SearchResult__title a[href],.SearchResult__avatar,.SearchResult__avatar *, .SearchResult__subhead')].filter(e=>e.closest('.SearchResult')===row);
    if(elements.length>80)return fail('search_results_not_verified','row_structure_limit');
    const structure=elements.map(e=>[
      e.tagName,
      [...e.classList].filter(c=>/^(?:SearchResult__|ConvoTitle__)/.test(c)).sort().slice(0,10),
      vis(e),
      (e.getAttribute('href')||'').slice(0,512),
      (e.getAttribute('src')||'').slice(0,1500),
      (e.getAttribute('data-src')||'').slice(0,1500),
      (e.matches('.SearchResult__avatar,.SearchResult__avatar *')?win.getComputedStyle(e).backgroundImage||'':'').slice(0,1500),
      e.matches('.SearchResult__subhead')?norm(e.textContent).slice(0,200):'',
      e.matches(':disabled,[aria-disabled="true"]')
    ]);
    shape.push([containers.indexOf(row.closest('.SearchConvoTab__resultsContainer')),label,shown,structure]);
    // Count matching rendered rows even if clipped or hidden. No unique claim
    // about unloaded results or other VK tabs.
    if(label===request.conversation)matches.push({row,title:titles[0]});
  }
  const visibleExact=matches.filter(({row,title})=>vis(row)&&vis(title)).length;
  const heads=[...tab.querySelectorAll('.SearchConvoTab__sectionHeader')];
  let local=matches,localBoundary=containers.length===2;
  if(containers.length===2)local=matches.filter(({row})=>row.closest('.SearchConvoTab__resultsContainer')===containers[0]);
  else if(heads.length){
    const h=heads[0],titles=h.querySelectorAll('.SearchConvoTab__sectionHeaderText');
    if(heads.length!==1||!vis(h)||titles.length!==1||!vis(titles[0])||
       !['глобальный поиск','global search'].includes(norm(titles[0].textContent).toLowerCase())||
       rows.some(r=>r.contains(h)||h.contains(r)))local=[];
    else {local=matches.filter(({row})=>row.compareDocumentPosition(h)&4);localBoundary=true;}
  }
  shape.push(local.map(item=>matches.indexOf(item)));
  const fingerprint=JSON.stringify(shape);
  // Two independent 32-bit accumulators detect ordinary UI changes, not
  // adversarial collisions. Never use this fingerprint as a recipient ID.
  let h1=2166136261,h2=0x9e3779b9;
  for(let i=0;i<fingerprint.length;i++){
    const c=fingerprint.charCodeAt(i);
    h1=Math.imul(h1^c,16777619)>>>0;
    h2=Math.imul(h2^c,2246822519)>>>0;
  }
  const signature=h1.toString(16).padStart(8,'0')+h2.toString(16).padStart(8,'0');
  const observation={local_exact_count:local.length,local_boundary_verified:localBoundary,signature,exact_count:matches.length,visible_exact_count:visibleExact,rendered_count:rows.length};
  if(action==='candidates')return {ok:true,scope:'rendered_search_candidates_only',labels:labels.slice(0,25),...observation,complete:false,send_authorized:false};
  // The caller must supply the just-observed stable signature. No navigation
  // or details are accepted after a count, order, visibility or shape change.
  if(request.expected_signature!==signature)return {ok:false,error:'candidate_set_changed',exact_count:matches.length,visible_exact_count:visibleExact,rendered_count:rows.length};
  const recent=action==='open_recent';
  let chosen=0,selection=null;
  if(action==='details'||recent){
    const routeOf=href=>{
      try{const x=new URL(href,u.origin);
        if(x.origin!==u.origin||x.username||x.password||x.hash||!['','?entrypoint=list_all','?entrypoint=conversations_search'].includes(x.search)||!/^\/im\/convo\/[0-9]{1,20}$/.test(x.pathname))return null;
        return x.href;
      }catch{return null;}
    };
    const profileOf=href=>{
      try{const x=new URL(href,u.origin);
        return x.origin===u.origin&&!x.username&&!x.password&&!x.search&&!x.hash&&/^\/id[1-9][0-9]{0,19}$/.test(x.pathname)?x.pathname:null;
      }catch{return null;}
    };
    const imageOf=src=>{
      try{const x=new URL(src);
        return x.protocol==='https:'&&!x.username&&!x.password&&!x.hash&&!x.port&&x.href.length<=1500&&
          /^(?:[a-z0-9-]+\.)*(?:userapi\.com|vkuserphoto\.ru|vk-cdn\.net)$/.test(x.hostname)?x.href:null;
      }catch{return null;}
    };
    const unique=items=>{const xs=[...new Set(items.filter(Boolean))];return xs.length===1?xs[0]:null;};
    const output=[];
    // A global result is not evidence of an existing conversation.
    // Only a verified, ordered boundary can separate it from local chats.
    const pool=recent?local:matches;
    if(recent&&!pool.length)return fail('recency_unverified');
    for(const {row,title} of pool){
      const opens=all(row,'.SearchResult__open').filter(e=>e.closest('.SearchResult')===row&&inPane(e));
      const route=opens.length===1&&opens[0].matches('a[href]')?routeOf(opens[0].getAttribute('href')):null;
      const profile=unique(all(row,'.SearchResult__avatar a[href],a.SearchResult__avatar[href],.SearchResult__title a[href],a.SearchResult__title[href]').filter(e=>e.closest('.SearchResult')===row).map(e=>profileOf(e.getAttribute('href'))));
      // The real result rows have no anchor links and use a dedicated avatar
      // wrapper. Inspect its rendered image or a single CSS background URL.
      // Never infer profile identity from an image or send it as a credential.
      const wrappers=all(row,'.SearchResult__avatar').filter(e=>e.closest('.SearchResult')===row);
      const urls=[];
      if(wrappers.length===1){
        const wrapper=wrappers[0],nodes=[wrapper,...all(wrapper,'*')].filter(e=>e.closest('.SearchResult')===row);
        if(nodes.length<=40)for(const e of nodes){
          if(e.tagName==='IMG')urls.push(imageOf(e.currentSrc||e.getAttribute('src')));
          const background=win.getComputedStyle(e).backgroundImage;
          const match=typeof background==='string'&&background.match(/^url\(["']?([^"')]+)["']?\)$/);
          if(match)urls.push(imageOf(match[1]));
        }
      }
      const avatar=unique(urls);
      // Only explicit last-message datetime within an independently route-matched
      // dialog-list row. Never infer from the order of search results or text.
      let last=null;
      if(route){
        const peers=all(pane,'.ConvoListItem').filter(e=>!e.closest('.SearchResult')&&
          all(e,'a[href]').some(a=>routeOf(a.getAttribute('href'))===route));
        if(peers.length===1){
          const times=all(peers[0],'.ConvoListItem__date time[datetime],time.ConvoListItem__date[datetime]');
          const preview=all(peers[0],'.ConvoListItem__message,.ConvoListItem__text');
          if(times.length===1&&preview.length&&preview.some(e=>e.textContent.trim())&&
             !peers[0].querySelector('[class*="draft" i],[data-draft]')&&
             !preview.some(e=>/^(draft|черновик)\s*:/i.test(norm(e.textContent)))){
            const t=times[0].getAttribute('datetime');
            if(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?(?:Z|[+-]\d\d:\d\d)$/.test(t)&&Number.isFinite(Date.parse(t))&&
               new Date(t.slice(0,10)+'T00:00:00Z').toISOString().slice(0,10)===t.slice(0,10)&&
               Number(t.slice(11,13))<24)last=new Date(t).toISOString();
          }
        }
      }
      output.push({conversation:request.conversation,profile_path:profile,dialog_url:route,avatar_url:avatar,last_message_at:last,visible:vis(row)&&vis(title)});
    }
    if(!recent)return {ok:true,scope:'rendered_recipient_details_only',candidates:output,complete:false,send_authorized:false};
    // Resolve and click in the same DOM turn. No caller-supplied ordinal.
    if(output.some(c=>!c.visible||!c.profile_path||!c.dialog_url||!c.last_message_at)||
       new Set(output.map(c=>c.profile_path)).size!==output.length||
       new Set(output.map(c=>new URL(c.dialog_url).pathname)).size!==output.length)return fail('recency_unverified');
    const dates=output.map(c=>Date.parse(c.last_message_at)),latest=Math.max(...dates);
    if(dates.filter(d=>d===latest).length!==1)return fail('recency_tied');
    const winner=dates.indexOf(latest);
    chosen=matches.indexOf(pool[winner]);
    selection={selected_url:output[winner].dialog_url,last_message_at:output[winner].last_message_at,
      compared_count:pool.length,selection_rule:'latest_verified_message'};

  }
  // An ordinal is usable only for read-only investigation, never an identity
  // or send authorization. Count hidden matches and reject changed count.
  const localInspection=action==='inspect_local_match';
  const inspecting=action==='inspect_match'||localInspection;
  const inspectionPool=localInspection?local:matches;
  if(localInspection&&!localBoundary)return fail('local_boundary_not_verified');
  if(localInspection&&/^\/im\/convo\//.test(u.pathname)){
    const comps=all(doc,'.ConvoMain .ConvoMain__composer');
    if(comps.length!==1)return fail('draft_state_not_verified');
    const editors=all(comps[0],'[contenteditable="true"].ConvoComposer__input');
    const files=[...comps[0].querySelectorAll('input[type=file]')];
    if(editors.length!==1||!editors[0].isContentEditable||files.length!==1||files[0].files?.length!==0||
       comps[0].querySelector('.ComposerAttaches__item,.ConvoMessageWithoutBubble__mediaAttachments,.ConvoComposer__attachment,.ComposerSelecting,[class*="Composer"][class*="Reply"],[class*="Composer"][class*="Forward"],[class*="Composer"][class*="EditMessage"]')||
       editors[0].querySelector('[contenteditable="false"],img,textarea,input')||
       editors[0].textContent!==''||!['','\n'].includes(editors[0].innerText))return fail('draft_state_not_verified');
  }
  if(inspecting){
    if(!Number.isInteger(request.expected_count)||request.expected_count<1||request.expected_count>10||
      inspectionPool.length!==request.expected_count||!Number.isInteger(request.candidate_index)||
      request.candidate_index<0||request.candidate_index>=inspectionPool.length||
      inspectionPool.some(({row,title})=>!vis(row)||!vis(title)))return fail('candidate_set_changed');
  }else if(!recent&&matches.length!==1)return fail(matches.length?'ambiguous_recipient':'recipient_not_found');
  const {row,title}=inspecting?inspectionPool[request.candidate_index]:matches[chosen];
  if(!vis(row)||!vis(title)||!inPane(row))return fail('recipient_not_visible');
  const opens=all(row,'.SearchResult__open').filter(e=>e.closest('.SearchResult')===row&&inPane(e));
  if(opens.length!==1)return fail('search_open_control_not_verified');
  const control=opens[0];
  if(control.matches('a[href]')){
    let link;try{link=new URL(control.getAttribute('href'),u.origin);}catch{return fail('search_open_control_not_verified');}
    if(link.origin!==u.origin||!/^\/im\/convo\/[0-9]{1,20}$/.test(link.pathname)||!['','?entrypoint=list_all','?entrypoint=conversations_search'].includes(link.search)||link.hash||link.username||link.password)return fail('search_open_control_not_verified');
  }else if(!control.matches('button,[role="button"]'))return fail('search_open_control_not_verified');
  if(control.querySelector('input,textarea,[contenteditable],button,[role="button"],a[href]'))return fail('search_open_control_not_verified');
  if(win.location.href!==request.url||input.value!==request.query||!row.isConnected||!control.isConnected)return fail('search_context_changed');
  control.click();return {ok:true,...selection,state:inspecting?'opening_for_inspection':'opening_match',send_authorized:false};
}
