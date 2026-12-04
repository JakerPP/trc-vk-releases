"""Private, bounded attachment staging. No network or browser operations."""
import hashlib
import os
import re
import stat
import tempfile
from pathlib import Path
from dataclasses import dataclass
from contextlib import contextmanager

MAX_BYTES=5*1024*1024 # lab policy, not a VK service limit
ALLOWED={'.txt':'text/plain','.png':'image/png','.pdf':'application/pdf'}
NAME=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}')
@dataclass(frozen=True)
class Staged:
    path:Path
    name:str
    size:int
    sha256:str
    mime:str

def valid_name(name):
    if not isinstance(name,str) or not NAME.fullmatch(name) or '..' in name or Path(name).suffix.lower() not in ALLOWED:
        raise ValueError('invalid_attachment_name')
    return name

@contextmanager
def stage_bytes(private_root,name,data):
    """Stage only explicitly supplied bytes; never discover arbitrary local files."""
    valid_name(name)
    if not isinstance(data,bytes) or not 0<len(data)<=MAX_BYTES:
        raise ValueError('invalid_attachment_size')
    mime=ALLOWED[Path(name).suffix.lower()]
    if mime=='image/png' and not data.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('invalid_png_signature')
    if mime=='application/pdf' and not data.startswith(b'%PDF-'):raise ValueError('invalid_pdf_signature')
    if mime=='text/plain':
        data.decode('utf-8','strict')
        if b'\x00' in data:raise ValueError('invalid_text')
    root=Path(private_root)
    s=root.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise ValueError('unsafe_staging_root')
    with tempfile.TemporaryDirectory(prefix='attachment-',dir=root) as directory:
        path=Path(directory)/name
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        yield Staged(path,name,len(data),hashlib.sha256(data).hexdigest(),mime)

def verify_staged(item):
    if not isinstance(item,Staged):return False
    try:
        valid_name(item.name)
        if item.path.name!=item.name or item.mime!=ALLOWED[Path(item.name).suffix.lower()]:return False
        fd=os.open(item.path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            s=os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or s.st_mode&0o077 or not 0<s.st_size<=MAX_BYTES or s.st_size!=item.size:return False
            data=f.read(MAX_BYTES+1)
        return len(data)==item.size and hashlib.sha256(data).hexdigest()==item.sha256
    except (OSError,ValueError):return False
