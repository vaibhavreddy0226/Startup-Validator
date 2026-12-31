"""Runs the team: finance first, specialists together, then red team, auditor and chief partner."""
import asyncio
import json
from datetime import datetime

from . import agents, ai, db, finance, osm, parsing, schemes, tax

ORDER = ["finance", "market", "competition", "operations", "legal", "marketing", "stress", "verifier", "chief"]
MAP_PROMPT = """Give OpenStreetMap tags that would find direct competitors of this business.
Only keys amenity, shop, craft, office, leisure. JSON: {"tags":["shop=tailor"]}"""


def transcript(p: dict) -> str:
    lines = ["FOUNDER'S PITCH: " + p["pitch"]]
    for turn in p["turns"]:
        lines += ["QUESTION: " + turn["question"], "ANSWER: " + turn["answer"]]
    return parsing.redact("\n".join(lines))


def about(p: dict) -> str:
    pr = p["profile"]
    tags = [k for k in ("woman", "sc_st", "street_vendor", "traditional_trade") if pr.get(k)]
    return (f"State: {pr.get('state')}. Town/area: {parsing.redact(pr.get('town', ''))}. "
            f"New business: {pr.get('is_new')}. Founder: {', '.join(tags) or 'no special category given'}.")


def _strs(x, n=8):
    return [str(i)[:600] for i in x][:n] if isinstance(x, list) else []


def _dicts(x, keys, n=8):
    return [{k: str(i.get(k, ""))[:700] for k in keys} for i in x if isinstance(i, dict)][:n] if isinstance(x, list) else []


def tidy_report(d: dict) -> dict:
    return {"score": round(finance.num(d.get("score"), 5, 0, 10)), "headline": str(d.get("headline", ""))[:300],
            "findings": _dicts(d.get("findings"), ("title", "detail", "evidence")),
            "risks": _dicts(d.get("risks"), ("risk", "severity", "mitigation")),
            "actions": _dicts(d.get("actions"), ("do", "when", "cost")), "unknowns": _strs(d.get("unknowns"))}


def tidy_chief(d: dict, floor: str) -> dict:
    rank = {"go": 0, "fix": 1, "stop": 2}
    verdict = str(d.get("verdict")) if str(d.get("verdict")) in rank else floor
    if rank[verdict] < rank[floor]:
        verdict = floor  # the calculator outranks an optimistic agent
    return {"verdict": verdict, "summary": str(d.get("summary", ""))[:1500], "strengths": _strs(d.get("strengths")),
            "fatal_flaws": _strs(d.get("fatal_flaws")), "conditions": _strs(d.get("conditions")),
            "plan": _dicts(d.get("plan"), ("week", "task", "done_when"), 12),
            "pitch": str(d.get("pitch", ""))[:1500], "open_questions": _strs(d.get("open_questions"))}


def computed(p: dict) -> dict:
    """Everything derived from the cost model. Re-run whenever the founder edits a figure."""
    month = datetime.now(db.IST).month % 12 + 1  # plans start next month
    model = p["model"]
    result = finance.analyse(model, month)
    result["stress"] = finance.stress(model, p.get("scenarios", []), month)
    result["taxes"] = tax.taxes(model["kind"], result["numbers"]["annual_turnover"], p["profile"]["state"])
    category = "food" if model["is_food"] else "services" if model["kind"] in ("service", "professional") else "retail"
    result["schemes"] = schemes.match(p["profile"], category, result["numbers"]["loan_needed"],
                                      result["numbers"]["annual_turnover"])
    return result


