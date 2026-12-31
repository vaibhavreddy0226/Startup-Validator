import asyncio
import logging
import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agents, ai, db, finance, orchestrator, parsing

app = FastAPI(title="Pakka", version="0.2.0")
log = logging.getLogger("uvicorn.error")
Lang = Literal["en", "hi", "te"]
QUESTION_LIMIT = int(os.getenv("PAKKA_QUESTIONS", "14"))
RUNNING: dict = {}   # device -> (task, live project)


class Profile(BaseModel):
    woman: bool = False
    sc_st: bool = False
    age18: bool = True
    is_new: bool = True
    street_vendor: bool = False
    traditional_trade: bool = False
    tarun_repaid: bool = False
    state: str = Field(default="Telangana", max_length=60)
    town: str = Field(default="", max_length=80)


class Start(BaseModel):
    pitch: str = Field(min_length=10, max_length=6000)
    lang: Lang = "en"
    profile: Profile = Profile()
    name: str = Field(default="", max_length=80)


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class Model(BaseModel):
    model: dict


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class Language(BaseModel):
    lang: Lang


class Text(BaseModel):
    text: str = Field(max_length=300)


class Entry(BaseModel):
    kind: Literal["sale", "expense"]
    value: float = Field(gt=0, le=1e7)


class Speak(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    lang: Lang


def device_id(x_device_id: str = Header(default="")) -> str:
    if not re.fullmatch(r"[A-Za-z0-9-]{16,64}", x_device_id):
        raise HTTPException(400, "Missing or invalid device id")
    return x_device_id


_hits: dict = defaultdict(deque)


def limit(device: str = Depends(device_id)) -> str:
    """Protects API credits: per device and overall, per minute."""
    now = time.monotonic()
    for key, cap in ((device, 40), ("*", 150)):
        q = _hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= cap:
            raise HTTPException(429, "Too many requests, wait a minute")
        q.append(now)
    return device


def need_llm():
    if not ai.llm_enabled():
        raise HTTPException(503, "Add GEMINI_API_KEY to backend/.env")


def busy(device):
    entry = RUNNING.get(device)
    return bool(entry) and not entry[0].done()


def load(device) -> dict:
    p = RUNNING[device][1] if busy(device) else db.get_project(device)
    if not p:
        raise HTTPException(404, "No business yet")
    return p


def view(device, p) -> dict:
    out = {**p, "running": busy(device), "order": orchestrator.ORDER}
    if p.get("model"):
        out["result"] = orchestrator.computed(p)
    return out


def fail(exc: Exception):
    log.warning("%s", exc)
    raise HTTPException(502, "The AI did not answer. Please try again.")


async def next_question(p: dict, deeper: bool = False) -> dict:
    asked = len(p["turns"])
    user = orchestrator.about(p) + f"\nQuestions asked so far: {asked}\n\n" + orchestrator.transcript(p)
    if deeper:
        user += ("\n\nThe founder asked to go deeper. You must ask one new question about the weakest "
                 "or least tested part of this idea. Set done to false.")
    data, _ = await ai.ask(agents.interviewer(p["lang"], QUESTION_LIMIT), user)
    coverage = data.get("coverage") if isinstance(data.get("coverage"), dict) else {}
    question = str(data.get("question") or "").strip()[:600]
    done = not question or (not deeper and (data.get("done") is True or asked >= QUESTION_LIMIT + 4))
    p["coverage"] = {d: round(finance.num(coverage.get(d), 0, 0, 100)) for d in agents.DIMENSIONS}
    p["understanding"] = str(data.get("understanding", ""))[:1500]
    p["open_points"] = orchestrator._strs(data.get("open_points"), 5)
    p["current"] = None if done else {"question": question, "why": str(data.get("why", ""))[:400],
                                      "example": str(data.get("example", ""))[:300]}
    return p


@app.get("/api/config")
def config():
    return {"llm": ai.llm_enabled(), "speech": ai.speech_enabled()}


@app.get("/api/project")
def project(device: str = Depends(device_id)):
    p = RUNNING[device][1] if busy(device) else db.get_project(device)
    return {"project": view(device, p) if p else None}


@app.post("/api/start")
async def start(req: Start, device: str = Depends(limit)):
    need_llm()
    if busy(device):
        raise HTTPException(409, "Analysis is running")
    p = {"pitch": req.pitch.strip(), "lang": req.lang, "name": req.name, "profile": req.profile.model_dump(),
         "turns": [], "agents": {}, "reports": {}, "chat": [], "current": None}
    try:
        await next_question(p)
    except ai.AIError as exc:
        fail(exc)
    db.delete_all(device)
    db.save_project(device, p)
    return view(device, p)


@app.post("/api/answer")
async def answer(req: Answer, device: str = Depends(limit)):
    need_llm()
    p = load(device)
    if busy(device) or not p.get("current"):
        raise HTTPException(409, "No question is waiting")
    p["turns"].append({"question": p["current"]["question"], "answer": req.text.strip()})
    p["current"] = None
    p["agents"] = {}             # a new fact makes the earlier analysis out of date
    db.save_project(device, p)   # the answer is kept even if the AI fails
    try:
        await next_question(p)
    except ai.AIError as exc:
        fail(exc)
    db.save_project(device, p)
    return view(device, p)


@app.post("/api/continue")
async def resume(device: str = Depends(limit)):
    """Ask for another question: after a failed call, or to dig deeper after an analysis."""
    need_llm()
    p = load(device)
    if busy(device):
        raise HTTPException(409, "Analysis is running")
    try:
        await next_question(p, deeper=bool(p.get("model")))
    except ai.AIError as exc:
        fail(exc)
    db.save_project(device, p)
    return view(device, p)


@app.post("/api/analyze")
async def analyze(fresh: bool = False, device: str = Depends(limit)):
    need_llm()
    if busy(device):
        return view(device, RUNNING[device][1])
    p = load(device)
    if fresh:
        p["agents"], p["reports"] = {}, {}
        for key in ("model", "scenarios", "audit", "chief", "map"):
            p.pop(key, None)
    p.pop("error", None)
    p["current"] = None
    p["agents"] = {n: "done" if p["agents"].get(n) == "done" else "waiting" for n in orchestrator.ORDER}
    db.save_project(device, p)
    task = asyncio.create_task(orchestrator.run(device, p))
    RUNNING[device] = (task, p)
    return view(device, p)


@app.put("/api/model")
def edit_model(req: Model, device: str = Depends(device_id)):
    p = load(device)
    if busy(device) or not p.get("model"):
        raise HTTPException(409, "Nothing to edit yet")
    model = finance.clean(req.model)   # figures the founder types are their own
    if not model["offerings"]:
        raise HTTPException(422, "Keep at least one product")
    p["model"] = model
    p["edited"] = True
    if p.get("chief"):
        p["chief"]["verdict"] = orchestrator.computed(p)["verdict"]
    db.save_project(device, p)
    return view(device, p)


@app.put("/api/language")
def language(req: Language, device: str = Depends(device_id)):
    p = load(device)
    if busy(device):
        raise HTTPException(409, "Analysis is running")
    p["lang"] = req.lang
    db.save_project(device, p)
    return view(device, p)


@app.post("/api/chat")
async def chat(req: Chat, device: str = Depends(limit)):
    need_llm()
    p = load(device)
    if busy(device) or not p.get("model"):
        raise HTTPException(409, "Run the analysis first")
    c = orchestrator.computed(p)
    context = {"numbers": c["numbers"], "warnings": [f["code"] for f in c["flags"]], "model": p["model"],
               "chief": p.get("chief"), "daily_records": db.month_entries(device)[:30]}
    user = (orchestrator.about(p) + "\n\n" + orchestrator.transcript(p)
            + "\n\nANALYSIS: " + __import__("json").dumps(context, ensure_ascii=False)
            + "\n\nEARLIER CHAT: " + __import__("json").dumps(p["chat"][-8:], ensure_ascii=False)
            + "\n\nMESSAGE: " + parsing.redact(req.message))
    try:
        data, _ = await ai.ask(agents.system(agents.PARTNER, p["lang"]), user)
    except ai.AIError as exc:
        fail(exc)
    reply = {"from": "partner", "text": str(data.get("reply", ""))[:3000]}
    if isinstance(data.get("what_if"), dict):
        outcome = finance.run_scenario(p["model"], data["what_if"])
        if any(outcome["changes"].values()):
            reply["what_if"] = {**outcome, "before": c["cases"]["likely"]["profit"]}
    p = load(device)
    p["chat"] = (p["chat"] + [{"from": "me", "text": req.message}, reply])[-40:]
    db.save_project(device, p)
    return view(device, p)


@app.post("/api/message")
async def message(req: Chat, device: str = Depends(limit)):
    """Drafts a customer message. Nothing is sent from here: the founder reads it and sends it."""
    need_llm()
    p = load(device)
    user = (orchestrator.about(p) + "\n\n" + orchestrator.transcript(p)
            + "\n\nWRITE A MESSAGE FOR: " + parsing.redact(req.message))
    try:
        data, _ = await ai.ask(agents.system(agents.MESSENGER, p["lang"]), user)
    except ai.AIError as exc:
        fail(exc)
    text = str(data.get("message") or "").strip()[:1200]
    if not text:
        fail(ai.AIError("Empty message"))
    return {"message": text}


def summary(device: str) -> dict:
    p = load(device)
    if not p.get("model"):
        raise HTTPException(404, "Run the analysis first")
    r = orchestrator.computed(p)
    likely, n = r["cases"]["likely"], r["numbers"]
    rows = db.month_entries(device)
    today = db.today()
    units = sum(v for k, v, _ in rows if k == "sale")
    today_units = sum(v for k, v, d in rows if k == "sale" and d == today)
    spent = sum(v for k, v, _ in rows if k == "expense")
    price = likely["revenue"] / likely["units"] if likely["units"] else 0
    return {"today_units": today_units, "today_revenue": round(today_units * price), "month_units": units,
            "month_revenue": round(units * price), "month_spent": round(spent),
            "month_profit": round(units * n["margin_per_unit"] - likely["fixed"] - spent),
            "breakeven_units": n["breakeven_units"],
            "progress_pct": min(100, round(100 * units / n["breakeven_units"])) if n["breakeven_units"] else 0,
            "entries": len(rows)}


@app.get("/api/ledger")
def ledger(device: str = Depends(device_id)):
    return summary(device)


@app.post("/api/ledger")
def add_entry(e: Entry, device: str = Depends(device_id)):
    summary(device)
    db.add_entry(device, e.kind, e.value)
    return summary(device)


@app.delete("/api/ledger/last")
def undo(device: str = Depends(device_id)):
    db.undo_last(device)
    return summary(device)


@app.post("/api/parse-entry")
def parse_entry(req: Text):
    return {"entry": parsing.parse_entry(req.text)}


@app.delete("/api/data")
async def delete_data(device: str = Depends(device_id)):
    entry = RUNNING.pop(device, None)
    if entry:
        entry[0].cancel()
        await asyncio.gather(entry[0], return_exceptions=True)
    db.delete_all(device)
    return {"deleted": True}


@app.post("/api/stt")
async def stt(file: UploadFile = File(...), lang: Lang = Form("en"), _: str = Depends(limit)):
    if not ai.speech_enabled():
        raise HTTPException(503, "Speech service not configured")
    audio = await file.read(5_000_001)
    if len(audio) > 5_000_000:
        raise HTTPException(413, "Recording too long")
    try:
        return {"text": await ai.speech_to_text(audio, file.content_type or "audio/webm", lang)}
    except ai.AIError as exc:
        fail(exc)


@app.post("/api/tts")
async def tts(req: Speak, _: str = Depends(limit)):
    if not ai.speech_enabled():
        raise HTTPException(503, "Speech service not configured")
    try:
        return {"audio": await ai.text_to_speech(req.text, req.lang)}
    except ai.AIError as exc:
        fail(exc)


_dist = Path(os.getenv("PAKKA_STATIC", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
