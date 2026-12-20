"""Run against a disposable DB on a fresh local server, not a live service."""
import urllib.request,json,sys
base=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8765'
def call(path,d=None):
 r=urllib.request.Request(base+path,data=json.dumps(d).encode() if d is not None else None,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(r,timeout=5) as res:return json.load(res)
assert call('/api/health')['ok'];assert len(call('/api/routes')['routes'])==10
for p in ['/','/assets/style.css','/assets/app.js','/assets/vendor/leaflet.js']:
 with urllib.request.urlopen(base+p) as r:assert r.status==200
i=call('/api/incidents',{})['id'];get=lambda:call('/api/state?incident_id='+str(i));v=lambda:get()['incident']['version']
def post(action,**kw):return call(f'/api/incidents/{i}/{action}',{'version':v(),**kw})
post('locate',scene='S1',service='CT');assert get()['recommended']['unit']=='A2'
post('plan',unit='A2',receiver='H1');post('respond',receiver='H1',accept=False);assert get()['recommended']['receiver']=='H2'
post('plan',unit='A2',receiver='H2');post('respond',receiver='H2',accept=True)
assert get()['incident']['commitment_state']=='CONFIRMED'
for _ in range(4):post('advance',unit='A2')
post('handover',receiver='H2');assert get()['incident']['status']=='HANDED_OVER'
with urllib.request.urlopen(base+'/api/stream',timeout=4) as r:assert r.readline().startswith(b'data:')
print('HTTP workflow passed: assets, captured routes, incident, pair, decline/reoffer, accept, crew, handover, SSE event.')

# Two offers to the same free slot. Exercise both the HTTP conflict response
# and the next recommendation while the first case still holds the slot.
from urllib.error import HTTPError

def expect_error(path,payload,status,reason=None):
    try:
        call(path,payload)
    except HTTPError as exc:
        assert exc.code==status,exc.code
        if reason:
            assert reason in json.load(exc)['detail']
    else:
        raise AssertionError(f'{path} unexpectedly succeeded')

assert not any(u['busy'] for u in get()['units'])
assert not any(h['occupied'] for h in get()['receivers'])
cases=[]
for _ in range(2):
    i=call('/api/incidents',{})['id']
    cases.append(i)
    assert get()['recommended'] is None
    expect_error(f'/api/incidents/{i}/locate',dict(version=1,scene='UNKNOWN',service='CT'),422)
    post('locate',scene='S1',service='CT')
    p=get()['recommended']
    assert p['receiver']=='H1'
    post('plan',unit=p['unit'],receiver='H1')
i=cases[0]
expect_error(f'/api/incidents/{i}/respond',dict(version=1,receiver='H1',accept=True),409,'State changed')
post('respond',receiver='H1',accept=True)
i=cases[1]
expect_error(f'/api/incidents/{i}/respond',dict(version=v(),receiver='H1',accept=True),409,'already committed')
assert get()['recommended']['receiver']=='H2'
post('plan',unit='A1',receiver='H2')
print('HTTP conflict passed: invalid access 422, stale version 409, occupied slot 409, retained crew and new offer.')
