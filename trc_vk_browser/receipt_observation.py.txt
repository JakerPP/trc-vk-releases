"""Receipt evidence for the owner-selected test. Offline candidate, no live calls.
A visible new row and status container are NOT proof of server delivery.
Do not enable live submission on the strength of this module alone.
"""
from dataclasses import dataclass
import re
from vk_send_guard import Intent, Journal, SendBlocked

# The DOM class names are from IMG_6147, not synthetic receipt attributes.
# The precise placement/value of id and status semantics are still unknown.
OBSERVE_SCRIPT = r'''(p) => {
  const fail=error=>({ok:false,error});
  if(location.href!=='about:blank'||document.body.dataset.trcReceiptFixture!=='receipt-observation-v1')return fail('fixture_only');
  const visible=e=>!!(e&&e.isConnected&&e.getClientRects().length&&e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&!e.closest('[hidden],[inert],[aria-hidden=true]'));
  const all=(root,sel)=>[...root.querySelectorAll(sel)].filter(visible);
  const one=(root,sel)=>{const a=all(root,sel);return a.length===1?a[0]:null;};
  const main=one(document,'.ConvoMain');
  if(!main||document.querySelector('input[type=password],input[autocomplete=one-time-code]'))return fail('dialog_not_verified');
  const title=one(main,'.ConvoHeader .ConvoHeader__title .ConvoTitle__author');
  const log=one(main,'.ConvoHistory__content .ConvoHistory__flow');
  const composer=one(main,'.ConvoMain__composerWrapper .ConvoMain__composer');
  const editor=composer&&one(composer,'[contenteditable]');
  if(!title||title.innerText!==p.conversation||main.dataset.fixtureDialog!==p.url||!log||!editor||!editor.isContentEditable)return fail('dialog_not_verified');
  if(editor.innerText!==p.expected_composer)return fail('composer_not_verified');
  const wrappers=[...log.querySelectorAll('.ConvoHistory__messageWrapper')];
  if(!wrappers.length||wrappers.length>500)return fail('message_region_not_verified');
  const ids=new Set(), matches=[];
  for(const wrap of wrappers){
    if(wrap.parentElement.closest('.ConvoHistory__messageWrapper'))return fail('nested_wrapper');
    const rows=[...wrap.querySelectorAll('.ConvoMessageWithoutBubble')];
    if(rows.length!==1)return fail('message_structure_not_verified');
    const row=rows[0], block=wrap.closest('.ConvoHistory__messageBlock');
    if(!block||!log.contains(block)||block.querySelectorAll('.ConvoHistory__messageWrapper').length!==1)return fail('message_structure_not_verified');
    const carriers=[row,wrap,block].filter(e=>e.hasAttribute('id'));
    if(carriers.length!==1)return fail('identifier_not_verified');
    const id=carriers[0].id;
    if(!/^[A-Za-z0-9_-]{1,128}$/.test(id)||ids.has(id))return fail('identifier_not_verified');
    ids.add(id);
    const walk=document.createTreeWalker(row,NodeFilter.SHOW_TEXT); let exact=0, nodes=0;
    for(let n=walk.nextNode();n;n=walk.nextNode()){
      if(++nodes>1000)return fail('message_scan_limit');
      if(n.nodeValue===p.marker&&!n.parentElement.closest('button,input,textarea,[contenteditable],script,style')){if(!visible(n.parentElement))return fail('marker_not_verified');exact++;}
    }
    if(exact){
      if(exact!==1||!visible(row))return fail('marker_not_verified');
      const icons=all(wrap,'.ConvoMessageInfoWithoutBubbles__statusIcon');
      matches.push({id,status_container:icons.length===1});
    }
  }
  return {ok:true,ids:[...ids].sort(),matches};
}'''

@dataclass(frozen=True)
class Observation:
    history_observed: bool
    delivery_confirmed: bool = False
    reason: str = 'history_not_verified'


def decode(raw):
    if not isinstance(raw,dict) or set(raw)!={'ok','ids','matches'} or raw['ok'] is not True:
        raise SendBlocked('observation_not_verified')
    ids, matches=raw['ids'],raw['matches']
    def valid_id(v):return isinstance(v,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,128}',v) is not None
    if not isinstance(ids,list) or not 1<=len(ids)<=500 or not all(valid_id(v) for v in ids) or len(set(ids))!=len(ids):
        raise SendBlocked('identifier_not_verified')
    if not isinstance(matches,list) or len(matches)>1:
        raise SendBlocked('marker_not_unique')
    for m in matches:
        if not isinstance(m,dict) or set(m)!={'id','status_container'} or not valid_id(m['id']) or m['id'] not in ids or type(m['status_container']) is not bool:
            raise SendBlocked('observation_not_verified')
    return frozenset(ids),matches


