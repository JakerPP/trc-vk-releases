"""Experimental, local-only VK UI reader. No login, cookies, storage or sending."""
import json
import re
import time
from urllib.parse import parse_qsl, urlparse

ENDPOINT = 'ws://127.0.0.1:9222/session'
UI_CLASS = r'(?:Convo|vkui|Messenger)[A-Za-z0-9_-]{1,80}'
UI_CONTROL = r'List|Dialog|Search|Composer|Editor|Input|Attach|Upload|File|Send|Unread|Counter'
SEARCH_CLASS = r'(?:Convo|vkui|Messenger|Search|ImSearch|imSearch|im-search|im_search|ChatSearch|Peer|Cell|im-|im_)[A-Za-z_-][A-Za-z0-9_-]{0,79}'
VK_HOSTS = frozenset({"vk.ru", 'vk.com', 'www.vk.com', 'm.vk.com', 'web.vk.me', 'vk.me'})


def messenger_url(url):
    try:
        u = urlparse(url)
        return u.scheme == 'https' and u.hostname in VK_HOSTS and u.username is None and u.password is None and u.port in (None, 443) and (u.path.rstrip('/') == '/im' or u.path.startswith('/im/') or (u.hostname == 'web.vk.me' and u.path in ('', '/')))
    except (TypeError, ValueError):
        return False


def legacy_openable_url(url):
    if not messenger_url(url):
        return False
    parsed = urlparse(url)
    if parsed.fragment or parsed.path.rstrip('/') not in ('', '/im'):
        return False
    fields = parse_qsl(parsed.query, keep_blank_values=True)
    return (len(fields) == 1 and fields[0][0] in ('sel', 'peer') and
            re.fullmatch(r'(?:c|-)?[0-9]{1,20}', fields[0][1]) is not None)


def openable_url(url):
    # Explicit destination only. Retain legacy forms and permit the observed
    # VK path form without arbitrary navigation/query parameters.
    if not isinstance(url, str) or len(url) > 512 or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        return False
    if legacy_openable_url(url):
        return True
    if not messenger_url(url):
        return False
    parsed = urlparse(url)
    return (parsed.netloc in ('vk.ru', 'vk.com', 'www.vk.com')
            and re.fullmatch(r'/im/convo/[0-9]{1,20}', parsed.path) is not None
            and not parsed.fragment and parsed.query in ('', 'entrypoint=list_all', 'entrypoint=conversations_search'))


