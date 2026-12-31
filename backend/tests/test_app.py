import json
import math
import random
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app import ai, finance, main, orchestrator, parsing, schemes, tax
from tests import fake_gemini

H = {"X-Device-Id": "test-device-0000000001"}
PITCH = "Millet breakfast cart near the IT park. " + fake_gemini.QUOTE + ". Call 9876543210."


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("PAKKA_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("PAKKA_OFFLINE_MAPS", "1")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(ai, "RETRY_WAITS", [0, 0, 0])
    main._hits.clear()
    main.RUNNING.clear()


class Gemini:
    def __init__(self):
        self.broken, self.calls, self.seen, self.rate_limited = {}, [], [], 0

    def __call__(self, req):
        body = json.loads(req.content)
        system, user = body["systemInstruction"]["parts"][0]["text"], body["contents"][0]["parts"][0]["text"]
        self.seen.append(user)
        self.calls.append(system)
        if self.rate_limited:
            self.rate_limited -= 1
            return httpx.Response(429)
        for marker, bad in self.broken.items():
            if marker in system:
                return bad(req)
        return httpx.Response(200, json=fake_gemini.wrap(fake_gemini.reply(system, user)))


@pytest.fixture
def gemini(monkeypatch):
    fake = Gemini()
    real = httpx.AsyncClient
    monkeypatch.setattr(ai.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(fake), **kw))
    return fake


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


def start(client):
    r = client.post("/api/start", headers=H, json={"pitch": PITCH, "profile": {"woman": True, "town": "Warangal"}})
    assert r.status_code == 200, r.text
    return r.json()


def analyse(client, query=""):
    assert client.post("/api/analyze" + query, headers=H).status_code == 200
    for _ in range(300):
        p = client.get("/api/project", headers=H).json()["project"]
        if not p["running"]:
            return p
        time.sleep(0.02)
    raise AssertionError("analysis never finished")


def test_questions_follow_the_idea_and_keep_every_word(client, gemini):
    p = start(client)
    assert "summer" in p["current"]["question"]
    long_answer = "About 16 to 23 rupees, more in summer, and only if I buy from the mandi early. " * 20
    p = client.post("/api/answer", headers=H, json={"text": long_answer}).json()
    assert p["turns"][0]["answer"] == long_answer.strip()
    assert long_answer.strip() in gemini.seen[-1]          # nothing is trimmed before the AI reads it
    assert "9876543210" not in "".join(gemini.seen)        # phone numbers never leave the server


def test_full_team(client, gemini):
    start(client)
    p = analyse(client)
    assert all(v == "done" for v in p["agents"].values()), p.get("error")
    assert set(p["reports"]) == {"market", "competition", "operations", "legal", "marketing"}
    names = [s.get("name") for s in p["result"]["stress"]]
    assert "Tomato price doubles" in names and len(names) == 8
    setup = p["model"]["setup_costs"][0]
    assert setup["basis"] == "estimate"                    # invented quote was caught
    assert p["model"]["offerings"][0]["cost_items"][0]["basis"] == "founder"
    assert p["chief"]["verdict"] == p["result"]["verdict"] == "fix"   # AI said "go"; the calculator wins


def test_one_broken_agent_then_retry_only_that_one(client, gemini):
    start(client)
    gemini.broken["operations expert"] = lambda r: httpx.Response(200, json=fake_gemini.wrap("sorry, no"))
    p = analyse(client)
    assert p["agents"]["operations"] == "failed" and p["agents"]["chief"] == "done"
    gemini.broken.clear()
    gemini.calls.clear()
    p = analyse(client)
    assert p["agents"]["operations"] == "done" and len(gemini.calls) == 3   # it, auditor, chief


@pytest.mark.parametrize("bad", [
    lambda r: httpx.Response(500), lambda r: httpx.Response(200, json={}), lambda r: httpx.Response(200, text="<html>"),
    lambda r: httpx.Response(200, json=fake_gemini.wrap("[1,2]")), lambda r: httpx.Response(403),
    lambda r: httpx.Response(200, json={"candidates": [{"content": None}]}),
    lambda r: httpx.Response(200, json=fake_gemini.wrap({"offerings": "none"}))])