async def run(device: str, p: dict):
    """p is updated in place and saved after every step, so the screen shows real progress
    and a retry only repeats the agents that failed."""
    status, reports, lang = p["agents"], p["reports"], p["lang"]
    talk = transcript(p)
    brief = about(p) + "\n\n" + talk

    def save():
        db.save_project(device, p)

    async def step(name, work):
        if status.get(name) == "done":
            return True
        status[name] = "working"
        save()
        try:
            await work()
            status[name] = "done"
        except ai.AIError as exc:
            status[name] = "failed"
            p["error"] = str(exc)
        except Exception as exc:  # a broken reply must not stop the other agents
            status[name] = "failed"
            p["error"] = f"{name}: {type(exc).__name__}"
        save()
        return status[name] == "done"

    async def do_finance():
        data, _ = await ai.ask(agents.finance_prompt(lang), brief)
        model = finance.clean(data, talk)
        if not model["offerings"]:
            raise ai.AIError("Finance agent returned no products")
        p["model"] = model
        p["model_version"] = p.get("model_version", 0) + 1

    if not await step("finance", do_finance):
        for name in ORDER[1:]:
            status[name] = "waiting"
        return save()

    def facts():
        c = computed(p)
        return json.dumps({"calculated": c["numbers"], "cases": {k: {x: v[x] for x in ("revenue", "profit", "lowest_cash")}
                           for k, v in c["cases"].items()}, "warnings": [f["code"] for f in c["flags"]],
                           "cost_model": p["model"]}, ensure_ascii=False), c

    numbers, _ = facts()

    def specialist(name):
        async def work():
            extra, grounded = "", False
            if name == "competition":
                try:
                    tags, _ = await ai.ask(agents.system(MAP_PROMPT, "en"), brief)
                    p["map"] = await osm.nearby(p["profile"].get("town", ""), tags.get("tags"))
                except ai.AIError:
                    p["map"] = {"available": False}
                extra = "\n\nMAP DATA: " + json.dumps(p["map"], ensure_ascii=False)
                grounded = bool(__import__("os").getenv("GEMINI_GROUNDING"))  # needs a paid Gemini key
            prompt = agents.system(agents.SPECIALISTS[name] + "\n" + agents.REPORT_SHAPE, lang)
            user = f"{brief}\n\nNUMBERS: {numbers}{extra}"
            try:
                data, sources = await ai.ask(prompt, user, grounded)
            except ai.AIError:
                if not grounded:
                    raise
                data, sources = await ai.ask(prompt, user)
            reports[name] = {**tidy_report(data), "sources": sources}
        return step(name, work)

    if any(status.get(n) != "done" for n in agents.SPECIALISTS):
        status["verifier"] = status["chief"] = "waiting"  # they must see any report that was missing
    await asyncio.gather(*(specialist(n) for n in agents.SPECIALISTS))

    async def do_stress():
        data, _ = await ai.ask(agents.system(agents.STRESS, lang), f"{brief}\n\nNUMBERS: {numbers}")
        if not isinstance(data.get("scenarios"), list) or not data["scenarios"]:
            raise ai.AIError("Red team returned no scenarios")
        p["scenarios"] = data["scenarios"][:14]

    await step("stress", do_stress)
    numbers, result = facts()
    team = json.dumps(reports, ensure_ascii=False)

    async def do_verify():
        data, _ = await ai.ask(agents.system(agents.VERIFIER, lang), f"{brief}\n\nNUMBERS: {numbers}\n\nREPORTS: {team}")
        p["audit"] = {"corrections": _dicts(data.get("corrections"), ("agent", "claim", "problem")),
                      "contradictions": _strs(data.get("contradictions")),
                      "confidence": str(data.get("confidence", ""))[:10], "why": str(data.get("why", ""))[:600]}

    await step("verifier", do_verify)

    async def do_chief():
        stress = [{k: s.get(k) for k in ("id", "name", "state", "profit")} for s in result["stress"]]
        data, _ = await ai.ask(agents.system(agents.CHIEF, lang),
                               f"{brief}\n\nNUMBERS: {numbers}\n\nREPORTS: {team}\n\nSTRESS: {json.dumps(stress, ensure_ascii=False)}"
                               f"\n\nAUDIT: {json.dumps(p.get('audit'), ensure_ascii=False)}")
        p["chief"] = tidy_chief(data, result["verdict"])

    await step("chief", do_chief)
    if all(status.get(n) == "done" for n in ORDER):
        p.pop("error", None)
    save()