# Fixed script: never accepts arbitrary JavaScript. Require an identifiable
# message log and a matching conversation heading. Unknown UI fails closed.
READ_SCRIPT = r'''(function(expected, marker = null, historyMode = null, query = null) {
    const initialURL=location.href;
    const intersects = (a, b) => a.bottom>b.top && a.right>b.left && a.top<b.bottom && a.left<b.right;
    const contains = (outer, inner) => outer.top<=inner.top && outer.left<=inner.left && outer.bottom>=inner.bottom && outer.right>=inner.right;
    const viewport = {top:0, left:0, bottom:innerHeight, right:innerWidth};
    const visible = el => {
      if (!el || !el.isConnected || !el.getClientRects().length) return false;
      for(let p=el;p;p=p.parentElement){
        const s=getComputedStyle(p);
        if(s.display==='none'||s.visibility!=='visible'||s.contentVisibility==='hidden'||Number(s.opacity)===0||p.hidden||p.getAttribute('aria-hidden')==='true') return false;
      }
      return intersects(el.getBoundingClientRect(), viewport);
    };
    const normalize = s => (s||'').trim().replace(/\s+/g,' ');
    if (Array.from(document.querySelectorAll('input[type=password],input[autocomplete=one-time-code]')).some(visible))
      return JSON.stringify({ok:false,error:'authentication_screen'});
    if(historyMode==='visible_dialogs'){
      const fail=error=>JSON.stringify({ok:false,error});
      const panes=Array.from(document.querySelectorAll('.ConvoList')).filter(visible);
      if(panes.length!==1) return fail('dialog_list_not_verified');
      const pane=panes[0];
      if(Array.from(pane.querySelectorAll('.ConvoList__searchHeader,.SearchTabs__tabPanel,.SearchConvoTab')).some(visible))
        return fail('dialog_list_search_active');
      if(Array.from(pane.querySelectorAll('input[type=search],input.vkuiSearch__nativeInput')).some(el=>visible(el)&&normalize(el.value)))
        return fail('dialog_list_search_active');
      const paneVisible=el=>{
        if(!visible(el)||!pane.contains(el)) return false;
        const rect=el.getBoundingClientRect();
        let left=Math.max(0,rect.left),right=Math.min(innerWidth,rect.right);
        let top=Math.max(0,rect.top),bottom=Math.min(innerHeight,rect.bottom);
        for(let p=el.parentElement;p;p=p.parentElement){
          const s=getComputedStyle(p), b=p.getBoundingClientRect();
          if(['hidden','clip','scroll','auto'].includes(s.overflowX)){
            left=Math.max(left,b.left+p.clientLeft);right=Math.min(right,b.left+p.clientLeft+p.clientWidth);
          }
          if(['hidden','clip','scroll','auto'].includes(s.overflowY)){
            top=Math.max(top,b.top+p.clientTop);bottom=Math.min(bottom,b.top+p.clientTop+p.clientHeight);
          }
          if(right<=left||bottom<=top) return false;
        }
        return right>left&&bottom>top;
      };
      // Live class inventory confirms these class names, not the exact
      // nesting or label semantics. Return candidates, never inferred URLs.
      const actualRows=Array.from(pane.querySelectorAll('.ConvoListItem')).filter(el=>paneVisible(el)&&el.closest('.ConvoList')===pane&&!el.parentElement?.closest('.ConvoListItem')&&!el.closest('.ConvoMain,.ConvoHistory__content,.ConvoMain__composer'));
      if(actualRows.length){
        const candidates=[];
        for(const row of actualRows.slice(0,250)){
          const headings=Array.from(row.querySelectorAll('.ConvoListItem__heading')).filter(el=>paneVisible(el)&&el.closest('.ConvoListItem')===row);
          if(headings.length!==1) continue;
          const h=headings[0];
          if(h.querySelector('.ConvoListItem__author,.ConvoListItem__message,.ConvoListItem__text,.ConvoListItem__date')) continue;
          const name=normalize(h.innerText);
          if(!name||name.length>200) continue;
          const badges=Array.from(row.querySelectorAll('[aria-label]')).filter(el=>paneVisible(el)&&el.closest('.ConvoListItem')===row&&!el.closest('.ConvoListItem__heading,.ConvoListItem__author,.ConvoListItem__message,.ConvoListItem__text,.ConvoListItem__date'));
          const counts=[];
          for(const badge of badges){
            const m=normalize(badge.getAttribute('aria-label')).match(/^(?:([1-9][0-9]{0,5}) (?:unread messages?|непрочитанн(?:ое сообщение|ых сообщений|ых сообщения))|(?:unread messages?|непрочитанные сообщения): ([1-9][0-9]{0,5}))$/i);
            if(m) counts.push(Number(m[1]||m[2]));
          }
          candidates.push({conversation:name,dialog_url:null,unread:counts.length===1?'visible':counts.length>1?'ambiguous':'not_observed',unread_count:counts.length===1?counts[0]:null});
          if(candidates.length===25) break;
        }
        if(!candidates.length) return fail('dialog_list_not_verified');
        if(location.href!==initialURL) return fail('dialog_url_mismatch');
        return JSON.stringify({ok:true,scope:'visible_dialog_row_candidates_only',dialogs:candidates,complete:false});
      }
      const links=Array.from(pane.querySelectorAll('a[href]')).filter(el=>paneVisible(el)&&el.closest('.ConvoList')===pane&&!el.closest('.ConvoMain,.ConvoHistory__content,.ConvoMain__composer'));
      const rows=[], seen=new Set();
      for(const link of links.slice(0,250)){
        const titles=Array.from(link.querySelectorAll('.ConvoTitle__title,.ConvoTitle__author')).filter(paneVisible);
        if(titles.length!==1) continue;
        const name=normalize(titles[0].innerText);
        if(!name||name.length>200) continue;
        let dest;
        try{dest=new URL(link.href);}catch{continue;}
        if(dest.origin!==location.origin||dest.username||dest.password||dest.hash) continue;
        const modern=/^\/im\/convo\/[0-9]{1,20}$/.test(dest.pathname)&&['','?entrypoint=list_all','?entrypoint=conversations_search'].includes(dest.search);
        const legacy=dest.pathname.replace(/\/$/,'')==='/im'&&/^\?(sel|peer)=(c|-)?[0-9]{1,20}$/.test(dest.search);
        if(!modern&&!legacy) continue;
        if(seen.has(dest.href)) return fail('dialog_list_not_verified');
        seen.add(dest.href);
        const badges=Array.from(link.querySelectorAll('[aria-label]')).filter(paneVisible);
        const counts=[];
        for(const badge of badges){
          const label=normalize(badge.getAttribute('aria-label'));
          const m=label.match(/^(?:([1-9][0-9]{0,5}) (?:unread messages?|непрочитанн(?:ое сообщение|ых сообщений|ых сообщения))|(?:unread messages?|непрочитанные сообщения): ([1-9][0-9]{0,5}))$/i);
          if(m) counts.push(Number(m[1]||m[2]));
        }
        const unread=counts.length===1?'visible':counts.length>1?'ambiguous':'not_observed';
        rows.push({conversation:name,dialog_url:dest.href,unread,unread_count:counts.length===1?counts[0]:null});
        if(rows.length===25) break;
      }
      if(!rows.length) return fail('dialog_list_not_verified');
      if(location.href!==initialURL) return fail('dialog_url_mismatch');
      return JSON.stringify({ok:true,scope:'visible_dialog_links_only',dialogs:rows,complete:false});
    }
    if(['search','search_state','search_results','search_candidates'].includes(historyMode)){
      const inputs=Array.from(document.querySelectorAll('.ConvoList .ConvoList__search .vkuiSearch__host input.vkuiSearch__nativeInput,.ConvoList .ConvoList__searchBar .vkuiSearch__host input.vkuiSearch__nativeInput'))
        .filter(el=>visible(el) && ['text','search'].includes(el.type) && !el.readOnly &&
          !el.matches(':disabled') && !el.closest('.ConvoMain__composer,.ConvoMain__composerWrapper'));
      if(inputs.length!==1) return JSON.stringify({ok:false,error:'search_field_not_verified'});
      const input=inputs[0];
      if(historyMode==='search' && input.value!==query){
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,query);
        input.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true,inputType:'insertReplacementText',data:query}));
      }
      if(historyMode==='search_candidates'){
        if(input.value!==query) return JSON.stringify({ok:false,error:'search_query_not_verified'});
        const pane=input.closest('.ConvoList');
        const tabs=Array.from(pane.querySelectorAll('.SearchTabs__tabPanel .SearchConvoTab')).filter(el=>visible(el)&&el.closest('.ConvoList')===pane);
        if(tabs.length!==1) return JSON.stringify({ok:false,error:'search_results_not_verified'});
        const tab=tabs[0];
        const reject=()=>JSON.stringify({ok:false,error:'search_results_not_verified'});
        const containers=Array.from(tab.querySelectorAll('.SearchConvoTab__resultsContainer'));
        if(![1,2].includes(containers.length)||containers.some(el=>!visible(el)||el.closest('.SearchConvoTab')!==tab||
           el.parentElement.closest('.SearchConvoTab__resultsContainer'))||tab.matches('[aria-busy="true"]')||
           tab.querySelector('[aria-busy="true"],[role="progressbar"]')) return reject();
        const container=containers[0];
        // This action reports local labels only. Global duplicates still block owner navigation.
        const headers=tab.querySelectorAll('.SearchConvoTab__sectionHeader');
        if(headers.length!==1||!visible(headers[0])||headers[0].closest('.SearchConvoTab')!==tab) return reject();
        const header=headers[0];
        const headerLabels=header.querySelectorAll('.SearchConvoTab__sectionHeaderText');
        if(headerLabels.length!==1||!visible(headerLabels[0])||
           !['глобальный поиск','global search'].includes(normalize(headerLabels[0].innerText).toLowerCase())) return reject();
        const before=(a,b)=>!a.contains(b)&&!b.contains(a)&&!!(a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_FOLLOWING);
        if(containers.length===2&&(!before(container,header)||!before(header,containers[1]))) return reject();
        const rows=Array.from(tab.querySelectorAll('.SearchResult'));
        if(rows.length>100||rows.some(row=>row.closest('.SearchConvoTab')!==tab||row.parentElement.closest('.SearchResult')||
           !containers.includes(row.closest('.SearchConvoTab__resultsContainer'))||row.contains(header)||header.contains(row))) return reject();
        const candidates=[];
        for(const row of container.querySelectorAll('.SearchResult')){
          if(!visible(row)||row.closest('.SearchConvoTab__resultsContainer')!==container||row.parentElement.closest('.SearchResult')) continue;
          if(row.contains(header)||header.contains(row)||!(row.compareDocumentPosition(header)&Node.DOCUMENT_POSITION_FOLLOWING)) continue;
          const opens=Array.from(row.querySelectorAll('.SearchResult__open')).filter(el=>visible(el)&&el.closest('.SearchResult')===row);
          const titles=Array.from(row.querySelectorAll('.SearchResult__title')).filter(el=>visible(el)&&el.closest('.SearchResult')===row);
          if(opens.length!==1||titles.length!==1) continue;
          const titleParts=Array.from(titles[0].querySelectorAll('.ConvoTitle__title')).filter(visible);
          if(titleParts.length>1) continue;
          const label=normalize((titleParts[0]||titles[0]).innerText);
          if(label&&label.length<=200) candidates.push({conversation:label});
          if(candidates.length>=25) break;
        }
        if(!candidates.length) return JSON.stringify({ok:false,error:'search_results_not_verified'});
        return JSON.stringify({ok:true,scope:'visible_vk_local_search_candidates',candidates});
      }
      if(historyMode==='search_results'){
        if(input.value!==query) return JSON.stringify({ok:false,error:'search_query_not_verified'});
        const ids=normalize(input.getAttribute('aria-controls')).split(' ').filter(Boolean);
        if(ids.length!==1) return JSON.stringify({ok:false,error:'search_results_not_verified'});
        const regions=Array.from(document.querySelectorAll('[role=listbox][id]'))
          .filter(el=>el.id===ids[0] && visible(el) && !el.contains(input));
        if(regions.length!==1) return JSON.stringify({ok:false,error:'search_results_not_verified'});
        const matches=[];
        for(const option of regions[0].querySelectorAll('[role=option]')){
          if(!visible(option) || option.closest('[role=listbox]')!==regions[0]) continue;
          if(option.closest('.ConvoMain__composer,.ConvoHistory__content')) continue;
          const links=option.matches('a[href]') ? [option] : Array.from(option.querySelectorAll('a[href]')).filter(visible);
          if(links.length!==1) continue;
          const label=normalize(links[0].getAttribute('aria-label') || option.getAttribute('aria-label'));
          if(label && label.length<=200) matches.push({conversation:label,dialog_url:links[0].href});
          if(matches.length>=25) break;
        }
        return JSON.stringify({ok:true,scope:'visible_vk_search_dialog_links',matches});
      }
      return JSON.stringify({ok:true,scope:'vk_search_field_only',query_set:input.isConnected && input.value===query});
    }
    let logs=historyMode===null ? Array.from(document.querySelectorAll('[role=log]')).filter(visible) : [];
    let vkHistory=false;
    if(logs.length===0){
      const selector=['identity','inspect','current','prepare_draft'].includes(historyMode) ? '.ConvoHistory__flow' :
        '.ConvoHistory__flow .ConvoHistory__messageBlock .ConvoHistory__messageWrapper .ConvoMessageWithoutBubble';
      logs=Array.from(document.querySelectorAll('.ConvoHistory__content'))
        .filter(el => visible(el) && el.querySelector(selector));
      vkHistory=logs.length===1;
    }
    if(logs.length!==1) {
      // Diagnostic metadata only: never return message text, IDs or URLs.
      const chains = [];
      if(marker !== null) {
        const blocks=Array.from(document.querySelectorAll('.ConvoMessageWithoutBubble')).filter(visible).slice(0,2);
        for(const block of blocks){
          const chain=[];
          for(let p=block;p&&chain.length<12;p=p.parentElement){
            const classes=String(p.className||'').split(/\s+/).filter(c=>/^Convo[A-Za-z0-9_-]{1,80}$/.test(c)).slice(0,5);
            chain.push(classes);
          }
          chains.push(chain);
        }
      }
      return JSON.stringify({ok:false,error:'message_region_not_verified',structure:chains});
    }
    const log=logs[0];
    const main=vkHistory ? log.closest('.ConvoMain') : null;
    const authors=()=>Array.from(main.querySelectorAll(':scope .ConvoHeader .ConvoHeader__title .ConvoTitle__author'))
      .filter(el => el.closest('.ConvoMain')===main && !log.contains(el) && visible(el));
    let matching=false;
    if(vkHistory) {
      // VK's title must belong to the same conversation pane as the history.
      if(main) {
        const heading=authors();
        const actual=heading.length===1 ? normalize(heading[0].innerText) : '';
        if(historyMode==='current' && actual && actual.length<=200)
          return JSON.stringify({ok:true,conversation:actual,scope:'verified_dialog_identity'});
        matching=actual!=='' && actual===expected;
      }
    } else {
      // Keep the accessible title checks for semantic message logs.
      matching=normalize(log.getAttribute('aria-label'))===expected;
      const scope=log.closest('section,[role=region],article');
      if(!matching && scope) {
        const headings=Array.from(scope.querySelectorAll('h1,h2,h3,[role=heading]')).filter(el => !log.contains(el) && visible(el));
        matching=headings.length===1 && normalize(headings[0].innerText)===expected;
      }
    }
    if(!matching) {
      const chains=[];
      if(vkHistory && marker !== null){
        // Locate only exact occurrences of the requested label outside history.
        // Do not return text or identifying attributes. The result remains a refusal.
        const candidates=Array.from(document.querySelectorAll('a,span,div,strong,b,h1,h2,h3,[role=heading]')).filter(el=>{
          if(log.contains(el)||el.contains(log)||!visible(el)||normalize(el.innerText)!==expected) return false;
          return !Array.from(el.children).some(child=>visible(child)&&normalize(child.innerText)===expected);
        });
        const r=log.getBoundingClientRect();
        candidates.sort((a,b)=>{
          const score=el=>{const q=el.getBoundingClientRect();return Math.abs(q.bottom-r.top)+(q.left<r.left||q.right>r.right?10000:0);};
          return score(a)-score(b);
        });
        for(const el of candidates.slice(0,2)){
          const chain=[];
          for(let p=el;p&&chain.length<12;p=p.parentElement){
            chain.push(String(p.className||'').split(/\s+/).filter(c=>/^(?:Convo|vkui)[A-Za-z0-9_-]{1,80}$/.test(c)).slice(0,5));
          }
          chains.push(chain);
        }
      }
      return JSON.stringify({ok:false,error:'conversation_not_verified',structure:chains});
    }
    const scope='visible_message_log_only';
    if(historyMode==='identity') return JSON.stringify({ok:true,conversation:expected,scope});
    if(historyMode==='inspect' || historyMode==='prepare_draft'){
      const inPane=el=>el.closest('.ConvoMain')===main;
      const shown=el=>{
        if(!visible(el)) return false;
        const r=el.getBoundingClientRect();
        const clip={...viewport};
        for(let p=el.parentElement;p;p=p.parentElement){
          const s=getComputedStyle(p), b=p.getBoundingClientRect();
          if(s.overflowX!=='visible'){
            clip.left=Math.max(clip.left,b.left+p.clientLeft);
            clip.right=Math.min(clip.right,b.left+p.clientLeft+p.clientWidth);
          }
          if(s.overflowY!=='visible'){
            clip.top=Math.max(clip.top,b.top+p.clientTop);
            clip.bottom=Math.min(clip.bottom,b.top+p.clientTop+p.clientHeight);
          }
        }
        return clip.left<clip.right && clip.top<clip.bottom && intersects(r,clip);
      };
      const visibleInPane=(selector, root=main)=>Array.from(root.querySelectorAll(selector))
        .filter(el=>inPane(el)&&shown(el));
      const unreadMarkers=visibleInPane('.ConvoMain__historyUnread');
      const unread=unreadMarkers.length===1 ? 'visible' : unreadMarkers.length ? 'ambiguous' : 'not_observed';
      let unread_count=null;
      if(unread==='visible'){
        const marker=unreadMarkers[0];
        const label=normalize(marker.getAttribute('aria-label')||marker.innerText);
        const count=label.match(/^([1-9][0-9]{0,5}) (?:unread messages?|непрочитанн(?:ое|ых) сообщени(?:е|я|й))$/iu);
        if(count) unread_count=Number(count[1]);
      }
      const composers=visibleInPane('.ConvoMain__composerWrapper .ConvoMain__composer');
      const editors=composers.length===1 ? visibleInPane('textarea,[contenteditable]',composers[0])
        .filter(el=>el instanceof HTMLTextAreaElement || (el.isContentEditable && !el.parentElement?.isContentEditable)) : [];
      if(historyMode==='prepare_draft'){
        const editor=editors.length===1 ? editors[0] : null;
        if(!editor || editor.matches(':disabled,[aria-disabled=true]') || editor.readOnly)
          return JSON.stringify({ok:false,error:'composer_not_verified'});
        const old=editor instanceof HTMLTextAreaElement ? editor.value : editor.innerText;
        if(old===query) return JSON.stringify({ok:true,conversation:expected,scope:'vk_draft_only',draft:'already_prepared'});
        const placeholder=editor.isContentEditable && !editor.textContent && !old.trim();
        if((old&&!placeholder) || composers[0].querySelector('.ConvoMessageWithoutBubble__mediaAttachments') ||
           Array.from(composers[0].querySelectorAll('input[type=file]')).some(el=>el.files?.length))
          return JSON.stringify({ok:false,error:'composing_draft_exists'});
        if(editor instanceof HTMLTextAreaElement){
          Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(editor,query);
          editor.dispatchEvent(new InputEvent('input',{bubbles:true,composed:true,inputType:'insertText',data:query}));
        } else {
          editor.focus({preventScroll:true});
          const heading=authors();
          if(location.href!==initialURL || heading.length!==1 || normalize(heading[0].innerText)!==expected)
            return JSON.stringify({ok:false,error:'conversation_not_verified'});
          if(document.activeElement!==editor || !editor.isConnected || editor.closest('.ConvoMain')!==main ||
             editor.innerText!==old)
            return JSON.stringify({ok:false,error:'composer_not_verified'});
          const range=document.createRange();
          range.selectNodeContents(editor);
          const selection=getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
          document.execCommand('insertText',false,query);
        }
        const actual=editor instanceof HTMLTextAreaElement ? editor.value : editor.innerText;
        if(!editor.isConnected || actual!==query) return JSON.stringify({ok:false,error:'draft_outcome_unverified'});
        return JSON.stringify({ok:true,conversation:expected,scope:'vk_draft_only',draft:'prepared'});
      }
      let composer='not_verified';
      if(editors.length===1){
        const editor=editors[0];
        if(editor.matches(':disabled,[aria-disabled=true]')||editor.readOnly) composer='disabled';
        else {
          const text=editor instanceof HTMLTextAreaElement ? editor.value : editor.innerText;
          composer=normalize(text) ? 'has_draft' : 'empty';
        }
      }
      const media=visibleInPane('.ConvoHistory__messageWrapper .ConvoMessageWithoutBubble__mediaAttachments',log);
      const media_groups=media.filter(el=>!el.parentElement?.closest('.ConvoMessageWithoutBubble__mediaAttachments')).length;
      return JSON.stringify({ok:true,conversation:expected,scope:'verified_dialog_ui_only',unread,unread_count,composer,media_groups});
    }
    if(historyMode==='older'){
      let scroller=log;
      while(scroller && scroller!==main &&
            (!['auto','scroll'].includes(getComputedStyle(scroller).overflowY) ||
             scroller.scrollHeight<=scroller.clientHeight+1)){
        scroller=scroller.parentElement;
      }
      let scroll_result='scroll_container_not_verified';
      if(scroller && scroller!==main && scroller.closest('.ConvoMain')===main && visible(scroller)){
        const before=scroller.scrollTop;
        scroller.scrollTo({top:before-Math.max(1,Math.floor(scroller.clientHeight*0.75)),behavior:'instant'});
        scroll_result=scroller.scrollTop<before ? 'moved' : 'no_older_viewport';
      }
      return JSON.stringify({ok:true,conversation:expected,scope,scroll_result});
    }
    const markerResult = present => JSON.stringify({
      ok:true, conversation:expected, marker_present:present, scope:'visible_message_log_only'
    });
    const text=[];
    let chars=0;
    let examined=0;
    const walk=document.createTreeWalker(log,NodeFilter.SHOW_TEXT);
    for(let n=walk.nextNode();n;n=walk.nextNode()){
      if(++examined>5000) return JSON.stringify({ok:false,error:'message_scan_limit'});
      const p=n.parentElement;
      if(vkHistory && (p.closest('.ConvoMain')!==main ||
         !p.closest('.ConvoHistory__messageWrapper .ConvoMessageWithoutBubble')))continue;
      if(!visible(p)||p.closest('input,textarea,[contenteditable]:not([contenteditable=false]),script,style,button,select'))continue;
      const range=document.createRange();range.selectNodeContents(n);
      const clip=log.getBoundingClientRect();
      const bounds={top:Math.max(0,clip.top),left:Math.max(0,clip.left),bottom:Math.min(innerHeight,clip.bottom),right:Math.min(innerWidth,clip.right)};
      for(let ancestor=p;ancestor;ancestor=ancestor.parentElement){
        const style=getComputedStyle(ancestor);
        const rect=ancestor.getBoundingClientRect();
        if(style.overflowX!=='visible'){
          bounds.left=Math.max(bounds.left,rect.left+ancestor.clientLeft);
          bounds.right=Math.min(bounds.right,rect.left+ancestor.clientLeft+ancestor.clientWidth);
        }
        if(style.overflowY!=='visible'){
          bounds.top=Math.max(bounds.top,rect.top+ancestor.clientTop);
          bounds.bottom=Math.min(bounds.bottom,rect.top+ancestor.clientTop+ancestor.clientHeight);
        }
      }
      const rects=Array.from(range.getClientRects()).filter(r=>r.width>0&&r.height>0);
      if(!rects.length||!rects.every(r=>contains(bounds,r)))continue;
      const t=normalize(n.nodeValue);
      if(!t)continue;
      if(marker !== null){
        if(t.includes(marker)) return markerResult(true);
        continue;
      }
      const nextSize=chars+t.length+(text.length?1:0);
      if(nextSize>(historyMode===null ? 12000 : 4000))break;
      text.push(t);
      chars=nextSize;
    }
    if(marker !== null) return markerResult(false);
    return JSON.stringify({ok:true,conversation:expected,visible_text:text.join('\n'),scope:'visible_message_log_only'});
})'''


