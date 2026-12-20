"""Domain layer: version checks, feasible pairs, operator confirmation, readiness leases."""
import json,time
from . import store
from .routing import route,straight
OFFER_SECONDS=120
LEASE_SECONDS=180
READINESS_SECONDS=1800
CLOSED=('HANDED_OVER','CANCELLED')
IN_TRANSIT=('TRANSPORTING','ARRIVED')
class Conflict(ValueError):pass
def incident(c,i):
    r=store.one(c,"SELECT * FROM incidents WHERE id=?",(i,))
    if r is None:raise Conflict("Incident not found")
    return r
def check(c,i,version):
    r=incident(c,i)
    if r["version"]!=version:raise Conflict("State changed. Refresh and retry.")
    if r["status"] in CLOSED:raise Conflict("Incident closed.")
    return r
def update(c,i,**fields):
    c.execute("UPDATE incidents SET "+", ".join(f"{k}=?" for k in fields)+", version=version+1 WHERE id=?",(*fields.values(),i))
def active_unit(c,u,i):
    return bool(store.one(c,"SELECT id FROM incidents WHERE unit=? AND id!=? AND status NOT IN ('HANDED_OVER','CANCELLED')",(u,i)))
def occupied(c,h,i,now):
    # Once transport has begun, an expired lease still blocks reuse until a human completes handover.
    return bool(store.one(c,"""SELECT id FROM incidents WHERE receiver=? AND id!=?
        AND status NOT IN ('HANDED_OVER','CANCELLED')
        AND (lease_until>? OR status IN ('TRANSPORTING','ARRIVED'))""",(h,i,now)))
def hospital_reason(c,h,r,now):
    if h["id"] in json.loads(r["rejected"]):return "Declined this incident"
    if r["service"] not in json.loads(h["capabilities"]):return "Required service not declared"
    if now-h["updated"]>READINESS_SECONDS:return "Readiness stale — request an update"
    if not h["ready"]:return "Receiver unavailable"
    if occupied(c,h["id"],r["id"],now):return "Receiving slot already committed"
    return None
def choices(c,r,now=None):
    now=time.time() if now is None else now
    if not r["scene"] or not r["service"] or r["status"] in CLOSED+IN_TRANSIT:return {"pairs":[],"baseline":None,"recommended":None}
    units=store.allrows(c,"SELECT * FROM units ORDER BY id");hospitals=store.allrows(c,"SELECT * FROM receivers ORDER BY id")
    candidates=[]
    for u in units:
        for h in hospitals:
            a=route(u["id"],r["scene"]); b=route(r["scene"],h["id"])
            reasons=[]
            if r["unit"] and u["id"]!=r["unit"]:reasons.append("Existing crew retained")
            if active_unit(c,u["id"],r["id"]):reasons.append("Unit assigned to another incident")
            why=hospital_reason(c,h,r,now)
            if why:reasons.append(why)
            if not a or not b:reasons.append("Road route unavailable")
            candidates.append({"unit":u["id"],"receiver":h["id"],"access_m":round(straight(u["id"],r["scene"]),1),"receiver_m":round(straight(r["scene"],h["id"]),1),
                    "access_s":a["duration_s"] if a else None,"transport_s":b["duration_s"] if b else None,
                    "drive_s":round(a["duration_s"]+b["duration_s"],1) if a and b else None,"eligible":not reasons,"reasons":reasons})
    recommended=min((p for p in candidates if p["eligible"]),key=lambda p:(p["drive_s"],p["unit"],p["receiver"]),default=None)
    # Explicitly naive baseline: closest positions without considering capability/commitment.
    baseline=min(candidates,key=lambda p:(p["access_m"],p["receiver_m"]))
    return {"pairs":candidates,"baseline":baseline,"recommended":recommended}
def create(c):
    cur=c.execute("INSERT INTO incidents(created,status) VALUES(?,?)",(time.time(),"REPORTED"));i=cur.lastrowid
    store.event(c,i,"Citizen","Exercise incident reported. Location and service require operator confirmation.");return i
