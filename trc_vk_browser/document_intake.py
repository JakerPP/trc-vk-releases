"""Owner-local document intake, not VK upload.

One bounded in-memory document, explicit consent and exact metadata/hash.
No browser calls, filesystem staging, arbitrary path, send or start action.
Receipt only confirms the bytes received by this app, not a VK account.
"""
import base64
import binascii
import hashlib
import re
import secrets
import threading
import time
from attachment_stage import MAX_BYTES,valid_name

MAX_INTAKE_BODY=7*1024*1024
TTL=120
FIELDS=frozenset(('action','conversation','dialog_url','filename','size','sha256','base64','confirmed'))
def fail(error):return dict(ok=False,error=error,send_authorized=False,vk_upload_authorized=False)
class DocumentIntake:
    def __init__(self):
        self.lock=threading.Lock()
        self.pending=None
        self.timer=None
    def _clear(self):
        if self.timer is not None:self.timer.cancel()
        self.timer=None
        self.pending=None
    def _expire(self,token):
        with self.lock:
            if self.pending is not None and self.pending['receipt']==token:self._clear()
    def close(self):
        with self.lock:self._clear()
    def consume_for_fixture(self,receipt,*,target,conversation,filename,size,sha256,authorized=False):
        """One-shot handoff to the internal loopback rehearsal only.

        The consumer must hold its own operation coordination and must not
        retry after an ambiguous start. No public command calls this method.
        """
        if authorized is not True:return None
        if not isinstance(receipt,str) or not re.fullmatch(r'[0-9a-f]{32}',receipt):return None
        with self.lock:
            p=self.pending
            if p is None:return None
            if time.monotonic()>=p['expires']:
                self._clear()
                return None
            if not secrets.compare_digest(p['receipt'],receipt):return None
            if (p['target'],p['conversation'],p['filename'],p['size'],p['sha256'])!=(target,conversation,filename,size,sha256):return None
            if conversation!='Synthetic recipient':return None
            # Recheck bytes before releasing the sole reference in intake.
            if len(p['data'])!=size or not secrets.compare_digest(hashlib.sha256(p['data']).hexdigest(),sha256):
                self._clear()
                return None
            data=p['data']
            self._clear()
            return data
    def dispatch(self,r):
        if not isinstance(r,dict):return fail('invalid_request')
        if r.get('action')=='discard_document':
            if set(r)!={'action','receipt'} or not isinstance(r['receipt'],str) or not re.fullmatch(r'[0-9a-f]{32}',r['receipt']):return fail('invalid_request_fields')
            with self.lock:
                if self.pending is None or not secrets.compare_digest(self.pending['receipt'],r['receipt']):return fail('receipt_not_found')
                self._clear()
                return dict(ok=True,state='discarded',send_authorized=False,vk_upload_authorized=False)
        if set(r)!=FIELDS or r.get('action')!='prepare_document' or r.get('confirmed') is not True:return fail('explicit_confirmation_required')
        if not isinstance(r['dialog_url'],str) or not re.fullmatch(r'https://(?:vk\.ru|vk\.com)/im/convo/[0-9]{1,20}',r['dialog_url']):return fail('invalid_dialog')
        label=r['conversation']
        if not isinstance(label,str) or not label.strip() or label!=label.strip() or len(label)>200 or any(ord(c)<32 for c in label):return fail('invalid_dialog')
        name=r['filename']
        try:valid_name(name)
        except (TypeError,ValueError):return fail('invalid_filename')
        if not name.endswith(('.txt','.pdf')):return fail('unsupported_document')
        size=r['size'];digest=r['sha256'];encoded=r['base64']
        if type(size) is not int or not 0<size<=MAX_BYTES or not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest) or not isinstance(encoded,str) or len(encoded)!=4*((size+2)//3):return fail('invalid_document')
        try:data=base64.b64decode(encoded,validate=True)
        except (ValueError,binascii.Error):return fail('invalid_document')
        if len(data)!=size or not secrets.compare_digest(hashlib.sha256(data).hexdigest(),digest):return fail('document_hash_mismatch')
        if name.endswith('.pdf') and not data.startswith(b'%PDF-'):return fail('invalid_pdf_signature')
        if name.endswith('.txt'):
            try:data.decode('utf-8','strict')
            except UnicodeError:return fail('invalid_text')
            if b'\x00' in data:return fail('invalid_text')
        with self.lock:
            if self.pending is not None:
                if time.monotonic()>=self.pending['expires']:self._clear()
                else:return fail('pending_document_exists')
            token=secrets.token_hex(16)
            self.pending=dict(receipt=token,expires=time.monotonic()+TTL,conversation=label,target=r['dialog_url'],filename=name,size=size,sha256=digest,data=data)
            self.timer=threading.Timer(TTL,self._expire,args=(token,))
            self.timer.daemon=True
            try:self.timer.start()
            except Exception:
                self._clear()
                return fail('intake_unavailable')
            return dict(ok=True,scope='owner_local_document_intake_only',state='prepared',receipt=token,size=size,sha256=digest,expires_in=TTL,send_authorized=False,vk_upload_authorized=False)