class Bidi:
    """Single-use, bounded, direct Firefox session; no automatic reconnect.

    Ordinary commands retain the original 16-second deadline. A trusted
    internal caller may explicitly request a longer budget (max 120s).
    """
    def __init__(self, *, budget=16):
        if type(budget) is not int or not 1 <= budget <= 120:
            raise ValueError('invalid_bidi_budget')
        self.ws = None
        self.n = 0
        self.deadline = None
        self.budget = budget
        self.used = False
        self.ended = False

    def __enter__(self):
        if self.used:
            raise RuntimeError('bidi_session_already_used')
        self.used = True
        import websocket  # Debian python3-websocket or websocket-client
        self.deadline = time.monotonic() + self.budget
        self.ws = websocket.create_connection(ENDPOINT, timeout=min(4, self.budget), suppress_origin=True)
        try:
            self.call('session.new', {'capabilities': {}})
        except Exception:
            self.close()
            raise
        return self

    def close(self):
        ws, self.ws = self.ws, None
        if ws is not None:
            try:
                ws.close(timeout=1)
            except Exception:
                pass

    def __exit__(self, *_):
        if self.ws is not None and not self.ended:
            try:
                self.call('session.end', {})
            except Exception:
                pass
        self.close()

    def call(self, method, params):
        if self.ended:
            raise RuntimeError('bidi_session_ended')
        try:
            self.set_timeout()
            self.n += 1
            self.ws.send(json.dumps({'id': self.n, 'method': method, 'params': params}))
            for _ in range(100):
                self.set_timeout()
                raw = self.ws.recv()
                if not isinstance(raw, str) or len(raw) > 4000000:
                    raise RuntimeError('invalid_bidi_response')
                r = json.loads(raw)
                if not isinstance(r, dict):
                    raise RuntimeError('invalid_bidi_response')
                if r.get('type') == 'event':
                    continue
                if r.get('id') != self.n:
                    raise RuntimeError('bidi_response_id_mismatch')
                if r.get('type') != 'success' or not isinstance(r.get('result'), dict):
                    raise RuntimeError('bidi_operation_failed')
                if method == 'session.end':
                    self.ended = True
                return r['result']
            raise RuntimeError('bidi_response_missing')
        except Exception:
            # Once a command has failed, no later commands (including cleanup
            # mutations) are issued on this connection. Never reconnect.
            self.close()
            raise

    def set_timeout(self):
        if self.ws is None or self.deadline is None:
            raise RuntimeError('bidi_session_closed')
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('bidi_deadline')
        self.ws.settimeout(min(4, remaining))


