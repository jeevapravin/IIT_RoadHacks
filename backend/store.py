"""Persistence layer. SQLite serializes writes; local exercise only."""
from contextlib import contextmanager
from pathlib import Path
import os,sqlite3,time,json
SCHEMA="""
CREATE TABLE IF NOT EXISTS incidents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, scene TEXT, service TEXT,
  status TEXT NOT NULL DEFAULT 'REPORTED', unit TEXT, offer TEXT, offer_until REAL,
  receiver TEXT, lease_until REAL, version INTEGER NOT NULL DEFAULT 1,
  rejected TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS units(id TEXT PRIMARY KEY, label TEXT, kind TEXT);
CREATE TABLE IF NOT EXISTS receivers(id TEXT PRIMARY KEY, label TEXT, capabilities TEXT NOT NULL, ready INTEGER NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, incident INTEGER, at REAL NOT NULL, actor TEXT NOT NULL, message TEXT NOT NULL);
"""
def path(): return os.environ.get("TRAUMALINK_DB",str(Path(__file__).resolve().parents[1]/"data"/"exercise.sqlite3"))
@contextmanager
def tx(write=False):
    c=sqlite3.connect(path(),timeout=8);c.row_factory=sqlite3.Row
    try:
        c.execute("PRAGMA busy_timeout=8000")
        c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield c
        c.commit()
    except BaseException:
        c.rollback();raise
    finally:c.close()
def init():
    c=sqlite3.connect(path());c.execute("PRAGMA journal_mode=WAL");c.executescript(SCHEMA)
    now=time.time()
    c.executemany("INSERT OR IGNORE INTO units VALUES(?,?,?)",[("A1","Unit 01","Exercise unit"),("A2","Unit 02","Exercise unit")])
    c.executemany("INSERT OR IGNORE INTO receivers VALUES(?,?,?,?,?)",[
        ("H0","Receiver 01",json.dumps(["TRAUMA"]),1,now),
        ("H1","Receiver 02",json.dumps(["TRAUMA","CT"]),1,now),
        ("H2","Receiver 03",json.dumps(["TRAUMA","CT"]),1,now)])
    c.commit();c.close()
def one(c,query,params=()):
    r=c.execute(query,params).fetchone();return dict(r) if r else None
def allrows(c,query,params=()):return [dict(r) for r in c.execute(query,params)]
def event(c,incident,actor,message):
    c.execute("INSERT INTO events(incident,at,actor,message) VALUES(?,?,?,?)",(incident,time.time(),actor,message))
