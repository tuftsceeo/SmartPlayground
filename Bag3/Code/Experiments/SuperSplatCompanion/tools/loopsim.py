"""Bag3 experiment: super splat companion. Off-device load test on a virtual clock.

Runs the real SplatGroup, SplatAPI and paced _write_command from SplatCompanions/lib with N
links that are always ready. No radio is modelled: it shows driver blocking only.
Usage: python3 loopsim.py <path to SplatCompanions/lib> [ms per BLE write]
"""
import sys, types, time as _t
clk=[0.0]
tm=types.ModuleType('time')
tm.ticks_ms=lambda:int(clk[0]); tm.ticks_diff=lambda a,b:a-b; tm.ticks_add=lambda a,b:a+b
def slp(ms): clk[0]+=ms
tm.sleep_ms=slp; tm.time=lambda:clk[0]/1000; tm.sleep=lambda s:slp(s*1000)
sys.modules['time']=tm
WR=[0]
WRITE_MS=float(sys.argv[2]) if len(sys.argv)>2 else 0.0
class BLE:
    def active(self,*a): return True
    def irq(self,*a): pass
    def gattc_write(self,*a): WR[0]+=1; clk[0]+=WRITE_MS
u=types.ModuleType('ubluetooth'); u.BLE=BLE; u.UUID=lambda x:x; sys.modules['ubluetooth']=u
sys.modules['micropython']=types.ModuleType('micropython')
sys.path.insert(0,sys.argv[1])
import splat_link, splat_api
def run(n,mode,dur=30000):
    clk[0]=1000.0; WR[0]=0
    links=[splat_link.SplatLink() for _ in range(n)]
    for i,l in enumerate(links):
        l.connected=True; l._conn_handle=i; l._tx_char_handle=l._rx_char_handle=5; l.state=splat_link.ST_READY
    h=types.SimpleNamespace(links=links); g=splat_api.SplatGroup(h)
    for _ in range(50): g.poll(); clk[0]+=1
    if mode=='waiting': g.waiting()
    burst=None
    if mode=='burst':
        clk[0]+=500; g.poll(); clk[0]+=60; t=clk[0]; g.play(["turnred","cat"]); return clk[0]-t
    t0=clk[0]; w0=WR[0]; gaps=[]
    while clk[0]-t0<dur:
        t=clk[0]; g.poll(); clk[0]+=1; gaps.append(clk[0]-t)
    gaps.sort()
    return round(sum(gaps)/len(gaps),1), gaps[int(.95*len(gaps))], gaps[-1], round((WR[0]-w0)/(dur/1000)), "blocked %d%%"%(100*(1-len(gaps)/sum(gaps)))
for n in (1,4,8,12):
    print(n,'idle poll (mean,p95,max loop ms; writes/s)',run(n,'idle'),'| waiting()',run(n,'waiting'),'| play(colour+cat) on all blocks ms:',run(n,'burst'))