DIAGNOSE_SCRIPT = r'''(() => {
      if (location.href !== URL_VALUE || document.querySelector('input[type=password]'))
        return JSON.stringify(null);
      const elements = document.querySelectorAll('[class]');
      const pattern = /^CLASS_PATTERN$/;
      const control = /CONTROL_PATTERN/i;
      const output = new Set();
      for (let i=0; i<Math.min(elements.length,4500) && output.size<100; i++) {
        for (const token of elements[i].classList) {
          if (pattern.test(token) && control.test(token)) output.add(token);
          if (output.size===100) break;
        }
      }
      const classes=[...output].sort();
      const visible=el=>{
        if(!el || !el.isConnected || !el.getClientRects().length) return false;
        for(let p=el;p;p=p.parentElement){
          const s=getComputedStyle(p);
          if(s.display==='none'||s.visibility!=='visible'||s.contentVisibility==='hidden'||Number(s.opacity)===0||p.hidden||p.getAttribute('aria-hidden')==='true') return false;
        }
        const b=el.getBoundingClientRect();
        return b.bottom>0&&b.right>0&&b.top<innerHeight&&b.left<innerWidth;
      };
      const inputs=Array.from(document.querySelectorAll('.ConvoList .ConvoList__search .vkuiSearch__host input.vkuiSearch__nativeInput,.ConvoList .ConvoList__searchBar .vkuiSearch__host input.vkuiSearch__nativeInput')).filter(el=>visible(el)&&['text','search'].includes(el.type)&&!el.readOnly&&!el.matches(':disabled'));
      if(inputs.length!==1) return JSON.stringify(classes);
      const input=inputs[0], pane=input.closest('.ConvoList');
      if(!pane || !Array.from(pane.querySelectorAll('.ConvoList__searchHeader')).some(visible)) return JSON.stringify(classes);
      const structural=/^SEARCH_PATTERN$/;
      const safeClasses=el=>Array.from(el.classList).filter(c=>structural.test(c)&&!/\d{4,}/.test(c)).slice(0,6);
      const scopeElements=Array.from(pane.querySelectorAll('*')).slice(0,2000).filter(el=>visible(el)&&el.closest('.ConvoList')===pane&&!el.closest('.ConvoMain,.ConvoHistory__content,.ConvoMain__composer'));
      const paneClasses=new Set();
      for(const el of scopeElements) for(const c of safeClasses(el)) if(paneClasses.size<120) paneClasses.add(c);
      const shapes=new Set();
      for(const el of scopeElements){
        if(shapes.size>=40) break;
        if(!el.matches('a[href],button,[role=button],[role=option],[role=tab],[role=tabpanel],[role=listbox]')) continue;
        const chain=[];
        for(let p=el;p&&p!==pane&&chain.length<6;p=p.parentElement){
          const cs=safeClasses(p);
          if(cs.length) chain.push(cs);
        }
        if(chain.length) shapes.add(JSON.stringify(chain));
      }
      const count=selector=>Math.min(2000,scopeElements.filter(el=>el.matches(selector)).length);
      const controls=(input.getAttribute('aria-controls')||'').trim().split(/\s+/).filter(Boolean);
      return JSON.stringify({classes,search_structure:{
        aria_controls_present:controls.length>0,
        linked_listbox:controls.length===1&&scopeElements.some(el=>el.matches('[role=listbox]')&&el.id===controls[0]),
        listboxes:count('[role=listbox]'),options:count('[role=option]'),links:count('a[href]'),buttons:count('button,[role=button]'),
        pane_classes:[...paneClasses].sort(),shapes:[...shapes].map(s=>JSON.parse(s))
      }});
    })()'''


