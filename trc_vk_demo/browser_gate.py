"""Cooperative, process-local exclusion for direct Firefox BiDi sessions.

Use the same gate instance for Ingress, local bridge and the recovery worker.
This cannot exclude a human interacting in VNC or a separate process.
No network, browser connection or file mutation.
"""
import threading
from contextlib import contextmanager

class BrowserBusy(Exception):
    pass

class BrowserGate:
    def __init__(self):
        self._lock=threading.Lock()

    @contextmanager
    def hold(self):
        if not self._lock.acquire(blocking=False):
            raise BrowserBusy('browser_busy')
        try:
            yield
        finally:
            self._lock.release()

    def dispatch(self,handler,request):
        try:
            with self.hold():
                return handler(request)
        except BrowserBusy:
            return {'ok':False,'error':'browser_busy','send_authorized':False}
