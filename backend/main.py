"""HTTP boundary. Local-only role-switchable exercise; no real emergency dispatch."""
from contextlib import asynccontextmanager
from pathlib import Path
import asyncio,json
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse,StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from . import store,service
from .routing import FIXTURE
ROOT=Path(__file__).resolve().parents[1]
@asynccontextmanager
async def lifespan(app):
    store.init()
    yield
app=FastAPI(title="Thunai Exercise",version="0.1.0",lifespan=lifespan)
class Version(BaseModel):version:int=Field(ge=1)
class Locate(Version):scene:Literal['S1','S2'];service:Literal['TRAUMA','CT']
class Plan(Version):unit:Literal['A1','A2'];receiver:Literal['H0','H1','H2']
class Respond(Version):receiver:Literal['H0','H1','H2'];accept:bool
class Receiver(Version):receiver:Literal['H0','H1','H2']
class Advance(Version):unit:Literal['A1','A2']
class Ready(BaseModel):ready:bool
def do(fn,*args):
    try:
        with store.tx(True) as c:return fn(c,*args)
    except service.Conflict as e:raise HTTPException(409,str(e))
@app.get("/api/health")
def health():return {"ok":True,"mode":"local_exercise"}
@app.get("/api/routes")
def routes():return FIXTURE
@app.get("/api/corridor")
def corridor():
    try:return json.loads((ROOT/"data"/"corridor.json").read_text(encoding="utf-8"))
    except FileNotFoundError:raise HTTPException(404,"Corridor study not available")
    except ValueError:raise HTTPException(503,"Corridor study is unreadable. Run it again.")
@app.get("/api/state")
def state(incident_id:int|None=None):
    try:
        with store.tx() as c:return service.snapshot(c,incident_id)
    except service.Conflict as e:raise HTTPException(404,str(e))
@app.post("/api/incidents")
def create():return {"id":do(service.create)}
@app.post("/api/reset")
def reset():return {"id":do(service.reset)}
@app.post("/api/incidents/{i}/locate")
def locate(i:int,p:Locate):do(service.locate,i,p.version,p.scene,p.service);return {"ok":True}
@app.post("/api/incidents/{i}/plan")
def plan(i:int,p:Plan):do(service.plan,i,p.version,p.unit,p.receiver);return {"ok":True}
@app.post("/api/incidents/{i}/respond")
def respond(i:int,p:Respond):do(service.respond,i,p.version,p.receiver,p.accept);return {"ok":True}
@app.post("/api/incidents/{i}/renew")
def renew(i:int,p:Receiver):do(service.renew,i,p.version,p.receiver);return {"ok":True}
@app.post("/api/incidents/{i}/advance")
def advance(i:int,p:Advance):do(service.advance,i,p.version,p.unit);return {"ok":True}
@app.post("/api/incidents/{i}/handover")
def handover(i:int,p:Receiver):do(service.handover,i,p.version,p.receiver);return {"ok":True}
@app.post("/api/receivers/{h}/ready")
def ready(h:Literal['H0','H1','H2'],p:Ready):do(service.readiness,h,p.ready);return {"ok":True}
@app.get("/api/stream")
async def stream(request:Request):
    async def updates():
        last=-1
        while not await request.is_disconnected():
            with store.tx() as c: seq=c.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0]
            if seq!=last:
                yield f"data: {json.dumps({'seq':seq})}\n\n";last=seq
            else:yield ": heartbeat\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(updates(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
@app.get("/")
def home():return FileResponse(ROOT/"web"/"index.html")
app.mount("/assets",StaticFiles(directory=ROOT/"web"),name="assets")
