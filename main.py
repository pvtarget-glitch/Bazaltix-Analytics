import hub_login
"""Bazaltix Analytics: first-touch reports for a single self-hosted installation."""
import asyncio
import hashlib
import os
import re
import secrets
import sqlite3
import time
from collections import Counter, defaultdict, deque
from contextlib import asynccontextmanager, closing, contextmanager, suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

VERSION = "0.5.0"
DB = Path("data/analytics.sqlite")
PASSWORD = os.getenv("ADMIN_PASSWORD", "")
sessions = {}
attempts = deque()
NAME = r"^[a-zA-Z][a-zA-Z0-9_-]{0,47}$"
TAG = r"^[\w .+-]{0,64}$"


def day(offset=0):
    return (datetime.now(timezone.utc).date()-timedelta(days=offset)).isoformat()


@contextmanager
def database():
    with closing(sqlite3.connect(DB, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db


def cleanup(db):
    db.execute("DELETE FROM tickets WHERE expires<?",(time.time(),))
    for site in db.execute("SELECT id,keep FROM sites").fetchall():
        db.execute("DELETE FROM visits WHERE site=? AND day<?", (site["id"],day(site["keep"]-1)))


async def maintenance():
    while True:
        await asyncio.sleep(3600)
        with database() as db:
            cleanup(db)


@asynccontextmanager
async def lifespan(app):
    if len(PASSWORD)<16:
        raise RuntimeError("Set ADMIN_PASSWORD (16+ characters)")
    DB.parent.mkdir(exist_ok=True)
    with database() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS sites(
            id TEXT PRIMARY KEY, origin TEXT UNIQUE, keep INTEGER, steps TEXT);
        CREATE TABLE IF NOT EXISTS visits(
            id INTEGER PRIMARY KEY, site TEXT REFERENCES sites(id) ON DELETE CASCADE,
            day TEXT, sid TEXT, ref TEXT, source TEXT, medium TEXT, campaign TEXT,
            UNIQUE(site,day,sid));
        CREATE TABLE IF NOT EXISTS hits(
            id INTEGER PRIMARY KEY, visit INTEGER REFERENCES visits(id) ON DELETE CASCADE,
            path TEXT, event TEXT);
        CREATE TABLE IF NOT EXISTS partners(
            site TEXT PRIMARY KEY REFERENCES sites(id) ON DELETE CASCADE, digest TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS tickets(
            token TEXT PRIMARY KEY, visit INTEGER REFERENCES visits(id) ON DELETE CASCADE,
            expires INTEGER);
        CREATE INDEX IF NOT EXISTS expiry ON tickets(expires);
        CREATE TABLE IF NOT EXISTS outcomes(
            site TEXT REFERENCES sites(id) ON DELETE CASCADE, ref TEXT,
            visit INTEGER REFERENCES visits(id) ON DELETE CASCADE, step INTEGER,
            PRIMARY KEY(site,ref));
        CREATE INDEX IF NOT EXISTS history ON hits(visit,id);
        """)
        cleanup(db)
    task = asyncio.create_task(maintenance())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        sessions.clear()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static",StaticFiles(directory="static"))
app.mount("/assets",StaticFiles(directory="assets"))


@app.middleware("http")
async def headers(request, call_next):
    res = await call_next(request)
    res.headers["Cache-Control"] = "no-store"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    return res


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/.well-known/bazaltix.json")
def manifest():
    return dict(id="analytics",name="Bazaltix Analytics",spec="1.0",version=VERSION,
                api=["analytics.reports.v1"],accepts=["analytics.event.v1","forms.outcome.v1"],publishes=[])


@app.get("/api/health")
def health():
    with database() as db:
        db.execute("SELECT id FROM sites LIMIT 1")
    return dict(status="ok",version=VERSION)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)


class Login(Model):
    password: str = Field(max_length=512)


@app.post("/api/login")
async def login(data:Login):
    now = time.monotonic()
    while attempts and attempts[0]<now-60:
        attempts.popleft()
    if len(attempts)>=15:
        raise HTTPException(429,"Повторите через минуту")
    if not secrets.compare_digest(data.password.encode(),PASSWORD.encode()):
        attempts.append(now)
        raise HTTPException(401,"Неверный пароль")
    token = hub_session("admin",43200)
    return dict(token=token)


def admin(request:Request):
    key = request.headers.get("authorization")
    if sessions.get(key,0)<=time.monotonic():
        raise HTTPException(401,"Войдите снова")
    return key


@app.post("/api/logout")
def logout(key=Depends(admin)):
    sessions.pop(key,None)
    return {}


class Site(Model):
    origin: str = Field(max_length=255)


class Rules(Model):
    keep: int = Field(ge=1,le=730)
    steps: list[str] = Field(min_length=1,max_length=5)


def site_for(db,site):
    row = db.execute("SELECT * FROM sites WHERE id=?",(site,)).fetchone()
    if not row:
        raise HTTPException(404,"Сайт не найден")
    return row


@app.get("/api/sites")
def sites(key=Depends(admin)):
    with database() as db:
        return dict(version=VERSION,sites=[dict(r) for r in db.execute("SELECT *,EXISTS(SELECT 1 FROM partners WHERE site=sites.id) linked FROM sites ORDER BY origin")])


@app.post("/api/sites")
def add(data:Site,key=Depends(admin)):
    try:
        u = urlsplit(data.origin)
        if (u.scheme not in ("https","http") or not u.hostname or u.username is not None
                or u.path not in ("","/") or u.query or u.fragment):
            raise ValueError()
        host = u.hostname.encode("idna").decode().lower()
        if not re.fullmatch(r"[a-z0-9.-]+",host):
            raise ValueError()
        port = u.port
        suffix = "" if port in (None,443 if u.scheme=="https" else 80) else f":{port}"
        origin = f"{u.scheme}://{host}{suffix}"
    except ValueError:
        raise HTTPException(400,"Укажите адрес сайта без пути, например https://example.org")
    with database() as db:
        site = secrets.token_hex(12)
        try:
            db.execute("INSERT INTO sites VALUES(?,?,90,'form_sent')",(site,origin))
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Этот сайт уже подключён")
        return {"id":site}


@app.put("/api/sites/{site}")
def update(site:str,data:Rules,key=Depends(admin)):
    if any(not re.fullmatch(NAME,s) or s=="view" for s in data.steps):
        raise HTTPException(400,"Название события должно начинаться с латинской буквы. Допустимы цифры, _ и -")
    with database() as db:
        site_for(db,site)
        db.execute("UPDATE sites SET keep=?,steps=? WHERE id=?",(data.keep,",".join(data.steps),site))
        cleanup(db)
    return {}


@app.delete("/api/sites/{site}")
def delete(site:str,key=Depends(admin)):
    with database() as db:
        db.execute("DELETE FROM sites WHERE id=?",(site,))
    return {}


class Hit(Model):
    sid: str = Field(pattern=r"^[a-f0-9]{32}$")
    path: str = Field(pattern=r"^/[\w./~-]{0,159}$")
    event: str = Field(pattern=NAME)
    ref: str = Field(default="",pattern=r"^[a-zA-Z0-9.-]{0,253}$")
    source: str = Field(default="",pattern=TAG)
    medium: str = Field(default="",pattern=TAG)
    campaign: str = Field(default="",pattern=TAG)


@app.post("/api/collect/{site}")
async def collect(site:str,request:Request):
    if request.headers.get("content-type","").split(";")[0]!="text/plain":
        raise HTTPException(415)
    raw = bytearray()
    async for part in request.stream():
        if len(raw)+len(part)>2048:
            raise HTTPException(413)
        raw.extend(part)
    try:
        hit = Hit.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(400,"Недопустимое событие")
    if hit.event in ("order_created","order_done"):
        raise HTTPException(400,"Требуется серверное подтверждение")
    today = day()
    with database() as db:
        if request.headers.get("origin")!=site_for(db,site)["origin"]:
            raise HTTPException(403)
        sid = hashlib.sha256((site+today+hit.sid).encode()).hexdigest()
        db.execute("INSERT OR IGNORE INTO visits(site,day,sid,ref,source,medium,campaign) VALUES(?,?,?,?,?,?,?)",
                   (site,today,sid,hit.ref,hit.source,hit.medium,hit.campaign))
        db.execute("""INSERT INTO hits(visit,path,event)
                    SELECT id,?,? FROM visits WHERE site=? AND day=? AND sid=?""",
                   (hit.path,hit.event,site,today,sid))
        headers = {"Access-Control-Allow-Origin":request.headers["origin"],"Vary":"Origin"}
        if hit.event=="view" and db.execute("SELECT 1 FROM partners WHERE site=?",(site,)).fetchone():
            ticket=secrets.token_hex(24)
            db.execute("""INSERT INTO tickets SELECT ?,id,? FROM visits
                          WHERE site=? AND day=? AND sid=?""",
                       (ticket,int(time.time())+7200,site,today,sid))
            headers.update({"X-Visit":ticket,"Access-Control-Expose-Headers":"X-Visit"})
    return Response(status_code=204,headers=headers)


@app.post("/api/sites/{site}/partner")
def partner(site:str,key=Depends(admin)):
    secret=secrets.token_hex(32)
    with database() as db:
        site_for(db,site)
        db.execute("INSERT OR REPLACE INTO partners VALUES(?,?)",
                   (site,hashlib.sha256(secret.encode()).hexdigest()))
        db.execute("DELETE FROM tickets WHERE visit IN (SELECT id FROM visits WHERE site=?)",(site,))
    return dict(secret=secret)


@app.delete("/api/sites/{site}/partner")
def revoke(site:str,key=Depends(admin)):
    with database() as db:
        db.execute("DELETE FROM partners WHERE site=?",(site,))
        db.execute("DELETE FROM tickets WHERE visit IN (SELECT id FROM visits WHERE site=?)",(site,))
    return {}


class Outcome(Model):
    ticket: str = Field(pattern=r"^[a-f0-9]{48}$")
    ref: str = Field(pattern=r"^[a-f0-9]{32}$")
    step: int = Field(strict=True,ge=1,le=3)


def partner_digest(request):
    auth=request.headers.get("authorization","")
    if not re.fullmatch("Bearer [a-f0-9]{64}",auth):
        raise HTTPException(401)
    return hashlib.sha256(auth[7:].encode()).hexdigest()


def partner_site(db,digest):
    row=db.execute("SELECT site FROM partners WHERE digest=?",(digest,)).fetchone()
    if not row:
        raise HTTPException(401)
    return row[0]


@app.get("/api/v1/outcomes/check")
def check_partner(request:Request):
    with database() as db:
        partner_site(db,partner_digest(request))
    return dict(service="analytics")


@app.post("/api/v1/outcomes/test")
def test_delivery(body:Outcome,request:Request):
    with database() as db:
        partner_site(db,partner_digest(request))
    return dict(service="analytics",receipt=body.ref,stored=False)


@app.post("/api/v1/outcomes")
def record(body:Outcome,request:Request):
    digest=partner_digest(request)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        site=partner_site(db,digest)
        prior=db.execute("SELECT visit,step FROM outcomes WHERE site=? AND ref=?",(site,body.ref)).fetchone()
        if prior:
            visit,step=prior
        else:
            linked=db.execute("""SELECT visit FROM tickets JOIN visits ON visits.id=tickets.visit
                              WHERE site=? AND token=? AND expires>=?""",(site,body.ticket,time.time())).fetchone()
            if not linked:
                raise HTTPException(410)
            visit,step=linked[0],0
        if body.step>step:
            for event in ("form_sent","order_created","order_done")[step:body.step]:
                db.execute("INSERT INTO hits(visit,path,event) VALUES(?,'/',?)",(visit,event))
            db.execute("INSERT OR REPLACE INTO outcomes VALUES(?,?,?,?)",(site,body.ref,visit,body.step))
    return {"ok":True}


@app.get("/api/sites/{site}/report")
def report(site:str,days:int=30,key=Depends(admin)):
    if days not in (7,14,30,90):
        raise HTTPException(400)
    with database() as db:
        settings = site_for(db,site)
        steps = settings["steps"].split(",")
        dates = {day(i):dict(visits=0,views=0,goals=0) for i in reversed(range(min(days,settings["keep"])))}
        pages,refs,events = Counter(),Counter(),Counter()
        campaigns = defaultdict(lambda:dict(visits=0,goals=0,orders=0,done=0))
        funnel = [0]*len(steps)
        previous = None
        rows = db.execute("""SELECT v.id,v.day,v.ref,v.source,v.medium,v.campaign,h.path,h.event
            FROM visits v JOIN hits h ON v.id=h.visit
            WHERE v.site=? AND v.day>=? ORDER BY v.day,v.sid,h.id""",(site,min(dates)))
        for r in rows:
            bucket = dates[r["day"]]
            if previous!=r["id"]:
                previous = r["id"]
                progress = 0
                converted = False
                bucket["visits"]+=1
                refs[r["ref"] or "Прямые переходы"]+=1
                group = campaigns[r["source"],r["medium"],r["campaign"]]
                group["visits"]+=1
            event = r["event"]
            if event=="view":
                bucket["views"]+=1
                pages[r["path"]]+=1
                continue
            events[event]+=1
            if progress<len(steps) and event==steps[progress]:
                funnel[progress]+=1
                progress+=1
            if not converted and event==steps[-1]:
                converted=True
                group["goals"]+=1
                bucket["goals"]+=1
        for r in db.execute("""SELECT source,medium,campaign,count(*) orders,sum(step=3) done
                         FROM outcomes o JOIN visits v ON v.id=o.visit
                         WHERE v.site=? AND v.day>=? AND step>=2 GROUP BY source,medium,campaign""",
                         (site,min(dates))):
            campaigns[r["source"],r["medium"],r["campaign"]].update(orders=r["orders"],done=r["done"])
        return dict(daily=[dict(date=d,**v) for d,v in dates.items()],
                    pages=pages.most_common(10),refs=refs.most_common(10),events=events.most_common(10),
                    campaigns=[dict(source=s,medium=m,campaign=c,**v) for (s,m,c),v in
                               sorted(campaigns.items(),key=lambda x:-x[1]["visits"])[:100]],
                    funnel=list(zip(steps,funnel)))


def hub_session(account,ttl):
    if account!="admin":
        return None
    for k,expiry in list(sessions.items()):
        if expiry<=time.monotonic():
            sessions.pop(k,None)
    token=secrets.token_urlsafe(32)
    sessions["Bearer "+token]=time.monotonic()+ttl
    return token


def inbox_events(account):
    # Compare complete UTC days. A day without visits counts as zero.
    yesterday=day(1)
    at=int(datetime.fromisoformat(day()).replace(tzinfo=timezone.utc).timestamp())
    events=[]
    with database() as db:
        for site,steps,keep in db.execute("SELECT id,steps,keep FROM sites ORDER BY id"):
            counts=dict(db.execute("""SELECT day,count(*) FROM visits WHERE site=?
                AND day BETWEEN ? AND ? GROUP BY day""",(site,day(8),yesterday)))
            goal=db.execute("""SELECT 1 FROM visits v JOIN hits h ON v.id=h.visit
                WHERE v.site=? AND v.day=? AND h.event=? LIMIT 1""",(site,yesterday,steps.split(",")[-1])).fetchone()
            total=counts.get(yesterday,0)
            mean=(sum(counts.values())-total)/7
            if goal:
                events.append(dict(id=at,at=at,kind="goal",obj=site))
            if keep>=9 and mean>=10 and day(8) in counts and (total<=mean/2 or total>=2*mean):
                events.append(dict(id=at,at=at,kind="drop" if total<mean else "surge",obj=site))
    return sorted(events,key=lambda e:e["kind"]=="goal")[:30]


hub_login.install_feed(app,"analytics",lambda:DB,inbox_events)
hub_login.install(app,"analytics","analytics",lambda:DB,hub_session)