def reset(c):
    """Start a clean exercise. Event numbers keep rising so every open tab notices the change."""
    c.execute("DELETE FROM incidents");c.execute("DELETE FROM sqlite_sequence WHERE name='incidents'")
    c.execute("DELETE FROM events");c.execute("UPDATE receivers SET ready=1,updated=?",(time.time(),))
    return create(c)
def locate(c,i,version,scene,service):
    r=check(c,i,version)
    if r["status"] not in ('REPORTED','LOCATED'):raise Conflict("Location locked after dispatch. Escalate to operator.")
    if scene not in ('S1','S2') or service not in ('TRAUMA','CT'):raise Conflict("Select an exercise access point and declared service.")
    update(c,i,scene=scene,service=service,status='LOCATED')
    store.event(c,i,"Dispatcher",f"Confirmed {scene}; exercise service requirement {service}.")
def plan(c,i,version,unit,receiver):
    r=check(c,i,version)
    if r["status"] not in ('LOCATED','ASSIGNED','EN_ROUTE','ON_SCENE'):raise Conflict("Replanning requires operator review at this stage.")
    now=time.time()
    if r["offer"] and r["offer_until"]>now and not offer_issue(c,r,now):
        raise Conflict("A valid offer is pending. Wait for a response or expiry.")
    if r["receiver"] and r["lease_until"] and r["lease_until"]>now:
        old=store.one(c,"SELECT * FROM receivers WHERE id=?",(r["receiver"],))
        if hospital_reason(c,old,r,now) is None:raise Conflict("Existing hospital commitment is valid.")
    p=next((p for p in choices(c,r,now)["pairs"] if p["unit"]==unit and p["receiver"]==receiver),None)
    if not p or not p["eligible"]:raise Conflict("Pair no longer eligible. Refresh candidate list.")
    update(c,i,unit=unit,offer=receiver,offer_until=now+OFFER_SECONDS,receiver=None,lease_until=None,status='ASSIGNED' if r["status"]=='LOCATED' else r["status"])
    store.event(c,i,"Dispatcher",f"{unit} assigned; pre-alert sent to {receiver}. Crew response can proceed independently of hospital acknowledgement.")
def offer_issue(c,r,now):
    if r["offer_until"]<=now:return "Offer expired"
    h=store.one(c,"SELECT * FROM receivers WHERE id=?",(r["offer"],))
    return hospital_reason(c,h,r,now)

def respond(c,i,version,receiver,accept):
    r=check(c,i,version);now=time.time()
    if r["offer"]!=receiver or r["offer_until"] is None or r["offer_until"]<=now:raise Conflict("Offer absent or expired. Request a fresh offer.")
    h=store.one(c,"SELECT * FROM receivers WHERE id=?",(receiver,))
    if accept:
        why=hospital_reason(c,h,r,now)
        if why: raise Conflict(why)
        update(c,i,receiver=receiver,lease_until=now+LEASE_SECONDS,offer=None,offer_until=None)
        store.event(c,i,receiver,f"Receiving slot confirmed in exercise for {LEASE_SECONDS}s. Reconfirm after expiry.")
    else:
        rejected=json.loads(r["rejected"]);rejected.append(receiver)
        update(c,i,rejected=json.dumps(rejected),offer=None,offer_until=None,receiver=None,lease_until=None)
        store.event(c,i,receiver,"Declined receiving request. Operator must review alternatives; ambulance remains assigned.")
def readiness(c,receiver,ready):
    if not store.one(c,"SELECT id FROM receivers WHERE id=?",(receiver,)):raise Conflict("Unknown receiver.")
    c.execute("UPDATE receivers SET ready=?,updated=? WHERE id=?",(int(ready),time.time(),receiver))
    store.event(c,None,receiver,"Exercise availability set to "+("available" if ready else "unavailable"))
def renew(c,i,version,receiver):
    r=check(c,i,version);now=time.time()
    if r["receiver"]!=receiver:raise Conflict("No commitment to this receiver.")
    h=store.one(c,"SELECT * FROM receivers WHERE id=?",(receiver,))
    why=hospital_reason(c,h,r,now)
    if why:raise Conflict(why)
    update(c,i,lease_until=now+LEASE_SECONDS);store.event(c,i,receiver,"Receiving commitment reconfirmed.")
