"""Small exercise fixture, one route request at a time. No emergency data. Rerun only after changing pins."""
import argparse, json, math, os, tempfile, urllib.request
from urllib.parse import urlsplit
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PINS={
 'S1': {'label':'Scene • access A','lon':80.079994,'lat':12.879002},
 'S2': {'label':'Scene • access B','lon':80.080097,'lat':12.878965},
 'A1': {'label':'Unit 01','lon':80.080344,'lat':12.879609},
 'A2': {'label':'Unit 02','lon':80.078212,'lat':12.874454},
 'H0': {'label':'Receiver 01','lon':80.081306,'lat':12.882298},
 'H1': {'label':'Receiver 02','lon':80.085851,'lat':12.891076},
 'H2': {'label':'Receiver 03','lon':80.078705,'lat':12.874998},
}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Keep any authorization header on the configured origin.
    def redirect_request(self, *args):
        return None


def capture(a,b,base,timeout=15):
    origin=urlsplit(base)
    if (origin.scheme not in ('http','https') or not origin.hostname or
            origin.username is not None or origin.query or origin.fragment):
        raise ValueError('Supply the OSRM base URL without credentials, query or fragment')
    if origin.hostname.rstrip('.').lower()=='router.project-osrm.org':
        raise ValueError('Use an authorized OSRM host instead of the public demo')
    token=os.getenv('TRAUMALINK_OSRM_TOKEN')
    if token and origin.scheme!='https':
        raise ValueError('Use HTTPS for bearer authentication')
    p,q=PINS[a],PINS[b]
    url=f"{base.rstrip('/')}/route/v1/driving/{p['lon']},{p['lat']};{q['lon']},{q['lat']}?overview=full&geometries=geojson&steps=false&radiuses=6;6"
    req=urllib.request.Request(url,headers={'User-Agent':'TraumaLink-educational-prototype/1.0'})
    if token:
        req.add_header('Authorization','Bearer '+token)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=timeout) as resp:
        j=json.load(resp)
    if j.get('code')!='Ok' or not j.get('routes'): raise ValueError(j.get('code','invalid route'))
    r=j['routes'][0]
    if (len(r['geometry']['coordinates'])<2 or len(j['waypoints'])!=2 or
            any(not math.isfinite(x) or x<0 for x in (r['distance'],r['duration'])) or
            any(not 0<=w['distance']<=6 for w in j['waypoints'])):
        raise ValueError('Invalid route or waypoint snap')
    return {'from':a,'to':b,'distance_m':r['distance'],'duration_s':r['duration'],'geometry':r['geometry']['coordinates'],'waypoints':[{'name':v['name'],'location':v['location'],'snap_m':v['distance']} for v in j['waypoints']],'source':'OSRM / OpenStreetMap','url':url,'captured_at':datetime.now(timezone.utc).isoformat(),'traffic_aware':False}
def refresh(base,timeout,target):
    if not 0<timeout<=60:
        raise ValueError('Timeout must be in (0,60] seconds')
    legs=[(u,s) for u in ('A1','A2') for s in ('S1','S2')]
    legs.extend((s,h) for s in ('S1','S2') for h in ('H0','H1','H2'))
    routes={}
    for x,y in legs:
        key=x+'-'+y
        routes[key]=capture(x,y,base,timeout)
        print(key,routes[key]['duration_s'],routes[key]['distance_m'],flush=True)
    data={'pins':PINS,'routes':routes,'note':'Actual OSRM route capture. Exercise positions only. No live traffic.'}
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False,mode='w') as tmp:
        tmp_path=Path(tmp.name)
        try:
            json.dump(data,tmp,indent=2,allow_nan=False)
            tmp.close()
            tmp_path.replace(target)
        finally:
            tmp_path.unlink(missing_ok=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--base',required=True,help='Authorized OSRM base URL')
    ap.add_argument('--timeout',type=float,default=15)
    args=ap.parse_args()
    try:
        refresh(args.base,args.timeout,ROOT/'data'/'vandalur_routes.json')
    except Exception as exc:
        raise SystemExit(f'Capture stopped ({type(exc).__name__}). Previous fixture retained.')