def diagnose_ui(client, context, url):
    expression = (DIAGNOSE_SCRIPT.replace('CLASS_PATTERN', UI_CLASS).replace('CONTROL_PATTERN', UI_CONTROL)
                  .replace('SEARCH_PATTERN', SEARCH_CLASS).replace('URL_VALUE', json.dumps(url)))
    raw = client.call('script.evaluate', {
        'expression': expression, 'target': {'context': context}, 'awaitPromise': False, 'resultOwnership': 'none',
    })
    value = raw.get('result', {}).get('value')
    try:
        output = json.loads(value) if raw.get('type') == 'success' and isinstance(value, str) and len(value) <= 48000 else None
    except ValueError:
        output = None
    structure = None
    if isinstance(output, dict):
        if set(output) != {'classes', 'search_structure'}:
            return {'ok': False, 'error': 'ui_diagnostic_not_verified'}
        classes, structure = output['classes'], output['search_structure']
    else:
        classes = output
    if not isinstance(classes, list) or len(classes) > 100 or not all(
        isinstance(token, str) and re.fullmatch(UI_CLASS, token) and re.search(UI_CONTROL, token, re.I)
        for token in classes
    ):
        return {'ok': False, 'error': 'ui_diagnostic_not_verified'}
    reply = {'ok': True, 'classes': classes, 'scope': 'vk_ui_classes_only'}
    if isinstance(output, dict):
        flags = ('aria_controls_present', 'linked_listbox')
        counts = ('listboxes', 'options', 'links', 'buttons')
        def valid_tokens(items, limit):
            return isinstance(items, list) and len(items) <= limit and all(
                isinstance(c, str) and re.fullmatch(SEARCH_CLASS, c) and not re.search(r'\d{4,}', c) for c in items)
        if (not isinstance(structure, dict) or set(structure) != set(flags + counts + ('pane_classes', 'shapes'))
                or not all(type(structure[k]) is bool for k in flags)
                or not all(type(structure[k]) is int and 0 <= structure[k] <= 2000 for k in counts)
                or not valid_tokens(structure['pane_classes'], 120)
                or not isinstance(structure['shapes'], list) or len(structure['shapes']) > 40
                or not all(isinstance(chain, list) and len(chain) <= 6 and all(valid_tokens(cs, 6) for cs in chain) for chain in structure['shapes'])):
            return {'ok': False, 'error': 'ui_diagnostic_not_verified'}
        reply['search_structure'] = structure
    return reply



# Owner-only, read-only structural inspection of a specific open composer.
# No navigation, text export, arbitrary evaluation, clicks or input events.
COMPOSER_INSPECT_SCRIPT = r'''((url, label, draft) => {
    const error = code => JSON.stringify({ok:false,error:code});
    if(location.href!==url) return error('dialog_url_mismatch');
    const visible = el => {
      if(!el || !el.isConnected || !el.getClientRects().length) return false;
      for(let p=el;p;p=p.parentElement){
        const s=getComputedStyle(p);
        if(p.hidden || p.getAttribute('aria-hidden')==='true' || s.display==='none' || s.visibility!=='visible' || Number(s.opacity)===0) return false;
      }
      const r=el.getBoundingClientRect();
      return r.right>0 && r.bottom>0 && r.left<innerWidth && r.top<innerHeight;
    };
    if([...document.querySelectorAll('input[type=password],input[autocomplete=one-time-code]')].some(visible)) return error('authentication_screen');
    const all = (root,sel) => [...root.querySelectorAll(sel)].filter(visible);
    const panes = all(document,'.ConvoMain');
    if(panes.length!==1) return error('conversation_not_verified');
    const pane=panes[0];
    const heads=all(pane,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
    if(heads.length!==1 || heads[0].innerText.trim().replace(/\s+/g,' ')!==label) return error('conversation_not_verified');
    const comps=all(pane,'.ConvoMain__composerWrapper .ConvoMain__composer');
    if(comps.length!==1) return error('composer_not_verified');
    const composer=comps[0];
    const editors=all(composer,'textarea,[contenteditable]').filter(el=>el instanceof HTMLTextAreaElement || (el.isContentEditable && !el.parentElement?.isContentEditable));
    if(editors.length!==1) return error('composer_not_verified');
    const editor=editors[0];
    if(editor.matches(':disabled,[aria-disabled=true]') || editor.readOnly) return error('composer_not_verified');
    const text=editor instanceof HTMLTextAreaElement ? editor.value : editor.innerText;
    if(text!==draft) return error('test_draft_not_verified');
    const safe = el => [...el.classList].filter(c=>/^(?:Convo|vkui|Messenger|Send)[A-Za-z0-9_-]{1,80}$/.test(c)&&! /\d{4,}/.test(c)).slice(0,8);
    const labelMatch=el=>['отправить','отправить сообщение','send','send message'].includes((el.getAttribute('aria-label')||el.getAttribute('title')||'').trim().toLowerCase());
    const sendClass=el=>safe(el).some(c=>/send/i.test(c));
    const controls=all(composer,'button,[role=button],input[type=submit]').filter(el=>!editor.contains(el));
    const candidates=controls.filter(el=>labelMatch(el)||sendClass(el)||all(el,'[class]').some(sendClass));
    if(candidates.length!==1) return error('send_control_not_verified');
    const button=candidates[0];
    const icons=all(button,'[class]').filter(sendClass).flatMap(safe);
    return JSON.stringify({ok:true,scope:'owner_composer_structure_only',editor:editor instanceof HTMLTextAreaElement?'textarea':'contenteditable',button:{tag:button.tagName.toLowerCase(),role_button:button.getAttribute('role')==='button',label_matches:labelMatch(button),enabled:!button.matches(':disabled,[aria-disabled=true]'),classes:safe(button),icon_classes:[...new Set(icons)].slice(0,16)}});
})'''