def test_finance_outage_stops_cleanly(client, gemini, bad):
    start(client)
    gemini.broken["finance analyst"] = bad
    p = analyse(client)
    assert p["agents"]["finance"] == "failed" and p["agents"]["market"] == "waiting" and p["error"]


def test_wrong_shapes_everywhere_do_not_crash(client, gemini):
    start(client)
    junk = {"score": "high", "findings": "x", "risks": [1, None], "verdict": 7, "scenarios": [{"units_pct": "a lot"}],
            "plan": {}, "corrections": 3, "coverage": []}
    for marker in ("market and customer", "red team", "auditor", "business partner. You have"):
        gemini.broken[marker] = lambda r: httpx.Response(200, json=fake_gemini.wrap(junk))
    p = analyse(client)
    assert all(v == "done" for v in p["agents"].values()), p.get("error")
    assert p["reports"]["market"]["score"] == 5 and p["chief"]["verdict"] == "fix"


def test_rate_limit_is_waited_out(client, gemini):
    start(client)
    gemini.rate_limited = 2
    assert all(v == "done" for v in analyse(client)["agents"].values())


def test_answer_is_kept_when_ai_fails(client, gemini):
    start(client)
    gemini.broken["lead partner"] = lambda r: httpx.Response(503)
    assert client.post("/api/answer", headers=H, json={"text": "I buy at the mandi"}).status_code == 502
    p = client.get("/api/project", headers=H).json()["project"]
    assert p["turns"][-1]["answer"] == "I buy at the mandi"
    gemini.broken.clear()
    assert client.post("/api/continue", headers=H).json()["current"]


def test_edit_chat_ledger_delete(client, gemini):
    start(client)
    p = analyse(client)
    model = p["model"]
    model["offerings"][0]["price"] = {"low": 10, "likely": 10, "high": 10}
    p = client.put("/api/model", headers=H, json={"model": model}).json()
    assert p["result"]["verdict"] == "stop" and p["chief"]["verdict"] == "stop" and p["edited"]
    p = client.post("/api/chat", headers=H, json={"message": "what if rent doubles?"}).json()
    w = p["chat"][-1]["what_if"]
    assert w["profit"] < w["before"]
    s = client.post("/api/ledger", headers=H, json={"kind": "sale", "value": 40}).json()
    assert s["today_units"] == 40
    client.delete("/api/data", headers=H)
    assert client.get("/api/project", headers=H).json()["project"] is None


def test_delete_while_agents_are_working(client, gemini):
    start(client)
    client.post("/api/analyze", headers=H)
    assert client.delete("/api/data", headers=H).status_code == 200
    time.sleep(0.2)
    assert client.get("/api/project", headers=H).json()["project"] is None


def test_bad_requests(client, gemini, monkeypatch):
    assert client.get("/api/project").status_code == 400
    assert client.post("/api/start", headers=H, json={"pitch": "x"}).status_code == 422
    assert client.post("/api/start", headers=H, json={"pitch": "a" * 7000}).status_code == 422
    assert client.post("/api/answer", headers=H, json={"text": "hi"}).status_code == 404
    monkeypatch.delenv("GEMINI_API_KEY")
    assert client.post("/api/start", headers=H, json={"pitch": PITCH}).status_code == 503


# ---------- money maths ----------

def simple(price=70, cost=56, fixed=6000, units=500, setup=25000, savings=15000):
    item = lambda v: {"name": "c", "amount": v, "basis": "founder"}
    return finance.clean({"offerings": [{"name": "tiffin", "price": price, "units_per_month": units, "cost_items": [item(cost)]}],
                          "monthly_costs": [item(fixed)], "setup_costs": [item(setup)], "savings": savings})


def test_known_numbers():
    r = finance.analyse(simple())
    assert r["numbers"]["breakeven_units"] == 429 and r["cases"]["likely"]["profit"] == 1000
    assert finance.analyse(simple(price=80))["numbers"]["breakeven_units"] == 250
    assert round(finance.emi(100000)) == 3321


def test_ranges_and_periods():
    assert finance.rng({"low": 50, "high": 40}) == {"low": 40, "likely": 45, "high": 50}
    m = simple()
    m["monthly_costs"][0].update(amount=finance.rng(100), period="day")
    assert finance.analyse(m)["cases"]["likely"]["fixed"] == 2600