def advance(c,i,version,unit):
    r=check(c,i,version)
    if r["unit"]!=unit:raise Conflict("Select assigned unit.")
    nexts={"ASSIGNED":"EN_ROUTE","EN_ROUTE":"ON_SCENE","ON_SCENE":"TRANSPORTING","TRANSPORTING":"ARRIVED"}
    status=nexts.get(r["status"])
    if not status:raise Conflict("No crew transition available.")
    changes={"status":status}
    note=""
    if status=="TRANSPORTING":
        now=time.time()
        h=store.one(c,"SELECT * FROM receivers WHERE id=?",(r["receiver"],))
        if not h or r["lease_until"]<=now or hospital_reason(c,h,r,now):
            note=" Destination coordination requires human follow-up."
        # An expired pre-transport lease may already belong to another case.
        # Never resurrect it as a locked in-transit slot or delay the crew.
        if h and occupied(c,h["id"],i,now):
            changes.update(receiver=None,lease_until=None)
            note+=f" Expired hold at {h['id']} already reassigned. No slot held."
    update(c,i,**changes)
    store.event(c,i,unit,f"Crew status: {status}."+note)
def handover(c,i,version,receiver):
    r=check(c,i,version)
    if r["status"]!='ARRIVED' or r["receiver"]!=receiver:raise Conflict("Handover requires arrival and matching receiver.")
    update(c,i,status='HANDED_OVER',lease_until=None,offer=None,offer_until=None)
    store.event(c,i,receiver,"Exercise handover acknowledged; logical slots released.")
def snapshot(c,i=None):
    now=time.time();cases=store.allrows(c,"SELECT * FROM incidents ORDER BY id DESC")
    r=incident(c,i) if i else (cases[0] if cases else None)
    units=store.allrows(c,"SELECT * FROM units ORDER BY id")
    for u in units:u["busy"]=bool(store.one(c,"SELECT id FROM incidents WHERE unit=? AND status NOT IN ('HANDED_OVER','CANCELLED')",(u["id"],)))
    receivers=store.allrows(c,"SELECT * FROM receivers ORDER BY id")
    for h in receivers:
        h["capabilities"]=json.loads(h["capabilities"]);h["fresh"]=now-h["updated"]<=READINESS_SECONDS
        h["occupied"]=occupied(c,h["id"],0,now)
    if r:
        r["commitment_state"]="UNCONFIRMED"
        if r["status"]== "HANDED_OVER":r["commitment_state"]="HANDOVER COMPLETE"
        elif r["receiver"]:
            h=next(h for h in receivers if h["id"]==r["receiver"])
            r["commitment_state"]="CONFIRMED" if r["lease_until"] and r["lease_until"]>now and h["ready"] and h["fresh"] else "REVIEW REQUIRED"
        elif r["offer"]:
            r["offer_issue"]=offer_issue(c,r,now)
            r["commitment_state"]="OFFER EXPIRED" if r["offer_until"]<=now else ("REVIEW REQUIRED" if r["offer_issue"] else "AWAITING ACK")
        if r["status"] in IN_TRANSIT and r["commitment_state"]!="CONFIRMED":
            r["commitment_state"]="REVIEW REQUIRED"
        r["rejected"]=json.loads(r["rejected"]) if isinstance(r["rejected"],str) else r["rejected"]
    decision=choices(c,incident(c,r["id"]),now) if r else {"pairs":[],"baseline":None,"recommended":None}
    if r and r["commitment_state"] in ("CONFIRMED","AWAITING ACK"):
        decision["recommended"]=None
    return {"now":now,"incidents":cases,"incident":r,"units":units,"receivers":receivers,**decision,
        "events":store.allrows(c,"SELECT * FROM events WHERE incident=? OR incident IS NULL ORDER BY seq DESC",(r["id"] if r else 0,))}