def inspect_send_button(client, request):
    fail = lambda code: {'ok':False,'error':code}
    if not isinstance(request,dict) or set(request)!={'action','conversation','dialog_url','text'}:
        return fail('invalid_request_fields')
    url,label,draft = (request[k] for k in ('dialog_url','conversation','text'))
    if (not isinstance(url,str) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com|www\.vk\.com)/im/convo/[0-9]{1,20}(?:\?entrypoint=(?:list_all|popular_suggestions))?',url)
        or not isinstance(label,str) or not 1<=len(label)<=200 or not label.strip() or any(ord(c)<32 for c in label)
        or not isinstance(draft,str) or not re.fullmatch(r'TRC VK TEST [0-9]{3,12}',draft)):
        return fail('invalid_inspect_request')
    contexts=client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
    matches=[c for c in contexts if messenger_url(c.get('url',''))]
    if len(matches)!=1: return fail('one_messenger_tab_required')
    if matches[0].get('url')!=url: return fail('dialog_url_mismatch')
    expression=f'({COMPOSER_INSPECT_SCRIPT})({json.dumps(url)}, {json.dumps(label)}, {json.dumps(draft)})'
    result=client.call('script.evaluate',{'expression':expression,'target':{'context':matches[0]['context']},'awaitPromise':False,'resultOwnership':'none'})
    try:
        raw=result.get('result',{}).get('value')
        data=json.loads(raw) if result.get('type')=='success' and isinstance(raw,str) and len(raw)<=6000 else None
    except (ValueError,TypeError): return fail('invalid_ui_result')
    if not isinstance(data,dict): return fail('invalid_ui_result')
    if data.get('ok') is False:
        return fail(data['error']) if set(data)=={'ok','error'} and data['error'] in ('dialog_url_mismatch','authentication_screen','conversation_not_verified','composer_not_verified','test_draft_not_verified','send_control_not_verified') else fail('invalid_ui_result')
    if set(data)!={'ok','scope','editor','button'} or data.get('ok') is not True or data.get('scope')!='owner_composer_structure_only' or data.get('editor') not in ('textarea','contenteditable'):
        return fail('invalid_ui_result')
    b=data['button']
    def tokens(values,limit):
        return isinstance(values,list) and len(values)<=limit and all(isinstance(c,str) and re.fullmatch(r'(?:Convo|vkui|Messenger|Send)[A-Za-z0-9_-]{1,80}',c) and not re.search(r'\d{4,}',c) for c in values)
    if (not isinstance(b,dict) or set(b)!={'tag','role_button','label_matches','enabled','classes','icon_classes'}
        or b['tag'] not in ('button','div','span','input','a') or not all(type(b[k]) is bool for k in ('role_button','label_matches','enabled'))
        or not tokens(b['classes'],8) or not tokens(b['icon_classes'],16)):
        return fail('invalid_ui_result')
    return data


# Owner-local inspection of a manually sent, explicitly named test marker.
# Structural metadata only. Does NOT establish a delivery receipt or mutate VK.
RECEIPT_INSPECT_SCRIPT = r'''((url, label, marker) => {
    const fail=error=>JSON.stringify({ok:false,error});
    if(location.href!==url) return fail('dialog_url_mismatch');
    const visible=el=>{
      if(!el || !el.isConnected || !el.getClientRects().length) return false;
      let r=el.getBoundingClientRect(), l=Math.max(0,r.left), t=Math.max(0,r.top),
          right=Math.min(innerWidth,r.right), bottom=Math.min(innerHeight,r.bottom);
      for(let p=el;p;p=p.parentElement){
        const s=getComputedStyle(p), b=p.getBoundingClientRect();
        if(p.hidden||p.getAttribute('aria-hidden')==='true'||s.display==='none'||s.visibility!=='visible'||Number(s.opacity)===0) return false;
        if(p!==el && s.overflowX!=='visible'){l=Math.max(l,b.left+p.clientLeft);right=Math.min(right,b.left+p.clientLeft+p.clientWidth);}
        if(p!==el && s.overflowY!=='visible'){t=Math.max(t,b.top+p.clientTop);bottom=Math.min(bottom,b.top+p.clientTop+p.clientHeight);}
      }
      return right>l && bottom>t;
    };
    const all=(root,sel)=>[...root.querySelectorAll(sel)].filter(visible);
    if(all(document,'input[type=password],input[autocomplete=one-time-code]').length) return fail('authentication_screen');
    const panes=all(document,'.ConvoMain');
    if(panes.length!==1) return fail('conversation_not_verified');
    const main=panes[0];
    const heads=all(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
    if(heads.length!==1 || heads[0].innerText.trim()!==label) return fail('conversation_not_verified');
    const logs=all(main,'.ConvoHistory__content .ConvoHistory__flow');
    if(logs.length!==1) return fail('message_region_not_verified');
    const comps=all(main,'.ConvoMain__composerWrapper .ConvoMain__composer');
    if(comps.length!==1) return fail('composer_not_verified');
    const editors=all(comps[0],'textarea,[contenteditable]').filter(el=>el instanceof HTMLTextAreaElement||(el.isContentEditable&&!el.parentElement?.isContentEditable));
    if(editors.length!==1) return fail('composer_not_verified');
    const editor=editors[0], text=editor instanceof HTMLTextAreaElement?editor.value:editor.innerText;
    if(text.trim()!=='') return fail('composer_not_empty');
    const log=logs[0], walker=document.createTreeWalker(log,NodeFilter.SHOW_TEXT), matches=[];
    let seen=0;
    for(let n=walker.nextNode();n;n=walker.nextNode()){
      if(++seen>5000) return fail('message_scan_limit');
      if(n.nodeValue!==marker) continue;
      const p=n.parentElement;
      if(!visible(p)||p.closest('input,textarea,[contenteditable],button,script,style')) continue;
      const row=p.closest('.ConvoMessageWithoutBubble'), wrap=row?.closest('.ConvoHistory__messageWrapper');
      if(!row||!wrap||!log.contains(wrap)||row.closest('.ConvoMain')!==main||!visible(row)) continue;
      matches.push({row,wrap});
    }
    if(matches.length!==1) return fail('test_marker_not_unique');
    const {row,wrap}=matches[0];
    const block=wrap.closest('.ConvoHistory__messageBlock');
    if(!block||!log.contains(block)) return fail('message_region_not_verified');
    const safe=c=>/^(?:Convo|vkuiIcon--|Messenger)[A-Za-z0-9_-]{1,80}$/.test(c)&&!/\d{4,}/.test(c);
    const classes=el=>[...el.classList].filter(safe).slice(0,12);
    const status=new Set(), identifiers=new Set();
    const attrNames=['id','data-id','data-message-id','data-msg-id','data-mid','data-conversation-message-id','data-cmid','data-item-id'];
    // Inspect only the matched message wrapper, never siblings or message text output.
    const elements=[row,wrap,block,...all(wrap,'[class]')];
    if(elements.length>600) return fail('message_structure_too_large');
    for(const el of elements){
      if(el===row||el===wrap||el===block) for(const a of attrNames) if(el.hasAttribute(a)) identifiers.add(a);
      if(el===block) continue;
      for(const c of classes(el)) if(/status|sent|read|check|outgoing|outStatus|time|date|delivery|pending|error|fail/i.test(c)) status.add(c);
    }
    return JSON.stringify({ok:true,scope:'owner_test_message_structure_only',marker_unique:true,composer_empty:true,
       row_classes:classes(row),wrapper_classes:classes(wrap),block_classes:classes(block),
       status_classes:[...status].sort().slice(0,32),identifier_attributes:[...identifiers].sort()});
})'''


def inspect_sent_marker(client, request):
    fail=lambda code:{'ok':False,'error':code}
    if not isinstance(request,dict) or set(request)!={'action','conversation','dialog_url','text'}:
        return fail('invalid_request_fields')
    url,label,marker=(request[k] for k in ('dialog_url','conversation','text'))
    if (not isinstance(url,str) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com|www\.vk\.com)/im/convo/[0-9]{1,20}(?:\?entrypoint=(?:list_all|popular_suggestions))?',url)
        or label not in ('Избранное','Saved Messages') or not isinstance(marker,str) or not re.fullmatch(r'TRC VK TEST [0-9]{3,12}',marker)):
        return fail('invalid_inspect_request')
    contexts=client.call('browsingContext.getTree',{'maxDepth':0}).get('contexts',[])
    matches=[c for c in contexts if messenger_url(c.get('url',''))]
    if len(matches)!=1: return fail('one_messenger_tab_required')
    if matches[0].get('url')!=url: return fail('dialog_url_mismatch')
    expression=f'({RECEIPT_INSPECT_SCRIPT})({json.dumps(url)}, {json.dumps(label)}, {json.dumps(marker)})'
    raw=client.call('script.evaluate',{'expression':expression,'target':{'context':matches[0]['context']},'awaitPromise':False,'resultOwnership':'none'})
    try:
        value=raw.get('result',{}).get('value')
        data=json.loads(value) if raw.get('type')=='success' and isinstance(value,str) and len(value)<=12000 else None
    except (ValueError,TypeError): return fail('invalid_ui_result')
    if not isinstance(data,dict): return fail('invalid_ui_result')
    if data.get('ok') is False:
        return data if set(data)=={'ok','error'} and data['error'] in ('dialog_url_mismatch','authentication_screen','conversation_not_verified','message_region_not_verified','composer_not_verified','composer_not_empty','message_scan_limit','test_marker_not_unique','message_structure_too_large') else fail('invalid_ui_result')
    fields={'ok','scope','marker_unique','composer_empty','row_classes','wrapper_classes','block_classes','status_classes','identifier_attributes'}
    if set(data)!=fields or data.get('ok') is not True or data.get('scope')!='owner_test_message_structure_only' or data.get('marker_unique') is not True or data.get('composer_empty') is not True:
        return fail('invalid_ui_result')
    for k,limit in [('row_classes',12),('wrapper_classes',12),('block_classes',12),('status_classes',32)]:
        a=data[k]
        if not isinstance(a,list) or len(a)>limit or not all(isinstance(c,str) and re.fullmatch(r'(?:Convo|vkuiIcon--|Messenger)[A-Za-z0-9_-]{1,80}',c) and not re.search(r'\d{4,}',c) for c in a): return fail('invalid_ui_result')
    a=data['identifier_attributes']
    if not isinstance(a,list) or len(a)>8 or not all(c in ('id','data-id','data-message-id','data-msg-id','data-mid','data-conversation-message-id','data-cmid','data-item-id') for c in a): return fail('invalid_ui_result')
    return data


