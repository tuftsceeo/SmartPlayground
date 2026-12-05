import json,sys
log,t0,t1=sys.argv[1],float(sys.argv[2]),float(sys.argv[3])
mac=sys.argv[4] if len(sys.argv)>4 else "B4:3A:45:80:CC:1C"
v={}
for l in open(log):
    e=json.loads(l); rx=e.get("rx")
    if rx and rx.get("type")=="status_report" and rx.get("mac")==mac and t0<=e["ta"]<t1:
        v.setdefault(e["c"],[]).append(rx.get("rssi"))
for c,r in sorted(v.items()):
    r2=sorted(r); print(c,"n=%d min=%d median=%d max=%d"%(len(r),r2[0],r2[len(r2)//2],r2[-1]),r)
