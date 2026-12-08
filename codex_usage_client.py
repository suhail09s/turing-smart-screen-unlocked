import json, subprocess, threading, queue
from pathlib import Path

def query_usage(executable, timeout=25, cancel=None):
    process=subprocess.Popen([str(executable),'app-server'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL,text=True,encoding='utf-8',
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    responses=queue.Queue()
    def reader():
        for line in process.stdout:
            try: responses.put(json.loads(line))
            except ValueError: pass
        responses.put(None)
    threading.Thread(target=reader,daemon=True).start()
    def send(message): process.stdin.write(json.dumps(message)+'\n'); process.stdin.flush()
    def request(method,id,params=None):
        send({'method':method,'id':id,**({'params':params} if params is not None else {})})
        import time
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if cancel is not None and cancel.is_set(): raise RuntimeError('Usage refresh cancelled')
            try: value=responses.get(timeout=min(.25,max(.01,deadline-time.monotonic())))
            except queue.Empty: continue
            if value is None: raise RuntimeError('Codex server exited')
            if value.get('id')==id: return value
        raise TimeoutError('Codex usage request timed out')
    try:
        init=request('initialize',0,{'clientInfo':{'name':'usb_display_usage','version':'1.0.0'}})
        if 'error' in init: raise RuntimeError(str(init['error']))
        send({'method':'initialized','params':{}})
        return {'limits':request('account/rateLimits/read',1),'usage':request('account/usage/read',2)}
    finally:
        process.terminate()
        try: process.wait(timeout=3)
        except subprocess.TimeoutExpired: process.kill(); process.wait()
        process.stdin.close(); process.stdout.close()

if __name__=='__main__':
    exe=max((Path.home()/'AppData/Local/OpenAI/Codex/bin').glob('*/codex.exe'),key=lambda p:p.stat().st_mtime)
    result=query_usage(exe)
    print(json.dumps(result,indent=2))