def execute(client, request, *, expected_url=None, marker=None, history_pages=None, open_dialog=False):
    if not isinstance(request, dict):
        return {'ok': False, 'error': 'invalid_request'}
    action = request.get('action')
    if action not in ('status', 'diagnose_ui', 'read_visible_dialog', 'inspect_dialog', 'prepare_vk_search',
                      'current_dialog', 'read_vk_search_results', 'read_vk_search_candidates', 'prepare_draft', 'list_visible_dialogs'):
        return {'ok': False, 'error': 'unsupported_action'}
    allowed = {'action'}
    if action in ('read_visible_dialog', 'inspect_dialog', 'prepare_draft'):
        allowed.add('conversation')
    if action in ('prepare_vk_search', 'read_vk_search_results', 'read_vk_search_candidates'):
        allowed.add('query')
    if action == 'prepare_draft':
        allowed.add('text')
    if set(request) != allowed:
        return {'ok': False, 'error': 'invalid_request_fields'}
    label = None
    query = None
    if action in ('read_visible_dialog', 'inspect_dialog', 'prepare_draft'):
        label = request.get('conversation')
        if not isinstance(label, str) or not label.strip() or len(label) > 200 or any(ord(c) < 32 for c in label):
            return {'ok': False, 'error': 'conversation_required'}
        label = ' '.join(label.split())
    if action in ('inspect_dialog', 'prepare_draft') and (expected_url is None or marker is not None):
        return {'ok': False, 'error': 'invalid_inspect_request'}
    if action == 'prepare_draft':
        query = request['text']
        if not isinstance(query, str) or not query.strip() or len(query) > 1000 or any(ord(c) < 32 for c in query):
            return {'ok': False, 'error': 'invalid_draft'}
    if action in ('prepare_vk_search', 'read_vk_search_results', 'read_vk_search_candidates'):
        query = request['query']
        if not isinstance(query, str) or not query.strip() or len(query) > 200 or any(ord(c) < 32 for c in query):
            return {'ok': False, 'error': 'invalid_query'}
        query = query.strip()
    if open_dialog and (action != 'read_visible_dialog' or not openable_url(expected_url)
                        or marker is not None or history_pages is not None):
        return {'ok': False, 'error': 'invalid_open_request'}
    if history_pages is not None and (
        action != 'read_visible_dialog' or expected_url is None or marker is not None
        or type(history_pages) is not int or not 1 <= history_pages <= 4
    ):
        return {'ok': False, 'error': 'invalid_history_request'}
    contexts = client.call('browsingContext.getTree', {'maxDepth': 0}).get('contexts', [])
    # Firefox can restore the exact legacy inbox. Count it for ambiguity,
    # but never use it as a dialog, navigation target or send context.
    legacy_inbox = 'https://vk.ru/al_im.php'
    matches = [c for c in contexts if messenger_url(c.get('url', '')) or c.get('url') == legacy_inbox]
    if action == 'status':
        return {'ok': True, 'messenger_tabs': len(matches), 'login_verified': False, 'mode': 'read_only'}
    if len(matches) != 1:
        return {'ok': False, 'error': 'one_messenger_tab_required'}
    legacy = matches[0]['url'] == legacy_inbox
    if legacy and action not in ('prepare_vk_search', 'read_vk_search_candidates', 'read_vk_search_results'):
        return {'ok': False, 'error': 'dialog_url_not_verified'}
    context = matches[0]['context']
    if action == 'diagnose_ui':
        return diagnose_ui(client, context, matches[0]['url'])
    if action == 'list_visible_dialogs':
        expected_url = matches[0]['url']
    if action in ('prepare_vk_search', 'read_vk_search_results', 'read_vk_search_candidates'):
        expected_url = matches[0]['url']
    if action == 'current_dialog':
        expected_url = matches[0]['url']
        if not openable_url(expected_url):
            return {'ok': False, 'error': 'dialog_url_not_verified'}
    if open_dialog and matches[0]['url'] != expected_url:
        navigation = client.call('browsingContext.navigate', {
            'context': context, 'url': expected_url, 'wait': 'interactive',
        })
        if navigation.get('url') != expected_url:
            return {'ok': False, 'error': 'dialog_url_mismatch'}
    elif expected_url is not None and matches[0]['url'] != expected_url:
        return {'ok': False, 'error': 'dialog_url_mismatch'}
    # Evaluate only on official messenger URL. Guard also inside the expression
    # against a navigation race between getTree and evaluate.
    guard = "location.protocol==='https:' && " + json.dumps(sorted(VK_HOSTS)) + ".includes(location.hostname) && (location.port===''||location.port==='443') && (location.pathname.replace(/\\/$/,'')==='/im'||location.pathname.startsWith('/im/')||(location.hostname==='web.vk.me'&&location.pathname==='/'))"
    if legacy:
        guard = "location.href === " + json.dumps(legacy_inbox)
    def evaluate(mode=None):
        expression = (f"({guard}) ? ({READ_SCRIPT})({json.dumps(label)}, {json.dumps(marker)}, {json.dumps(mode)}, {json.dumps(query)})"
                      " : JSON.stringify({ok:false,error:'not_messenger'})")
        if expected_url is not None:
            expression = (f"location.href === {json.dumps(expected_url)} ? ({expression})"
                          " : JSON.stringify({ok:false,error:'dialog_url_mismatch'})")
        result = client.call('script.evaluate', {'expression': expression, 'target': {'context': context}, 'awaitPromise': False, 'resultOwnership': 'none'})
        return decode_read_result(result, label, marker=marker, expected_url=expected_url, mode=mode)

    if action == 'list_visible_dialogs':
        return evaluate('visible_dialogs')
    if action == 'inspect_dialog':
        return evaluate('inspect')
    if action == 'current_dialog':
        return evaluate('current')
    if action == 'prepare_draft':
        return evaluate('prepare_draft')
    if action == 'read_vk_search_candidates':
        return evaluate('search_candidates')
    if action == 'read_vk_search_results':
        return evaluate('search_results')
    if action == 'prepare_vk_search':
        result = evaluate('search')
        if not result['ok']:
            return result
        time.sleep(0.5)
        return evaluate('search_state')

    if open_dialog:
        for attempt in range(5):
            result = evaluate('identity')
            if result.get('error') not in ('message_region_not_verified', 'conversation_not_verified'):
                return result
            if attempt < 4:
                time.sleep(0.45)
        return result

    if history_pages is None:
        return evaluate()

    pages = []
    stop = 'page_limit'
    for index in range(history_pages):
        if index:
            moved = evaluate('older')
            if not moved['ok']:
                return moved
            if moved['scroll_result'] != 'moved':
                stop = moved['scroll_result']
                break
            time.sleep(0.35)
        page = evaluate('page')
        if not page['ok']:
            return page
        pages.append(page['visible_text'])
    return {'ok': True, 'conversation': label, 'pages': pages,
            'scope': 'scrolled_visible_message_log_only', 'stop_reason': stop}


