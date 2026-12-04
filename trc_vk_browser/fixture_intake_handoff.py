"""Internal-only exact document handoff to a loopback recovery worker.

No HTTP/bridge action, no live VK selection, no arbitrary filesystem path.
One prepared receipt is consumed before start. A failed or ambiguous start
is not automatically replayed; the user must inspect its status.
"""
import re
from urllib.parse import urlsplit
from document_recovery import FixtureRequest
from document_intake import DocumentIntake
from recovery_job import RecoveryJob
from attachment_stage import MAX_BYTES,valid_name

FIELDS=frozenset(('receipt','operation_id','dialog_url','conversation','filename','size','sha256','confirmed'))
def failure(error):
    return dict(ok=False,error=error,send_authorized=False,vk_upload_authorized=False,automatic_replay_allowed=False)

def start_fixture_intake(intake,job,request,fixture_url):
    if not isinstance(intake,DocumentIntake) or not isinstance(job,RecoveryJob):return failure('fixture_components_required')
    if not isinstance(request,dict) or set(request)!=FIELDS or request.get('confirmed') is not True:return failure('explicit_confirmation_required')
    if not isinstance(fixture_url,str) or not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/im/convo/[0-9]{1,20}',fixture_url):return failure('fixture_origin_required')
    try:
        url=urlsplit(fixture_url)
        if not 1<=url.port<=65535:return failure('fixture_origin_required')
        req=FixtureRequest(request['operation_id'],request['dialog_url'],request['conversation'])
        req.validate()
        if req.target!='https://vk.ru'+url.path:return failure('fixture_origin_required')
        name=valid_name(request['filename'])
        size=request['size'];digest=request['sha256']
        if not name.endswith(('.txt','.pdf')) or type(size) is not int or not 0<size<=MAX_BYTES or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest):return failure('invalid_document')
    except (TypeError,ValueError):return failure('invalid_request')
    data=intake.consume_for_fixture(request['receipt'],target=req.target,conversation=req.conversation,filename=name,size=size,sha256=digest,authorized=True)
    if data is None:return failure('receipt_unavailable')
    try:
        result=job.start(req,name,data,fixture_url,authorized=True)
        if not isinstance(result,dict) or result.get('ok') is not True or result.get('operation_id')!=req.operation_id or result.get('send_authorized') is not False or result.get('automatic_replay_allowed') is not False:return failure('start_not_confirmed')
        return dict(ok=True,scope='fixture_intake_handoff_only',operation_id=req.operation_id,state=result['state'],send_authorized=False,vk_upload_authorized=False,automatic_replay_allowed=False)
    except Exception:return failure('start_not_confirmed')
