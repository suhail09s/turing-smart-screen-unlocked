"""Read-only Codex account statistics; no model turns or credential extraction."""
from datetime import datetime
import json
import os
from pathlib import Path
import threading
import time
from codex_usage_client import query_usage

def local_tokens_today(home=None, now=None):
    home=Path(home or Path.home()/'.codex')
    now=now or datetime.now().astimezone()
    start=now.replace(hour=0,minute=0,second=0,microsecond=0)
    totals={'total_tokens':0,'input_tokens':0,'output_tokens':0,'cached_input_tokens':0}
    seen=set(); sessions=0
    for folder in ('sessions','archived_sessions'):
        root=home/folder
        if not root.exists(): continue
        for path in root.rglob('*.jsonl'):
            try:
                if path.stat().st_mtime<start.timestamp(): continue
                previous=None; counted=False
                with path.open(encoding='utf-8') as source:
                    for line in source:
                        # Read only token metadata; conversation content is neither used nor stored.
                        if '"token_count"' not in line: continue
                        try: event=json.loads(line)
                        except ValueError: continue
                        payload=event.get('payload',{})
                        if event.get('type')!='event_msg' or payload.get('type')!='token_count': continue
                        info=payload.get('info') or {}; total=info.get('total_token_usage')
                        if not total: continue
                        last=info.get('last_token_usage') or {}
                        delta={k:max(0,total.get(k,0)-previous.get(k,0)) for k in totals} if previous else {k:last.get(k,0) for k in totals}
                        if previous and total.get('total_tokens',0)<previous.get('total_tokens',0):
                            delta={k:last.get(k,0) for k in totals}
                        previous=total
                        stamp=event.get('timestamp','')
                        try: date=datetime.fromisoformat(stamp.replace('Z','+00:00'))
                        except ValueError: continue
                        if not start<=date<=now or not delta['total_tokens']: continue
                        key=(stamp,tuple(sorted(total.items())))
                        if key in seen: continue
                        seen.add(key); counted=True
                        for k in totals: totals[k]+=delta[k]
                sessions+=int(counted)
            except OSError: continue
    return {**totals,'sessions':sessions,'date':start.date().isoformat(),'timezone':str(now.tzinfo),
            'source':'Local Codex logs (this PC; includes cached input)'}

class UsageCollector:
    def __init__(self, output):
        self.output=Path(output); self.output.mkdir(exist_ok=True)
        self.cache=self.output/'ai-usage.json'; self.lock=threading.Lock(); self.busy=False; self.next_check=0
        self.cancel=threading.Event(); self.thread=None
        try: self.data=json.loads(self.cache.read_text(encoding='utf-8'))
        except (OSError,ValueError): self.data={}

    def sample(self):
        force=self.output/'ai-refresh.request'
        if force.exists(): force.unlink(missing_ok=True); self.next_check=0
        if not self.busy and time.monotonic()>=self.next_check:
            self.busy=True; self.next_check=time.monotonic()+300
            self.thread=threading.Thread(target=self.refresh,daemon=True); self.thread.start()
        with self.lock: return json.loads(json.dumps(self.data))

    def refresh(self):
        with self.lock: data=dict(self.data)
        try:
            binaries=list((Path.home()/'AppData/Local/OpenAI/Codex/bin').glob('*/codex.exe'))
            if not binaries: raise RuntimeError('Installed Codex server not found')
            exe=max(binaries,key=lambda p:p.stat().st_mtime)
            result=query_usage(exe,cancel=self.cancel)
            for name in ('limits','usage'):
                response=result[name]
                if 'error' in response:
                    data[name+'_error']=response['error'].get('message','Unavailable')
                else:
                    value=response['result']
                    if name=='limits':
                        # Keep metrics only, omitting account identity and earned-reset identifiers.
                        value={'rateLimits':value.get('rateLimits'),'rateLimitsByLimitId':value.get('rateLimitsByLimitId')}
                    data[name]=value; data.pop(name+'_error',None); data[name+'_updated_at']=time.time()
            data['error']=None
        except Exception as exc:
            data['error']=str(exc); self.next_check=time.monotonic()+60
        try: data['local_today']=local_tokens_today(); data['local_updated_at']=time.time()
        except Exception as exc: data['local_error']=str(exc)
        data['checked_at']=time.time()
        with self.lock: self.data=data
        temp=self.cache.with_suffix('.tmp')
        try: temp.write_text(json.dumps(data,indent=2),encoding='utf-8'); temp.replace(self.cache)
        finally: self.busy=False

    def close(self):
        self.cancel.set()
        if self.thread: self.thread.join(timeout=5)

def today_tokens(ai):
    date=datetime.now().astimezone().date().isoformat()
    for bucket in (ai.get('usage') or {}).get('dailyUsageBuckets') or []:
        if bucket.get('startDate')==date and bucket.get('tokens') is not None:
            return bucket['tokens'],'Account daily bucket: '+date
    local=ai.get('local_today') or {}
    if local.get('date')==date:
        return local.get('total_tokens'),'Local Codex / this PC'
    return None,'Today pending / unavailable'