def decode_read_result(result, label, *, marker, expected_url, mode):
    if result.get('type') != 'success' or result.get('result', {}).get('type') != 'string':
        return {'ok': False, 'error': 'invalid_ui_result'}
    raw = result['result']['value']
    if not isinstance(raw, str) or len(raw) > 80000:
        return {'ok': False, 'error': 'invalid_ui_result'}
    try:
        output = json.loads(raw)
    except (ValueError, TypeError):
        return {'ok': False, 'error': 'invalid_ui_result'}
    if not isinstance(output, dict):
        return {'ok': False, 'error': 'invalid_ui_result'}
    if output.get('ok') is not True:
        error = output.get('error')
        if output.get('ok') is False and error in (
            'authentication_screen', 'message_region_not_verified',
            'conversation_not_verified', 'not_messenger', 'dialog_url_mismatch', 'message_scan_limit',
            'search_field_not_verified', 'search_query_not_verified', 'search_results_not_verified',
            'composer_not_verified', 'composing_draft_exists', 'draft_outcome_unverified',
            'dialog_list_not_verified', 'dialog_list_search_active',
        ):
            result = {'ok': False, 'error': error}
            if error in ('message_region_not_verified', 'conversation_not_verified') and marker is not None and expected_url is not None:
                structure = output.get('structure')
                if isinstance(structure, list) and len(structure) <= 2 and all(
                    isinstance(chain, list) and len(chain) <= 12 and all(
                        isinstance(classes, list) and len(classes) <= 5 and all(
                            isinstance(c, str) and re.fullmatch(r'(?:Convo|vkui)[A-Za-z0-9_-]{1,80}', c) for c in classes
                        ) for classes in chain
                    ) for chain in structure
                ):
                    result['structure'] = structure
            return result
        return {'ok': False, 'error': 'invalid_ui_result'}
    if mode == 'visible_dialogs':
        rows = output.get('dialogs')
        if (set(output) != {'ok', 'scope', 'dialogs', 'complete'}
                or output.get('scope') not in ('visible_dialog_links_only', 'visible_dialog_row_candidates_only')
                or output.get('complete') is not False
                or not isinstance(rows, list) or not 1 <= len(rows) <= 25):
            return {'ok': False, 'error': 'invalid_ui_result'}
        seen = set()
        candidate_mode = output['scope'] == 'visible_dialog_row_candidates_only'
        for row in rows:
            if not isinstance(row, dict) or set(row) != {'conversation', 'dialog_url', 'unread', 'unread_count'}:
                return {'ok': False, 'error': 'invalid_ui_result'}
            name, url, unread, count = (row[k] for k in ('conversation', 'dialog_url', 'unread', 'unread_count'))
            if (not isinstance(name, str) or not name.strip() or len(name) > 200
                    or any(ord(c)<32 for c in name)
                    or (candidate_mode and url is not None)
                    or (not candidate_mode and (not openable_url(url) or urlparse(url).netloc != urlparse(expected_url).netloc or url in seen))
                    or unread not in ('visible', 'ambiguous', 'not_observed')
                    or (unread == 'visible' and (type(count) is not int or not 1 <= count <= 999999))
                    or (unread != 'visible' and count is not None)):
                return {'ok': False, 'error': 'invalid_ui_result'}
            if not candidate_mode:
                seen.add(url)
        return output
    if mode in ('search', 'search_state'):
        if (set(output) == {'ok', 'scope', 'query_set'} and output.get('scope') == 'vk_search_field_only'
                and output.get('query_set') is True):
            return output
        return {'ok': False, 'error': 'search_query_not_verified'}
    if mode == 'search_candidates':
        candidates = output.get('candidates')
        if (set(output) != {'ok', 'scope', 'candidates'} or output.get('scope') != 'visible_vk_local_search_candidates'
                or not isinstance(candidates, list) or not 1 <= len(candidates) <= 25):
            return {'ok': False, 'error': 'invalid_ui_result'}
        for item in candidates:
            if not isinstance(item, dict) or set(item) != {'conversation'}:
                return {'ok': False, 'error': 'invalid_ui_result'}
            name = item['conversation']
            if not isinstance(name, str) or not name.strip() or len(name)>200 or any(ord(c)<32 for c in name):
                return {'ok': False, 'error': 'invalid_ui_result'}
        return output
    if mode == 'search_results':
        matches = output.get('matches')
        if (set(output) != {'ok', 'scope', 'matches'} or output.get('scope') != 'visible_vk_search_dialog_links'
                or not isinstance(matches, list) or len(matches) > 25):
            return {'ok': False, 'error': 'invalid_ui_result'}
        verified = []
        seen = set()
        for item in matches:
            if not isinstance(item, dict) or set(item) != {'conversation', 'dialog_url'}:
                return {'ok': False, 'error': 'invalid_ui_result'}
            name, url = item['conversation'], item['dialog_url']
            if (not isinstance(name, str) or not name or len(name)>200 or any(ord(c)<32 for c in name)
                    or not isinstance(url, str) or not openable_url(url)):
                continue
            if (name, url) not in seen:
                seen.add((name, url))
                verified.append(item)
        if not verified:
            return {'ok': False, 'error': 'search_results_not_verified'}
        return {'ok': True, 'scope': output['scope'], 'matches': verified}
    if mode == 'current':
        name = output.get('conversation')
        if (set(output) != {'ok', 'scope', 'conversation'} or output.get('scope') != 'verified_dialog_identity'
                or not isinstance(name, str) or not name or len(name)>200 or any(ord(c)<32 for c in name)
                or not openable_url(expected_url)):
            return {'ok': False, 'error': 'invalid_ui_result'}
        return {'ok': True, 'conversation': name, 'dialog_url': expected_url, 'scope': output['scope']}
    if mode == 'prepare_draft':
        if (set(output) != {'ok', 'scope', 'conversation', 'draft'} or output.get('scope') != 'vk_draft_only'
                or output.get('conversation') != label or output.get('draft') not in ('prepared', 'already_prepared')):
            return {'ok': False, 'error': 'invalid_ui_result'}
        return output
    if mode == 'inspect':
        unread = output.get('unread')
        count = output.get('unread_count')
        media = output.get('media_groups')
        if not (
            set(output) == {'ok', 'conversation', 'scope', 'unread', 'unread_count', 'composer', 'media_groups'}
            and output.get('conversation') == label and output.get('scope') == 'verified_dialog_ui_only'
            and unread in ('visible', 'ambiguous', 'not_observed')
            and (count is None or (unread == 'visible' and type(count) is int and 1 <= count <= 999999))
            and output.get('composer') in ('not_verified', 'disabled', 'empty', 'has_draft')
            and type(media) is int and 0 <= media <= 10000
        ):
            return {'ok': False, 'error': 'invalid_ui_result'}
        return output
    scope = 'visible_message_log_only'
    if output.get('conversation') != label or output.get('scope') != scope:
        return {'ok': False, 'error': 'invalid_ui_result'}
    if mode == 'identity':
        if set(output) != {'ok', 'conversation', 'scope'}:
            return {'ok': False, 'error': 'invalid_ui_result'}
        return {'ok': True, 'conversation': label, 'scope': 'verified_dialog_identity'}
    if mode == 'older':
        scroll_result = output.get('scroll_result')
        if scroll_result not in ('moved', 'no_older_viewport', 'scroll_container_not_verified'):
            return {'ok': False, 'error': 'invalid_ui_result'}
        return {'ok': True, 'scroll_result': scroll_result}
    if marker is not None:
        present = output.get('marker_present')
        if type(present) is not bool or set(output) != {'ok', 'conversation', 'marker_present', 'scope'}:
            return {'ok': False, 'error': 'invalid_ui_result'}
        return {'ok': True, 'conversation': label, 'marker_present': present, 'scope': scope}
    value = output.get('visible_text')
    if not isinstance(value, str) or len(value) > (12000 if mode is None else 4000):
        return {'ok': False, 'error': 'invalid_ui_result'}
    return {'ok': True, 'conversation': label, 'visible_text': value, 'scope': scope}
