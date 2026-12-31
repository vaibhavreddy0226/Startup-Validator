"""A stand-in for Gemini so the whole team can be tested without a key.
Run as a server for browser testing:  python -m tests.fake_gemini"""
import json

QUOTE = "Batter and vegetables cost about 18 rupees per plate but vegetables get costly in summer"

MODEL = {
    "kind": "restaurant", "is_food": True, "savings": 30000, "working_days": 26, "capacity_per_month": 2600,
    "offerings": [{"name": "Millet tiffin plate", "unit": "plate", "price": {"low": 40, "likely": 45, "high": 50},
                   "units_per_month": {"low": 1300, "likely": 1700, "high": 2080}, "basis": "founder", "note": "60 to 80 a day",
                   "cost_items": [{"name": "Batter and vegetables", "amount": {"low": 16, "likely": 18, "high": 23}, "basis": "founder", "quote": QUOTE, "condition": "vegetables cost more in summer"},
                                  {"name": "Plates and packing", "amount": {"low": 2, "likely": 3, "high": 4}, "basis": "estimate"}]}],
    "monthly_costs": [{"name": "Gas", "amount": {"low": 2000, "likely": 2500, "high": 3000}, "period": "month", "basis": "estimate"},
                      {"name": "Your own minimum pay", "amount": {"low": 8000, "likely": 10000, "high": 12000}, "period": "month", "basis": "estimate"}],
    "setup_costs": [{"name": "Second-hand cart", "amount": {"low": 40000, "likely": 45000, "high": 50000}, "basis": "founder", "quote": "made-up words"}],
    "season": [1, 1, 0.9, 0.8, 0.8, 0.9, 1, 1, 1, 1.1, 1.1, 1], "season_note": "Summer is slower.",
}
REPORT = {"score": 6, "headline": "Demand looks possible but unproven", "findings": [{"title": "Office crowd", "detail": "IT park staff need quick breakfast.", "evidence": "founder"}],
          "risks": [{"risk": "Rain", "severity": "medium", "mitigation": "Tarpaulin roof"}], "actions": [{"do": "Sell 30 sample plates", "when": "this week", "cost": "₹600"}], "unknowns": ["Daily footfall"]}


def reply(system: str, user: str) -> dict:
    if "lead partner interviewing" in system:
        asked = int(user.split("Questions asked so far: ")[1].split("\n")[0])
        questions = ["When vegetables get costly in summer, what will you change in your dosa and idli?",
                     "Your mother helps only in the morning. Who runs the cart if you fall sick?"]
        return {"understanding": "A millet breakfast cart near the IT park, ₹40 to ₹50 a plate.", "coverage": {"product": 90, "unit_costs": 40 + 20 * asked},
                "question": questions[asked % 2], "why": "This decides your profit.", "example": "I would use less tomato.", "open_points": ["permits"], "done": asked >= 2}
    if "finance analyst" in system:
        return MODEL
    if "OpenStreetMap" in system:
        return {"tags": ["amenity=fast_food", "bad=tag"]}
    if "red team" in system:
        return {"scenarios": [{"name": "Tomato price doubles", "story": "Summer shortage.", "variable_cost_pct": 35, "early_warning": "Mandi rate rising", "mitigation": "Switch chutney"},
                              {"name": "IT park goes work-from-home", "story": "Fewer staff.", "units_pct": -60, "mitigation": "Second spot near bus stand"}]}
    if "auditor" in system:
        return {"corrections": [{"agent": "market", "claim": "Staff need breakfast", "problem": "No count given"}], "contradictions": [], "confidence": "medium", "why": "Few facts on demand."}
    if "business partner. You have the team" in system:
        return {"verdict": "go", "summary": "The idea can work if you prove demand first.", "strengths": ["Low price point"], "fatal_flaws": [], "conditions": ["30 paying customers in a trial"],
                "plan": [{"week": 1, "task": "Count people at the gate", "done_when": "3 mornings counted"}], "pitch": "I will sell millet breakfast near the IT park.", "open_questions": ["Permission for the spot"]}
    if "WhatsApp message" in system:
        return {"message": "Fresh millet tiffin from Monday, ₹45 a plate. Near ___."}
    if "continuing to work with them" in system:
        return {"reply": "Let us check that.", "what_if": {"fixed": 100} if "rent" in user.split("MESSAGE: ")[-1] else None}
    return dict(REPORT)


def wrap(data) -> dict:
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


if __name__ == "__main__":
    import asyncio

    import uvicorn
    from fastapi import FastAPI, Request

    server = FastAPI()

    @server.post("/v1beta/models/{name}")
    async def generate(name: str, request: Request):
        body = await request.json()
        await asyncio.sleep(0.3)
        return wrap(reply(body["systemInstruction"]["parts"][0]["text"], body["contents"][0]["parts"][0]["text"]))

    uvicorn.run(server, port=8099, log_level="warning")