def compare(before, after):
    """Conservative comparison of two validated snapshots. Does not prove delivery."""
    try:
        old,pre=decode(before);new,post=decode(after)
        if pre:return Observation(False,reason='marker_already_present')
        if not old.issubset(new):return Observation(False,reason='history_changed')
        if len(post)!=1 or new-old!={post[0]['id']}:return Observation(False,reason='new_message_not_unique')
        if not post[0]['status_container']:return Observation(False,reason='status_container_missing')
        return Observation(True,reason='new_history_item_status_meaning_unverified')
    except SendBlocked:
        return Observation(False,reason='observation_not_verified')


class OfflineObservationAdapter:
    def __init__(self,page,intent): self.page=page; self.intent=intent
    def capture(self,expected_composer):
        if self.page.url!='about:blank':raise SendBlocked('fixture_only')
        i=self.intent
        return self.page.evaluate(OBSERVE_SCRIPT,dict(conversation=i.conversation,url=i.dialog_url,marker=i.text,expected_composer=expected_composer))


def record_observation(journal:Journal,intent:Intent,observation:Observation):
    """Record history evidence without unlocking an uncertain or attempted send.
    No new browser action or approval is possible through this function.
    """
    if type(observation) is not Observation or observation.delivery_confirmed is not False or type(observation.history_observed) is not bool or observation.reason not in ('history_not_verified','marker_already_present','history_changed','new_message_not_unique','status_container_missing','new_history_item_status_meaning_unverified','observation_not_verified'):
        raise SendBlocked('invalid_observation')
    with journal.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT fingerprint,state FROM operations WHERE id=?',(intent.operation_id,)).fetchone()
        if row is None or row[0]!=intent.fingerprint or row[1] not in ('attempting','uncertain'):
            raise SendBlocked('operation_not_awaiting_review')
        c.execute('''CREATE TABLE IF NOT EXISTS observations (
          operation_id TEXT PRIMARY KEY, history_observed INTEGER NOT NULL CHECK(history_observed IN (0,1)),
          reason TEXT NOT NULL)''')
        existing=c.execute('SELECT history_observed,reason FROM observations WHERE operation_id=?',(intent.operation_id,)).fetchone()
        values=(int(observation.history_observed),observation.reason)
        if existing is not None and existing!=values:raise SendBlocked('observation_conflict_requires_manual_review')
        if existing is None:c.execute('INSERT INTO observations VALUES (?,?,?)',(intent.operation_id,*values))
        c.execute("UPDATE operations SET state='uncertain' WHERE id=? AND state='attempting'",(intent.operation_id,))
    return {'state':'uncertain','history_observed':observation.history_observed,'delivery_confirmed':False,'automatic_retry_allowed':False,'reason':observation.reason}


class IntegratedOfflineAdapter:
    """Wrap the existing offline submit fixture. Never returns a positive receipt
    on the basis of an observed VK status container alone.
    """
    def __init__(self,page,intent):
        from fixture_adapter import FixtureAdapter
        self.sender=FixtureAdapter(page,intent)
        self.reader=OfflineObservationAdapter(page,intent)
        self.observation=Observation(False)
        self.before=None
    def snapshot(self): return self.sender.snapshot()
    def prepare_exact_draft(self,intent,expected):
        self.sender.prepare_exact_draft(intent,expected)
    def submit_once(self,intent,expected):
        self.before=self.reader.capture(intent.text)
        _,matches=decode(self.before)
        if matches:raise SendBlocked('marker_already_present')
        self.sender.submit_once(intent,expected)
    def observe_receipt(self,intent,prior_ids):
        if self.before is not None:
            self.observation=compare(self.before,self.reader.capture(''))
        # This is an observation, NOT a verified receipt. The original guard
        # must persist uncertainty rather than mark a send confirmed.
        return None

def run_offline_integration(journal,intent,adapter,*,enabled=False):
    from vk_send_guard import send_approved
    if type(adapter) is not IntegratedOfflineAdapter:raise SendBlocked('fixture_only')
    result=send_approved(journal,intent,adapter,enabled=enabled)
    if result['state']!='uncertain':raise SendBlocked('unexpected_terminal_state')
    return result | record_observation(journal,intent,adapter.observation)