def test_capacity_and_season_and_credit():
    m = simple()
    m["capacity_per_month"] = 100
    r = finance.analyse(m)
    assert r["cases"]["likely"]["units"] == 100 and "OVER_CAPACITY" in [f["code"] for f in r["flags"]]
    cash, slow = simple(), simple()
    slow["credit_days"] = 30
    assert finance.simulate(slow)["lowest_cash"] < finance.simulate(cash)["lowest_cash"]


def test_worse_inputs_never_give_better_results():
    m = simple(price=100, cost=40)
    base = finance.run_scenario(m, {})["profit"]
    for change in ({"price": -20}, {"variable": 30}, {"fixed": 50}, {"units": -40}):
        assert finance.run_scenario(m, change)["profit"] < base


def junk(depth=0):
    pick = [None, True, -5, 0, 1e308, float("inf"), float("nan"), 10**400, "12,000", "abc", "", [], {}, 40]
    if depth < 2 and random.random() < 0.4:
        keys = ("low", "likely", "high", "price", "amount", "cost_items", "name", "period", "units_per_month")
        return {random.choice(keys): junk(depth + 1) for _ in range(4)}
    return random.choice(pick)


def test_fuzz_the_calculator():
    random.seed(7)
    for _ in range(1500):
        raw = {k: ([junk() for _ in range(3)] if random.random() < 0.7 else junk()) for k in
               ("offerings", "monthly_costs", "setup_costs", "season", "savings", "capacity_per_month", "credit_days", "kind")}
        if random.random() < 0.6:
            raw["offerings"] = [{"price": junk(), "units_per_month": junk(), "cost_items": [{"amount": junk()}]}]
        model = finance.clean(raw, "words")
        result = finance.analyse(model, random.randint(1, 12))
        result["stress"] = finance.stress(model, [{"units_pct": junk(), "months_closed": junk()}])
        json.dumps(result, allow_nan=False)
        assert result["verdict"] in ("go", "fix", "stop")
        assert all(math.isfinite(m["cash"]) for m in result["cases"]["worst"]["months"])


def test_tax_rules():
    codes = lambda *a: [x["code"] for x in tax.taxes(*a)]
    assert codes("goods_retail", 2_500_000, "Telangana")[:2] == ["gst_above", "composition"]
    assert codes("goods_retail", 2_500_000, "Karnataka")[0] == "gst_below"
    assert "income_tax_nil" in codes("restaurant", 900_000, "Telangana")
    assert codes("agriculture", 1, "Bihar") == ["tax_agri"]
    assert codes("professional", 900_000, "Delhi")[-1] == "presumptive_prof"


def test_schemes():
    base = {"woman": True, "is_new": True, "age18": True}
    ids = {s["id"]: s for s in schemes.match(base, "food", 30000, 400000)}
    assert ids["mudra"]["params"]["tier"] == "Shishu" and "fssai" in ids and "gst" not in ids
    assert {s["id"]: s["status"] for s in schemes.match(base, "retail", 1_500_000, 1)}["standup"] == "check"


def test_reply_parsing_and_numbers():
    assert ai.extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        ai.extract_json("nothing here")
    for text, value in [("दो सौ छप्पन", 256), ("ఐదు వేలు", 5000), ("one plate 70 rupees", 70)]:
        assert parsing.parse_number(text) == value
    assert parsing.parse_entry("300 ఖర్చు") == {"kind": "expense", "value": 300}


def test_long_transcript_is_complete():
    p = {"pitch": "idea " * 500, "turns": [{"question": "q", "answer": "about 40 to 50, more in summer"}]}
    assert orchestrator.transcript(p).endswith("about 40 to 50, more in summer")


def test_new_answer_marks_analysis_old_and_message_is_drafted(client, gemini):
    start(client)
    analyse(client)
    for _ in range(3):
        client.post("/api/answer", headers=H, json={"text": "ok"})
    analyse(client, "?fresh=true")
    assert client.post("/api/continue", headers=H).json()["current"]   # dig deeper always asks
    p = client.post("/api/answer", headers=H, json={"text": "The rent is 3000"}).json()
    assert p["agents"] == {}
    assert "millet" in client.post("/api/message", headers=H, json={"message": "opening day"}).json()["message"]
