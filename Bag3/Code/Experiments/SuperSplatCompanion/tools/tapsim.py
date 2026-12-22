"""Bag3 experiment: super splat companion. Off-device missed-tap test on a virtual clock.

Feeds taps through the real SplatLink/SplatAPI/SplatGroup and counts the "press" events a game sees.
Raw press/release notifications are delivered at their true time (an ideal BLE link), so every
miss is caused by our driver, not radio. "queued" swaps in a prototype: a per-Splat write queue
drained by time (no sleeps) and a poll() that returns every edge in order. Usage: python3 tapsim.py <path to SplatCompanions/lib>
"""
import sys, types, random, heapq
clk=[1000.0]; Q=[]; seq=[0]
def advance(ms):
    end=clk[0]+ms
    while Q and Q[0][0]<=end:
        t,_,f=heapq.heappop(Q); clk[0]=max(clk[0],t); f()
    clk[0]=end
tm=types.ModuleType('time')
tm.ticks_ms=lambda:int(clk[0]); tm.ticks_diff=lambda a,b:a-b; tm.ticks_add=lambda a,b:a+b
tm.sleep_ms=advance; tm.time=lambda:clk[0]/1000; tm.sleep=lambda s:advance(s*1000)
sys.modules['time']=tm
class BLE:
    def active(self,*a): return True
    def irq(self,*a): pass
    def gattc_write(self,*a): pass
u=types.ModuleType('ubluetooth'); u.BLE=BLE; u.UUID=lambda x:x; sys.modules['ubluetooth']=u
sys.modules['micropython']=types.ModuleType('micropython')
sys.path.insert(0,sys.argv[1])
import splat_link, splat_api, ble_splat
splat_api.print=lambda *a:None
LAT=[]
_paced=ble_splat.OpenSplat._write_command
def _queued(self,data):
    self.__dict__.setdefault('q',[]).append((clk[0],bytes(data))); return True
def drain(l):
    q=l.__dict__.setdefault('q',[])
    if q and clk[0]-l._last_write_ms>=ble_splat._WRITE_PACE_MS:
        i=next((k for k,x in enumerate(q) if x[1][:2]!=b'\x05\x00'),0)   # game output before switch reads
        t,d=q.pop(i); l._last_write_ms=clk[0]
        if d[:2]!=b'\x05\x00': LAT.append(clk[0]-t)

def run(n,tap,gap,mode,queued,taps=100):
    """gap: ms between one Splat's taps. mode: what the game does on a press."""
    random.seed(1); Q.clear(); clk[0]=1000.0; LAT.clear()
    ble_splat.OpenSplat._write_command=_queued if queued else _paced
    links=[splat_link.SplatLink() for _ in range(n)]
    for i,l in enumerate(links):
        l.connected=True; l._conn_handle=i; l._tx_char_handle=l._rx_char_handle=5; l.state=splat_link.ST_READY
    g=splat_api.SplatGroup(types.SimpleNamespace(links=links))
    def events():
        if not queued:
            ev=g.poll(); return [(g.last_index,ev)] if ev else []
        out=[]
        for i,un in enumerate(g.units):
            got=[]; real=un.link.take_events
            un.link.take_events=lambda:(got.extend(real()),())[1]
            un.poll(); un.link.take_events=real; drain(un.link)
            out+=[(i,'press' if e else 'release') for e in got]
        return out
    for _ in range(400): events(); advance(1)
    if mode=='waiting': g.waiting()
    t0=clk[0]+500; end=t0
    for l in links:
        t=t0+random.uniform(0,gap)
        for _ in range(taps):
            for at,v in ((t,1),(t+tap,0)):
                seq[0]+=1; heapq.heappush(Q,(at,seq[0],lambda l=l,v=v:l._handle_button(v)))
            t+=tap+gap*random.uniform(.5,1.5)
        end=max(end,t)
    seen=0; worst=0
    while clk[0]<end+500:
        a=clk[0]
        for i,ev in events():
            if ev!='press': continue
            seen+=1; un=g.unit(i)
            if mode=='colour+sound': un.play(["turnred","cat"])
            if mode=='piano':
                un.off()
                if not queued: advance(150)
                un.note("note_c",hold=True)
                if not queued: advance(30)
                un.color("turnred")
        advance(20 if mode=='piano' and not queued else 1); worst=max(worst,clk[0]-a)
    lost=100*(1-seen/(taps*n)); LAT.sort()
    return "%3.0f%% lost, longest loop %4.0f ms%s"%(lost,worst,", output wait p95 %.0f ms"%LAT[int(.95*len(LAT))] if queued and LAT else "")
for n in (1,4,12):
    for tap,gap in ((60,300),(120,1000)):
        for m in ('colour+sound','piano','waiting'):
            print("%2d Splats, %3d ms taps ~every %d ms, %-12s | today: %s | queued: %s"%(n,tap,tap+gap,m,run(n,tap,gap,m,False),run(n,tap,gap,m,True)),flush=True)
