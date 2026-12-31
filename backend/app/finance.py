"""All money maths. The agents only propose the cost structure; code cleans it and calculates."""
import math

LOAN_RATE, LOAN_MONTHS = 0.12, 36
PER_MONTH = {"day": None, "week": 52 / 12, "month": 1, "year": 1 / 12}
CASES = ("worst", "likely", "best")


def num(x, default=0.0, lo=0.0, hi=1e10):
    try:
        v = float(str(x).replace(",", "")) if isinstance(x, str) else float(x)
    except (TypeError, ValueError, OverflowError):
        return default
    if not math.isfinite(v):
        return default
    return min(max(v, lo), hi)


def rng(x):
    """Accepts a number or {low, likely, high}. Ranges like '40 to 50' stay ranges."""
    if isinstance(x, dict):
        given = [num(x.get(k), None) for k in ("low", "likely", "high")]
        present = sorted(v for v in given if v is not None)
        if not present:
            return {"low": 0.0, "likely": 0.0, "high": 0.0}
        likely = given[1] if given[1] is not None else sum(present) / len(present)
        low, high = present[0], present[-1]
        return {"low": low, "likely": min(max(likely, low), high), "high": high}
    v = num(x)
    return {"low": v, "likely": v, "high": v}


def _text(x, limit=200):
    return str(x or "")[:limit]


def _list(x, limit=40):
    return [i for i in x if isinstance(i, dict)][:limit] if isinstance(x, list) else []


def _item(i):
    return {"name": _text(i.get("name"), 80), "amount": rng(i.get("amount")),
            "period": i.get("period") if str(i.get("period")) in PER_MONTH else "month",
            "basis": "founder" if i.get("basis") == "founder" else "estimate",
            "quote": _text(i.get("quote"), 300), "condition": _text(i.get("condition"), 200)}


def _norm(s):
    return "".join(ch for ch in s.lower() if ch.isalnum())


def clean(raw: dict, transcript: str = "") -> dict:
    """Never trusts the agent: bad types become safe values, and 'founder said' must be provable."""
    raw = raw if isinstance(raw, dict) else {}
    said = _norm(transcript)

    def checked(item):
        if item["basis"] == "founder" and said and (not item["quote"] or _norm(item["quote"]) not in said):
            item["basis"] = "estimate"
        return item

    offerings = []
    for o in _list(raw.get("offerings"), 12):
        offerings.append({"name": _text(o.get("name"), 80), "unit": _text(o.get("unit"), 40),
                          "price": rng(o.get("price")), "units_per_month": rng(o.get("units_per_month")),
                          "basis": "founder" if o.get("basis") == "founder" else "estimate",
                          "note": _text(o.get("note"), 300),
                          "cost_items": [checked(_item(i)) for i in _list(o.get("cost_items"), 20)]})
    season = raw.get("season")
    season = [num(v, 1.0, 0.0, 3.0) for v in season] if isinstance(season, list) and len(season) == 12 else [1.0] * 12
    kinds = ("goods_retail", "manufacture", "restaurant", "service", "professional", "agriculture")
    return {
        "offerings": offerings,
        "monthly_costs": [checked(_item(i)) for i in _list(raw.get("monthly_costs"))],
        "setup_costs": [checked(_item(i)) for i in _list(raw.get("setup_costs"))],
        "savings": num(raw.get("savings")),
        "working_days": num(raw.get("working_days"), 26, 1, 31),
        "capacity_per_month": num(raw.get("capacity_per_month")),
        "credit_days": num(raw.get("credit_days"), 0, 0, 180),
        "season": season,
        "season_note": _text(raw.get("season_note"), 400),
        "kind": raw.get("kind") if str(raw.get("kind")) in kinds else "goods_retail",
        "is_food": raw.get("is_food") is True,
    }


def monthly(item, case, days):
    amount = item["amount"][{"worst": "high", "likely": "likely", "best": "low"}[case]]
    factor = PER_MONTH[item["period"]]
    return amount * (days if factor is None else factor)


def base(model, case):
    """One month at full speed."""
    down, up = {"worst": ("low", "high"), "likely": ("likely", "likely"), "best": ("high", "low")}[case]
    units = revenue = variable = 0.0
    for o in model["offerings"]:
        q = o["units_per_month"][down]
        units += q
        revenue += q * o["price"][down]
        variable += q * sum(i["amount"][up] for i in o["cost_items"])
    cap = model["capacity_per_month"]
    if cap and units > cap:
        scale = cap / units
        units, revenue, variable = cap, revenue * scale, variable * scale
    fixed = sum(monthly(i, case, model["working_days"]) for i in model["monthly_costs"])
    setup = sum(i["amount"][up] for i in model["setup_costs"])
    return {"units": units, "revenue": revenue, "variable": variable, "fixed": fixed, "setup": setup}


def emi(principal, rate=LOAN_RATE, months=LOAN_MONTHS):
    if principal <= 0:
        return 0.0
    r = rate / 12
    return principal * r / (1 - (1 + r) ** -months)


def simulate(model, case="likely", start_month=1, price=0.0, variable=0.0, fixed=0.0, units=0.0,
             one_time=0.0, closed_months=0):
    """Changes are percentages. Returns the monthly picture and 12 months of cash."""
    b = base(model, case)
    f_price, f_var = max(0, 1 + price / 100), max(0, 1 + variable / 100)
    f_fix, f_units = max(0, 1 + fixed / 100), max(0, 1 + units / 100)
    q, cap = b["units"] * f_units, model["capacity_per_month"]
    if cap:
        q = min(q, cap)
    share = q / b["units"] if b["units"] else 0
    revenue, var_cost = b["revenue"] * share * f_price, b["variable"] * share * f_var
    fix = b["fixed"] * f_fix
    cash = model["savings"] - b["setup"] - one_time
    lowest, months, held, total = min(cash, 0), [], 0.0, 0.0
    closed_from = 4  # a disruption usually hits after the start-up months
    for m in range(12):
        ramp = (0.4, 0.6, 0.8)[m] if m < 3 else 1.0
        season = model["season"][(start_month - 1 + m) % 12]
        level = ramp * season
        if cap and b["units"]:
            level = min(level, cap / max(q, 1e-9))
        if closed_from <= m < closed_from + closed_months:
            level = 0
        profit = (revenue - var_cost) * level - fix
        owed = revenue * level * min(model["credit_days"], 180) / 30  # money customers still owe
        cash += profit - (owed - held)
        held = owed
        total += profit
        lowest = min(lowest, cash)
        months.append({"month": (start_month - 1 + m) % 12 + 1, "profit": round(profit), "cash": round(cash)})
    return {"revenue": round(revenue), "variable": round(var_cost), "fixed": round(fix),
            "profit": round(revenue - var_cost - fix), "units": round(q), "setup": round(b["setup"] + one_time),
            "lowest_cash": round(lowest), "year_profit": round(total), "months": months}


def analyse(model: dict, start_month: int = 1) -> dict:
    cases = {c: simulate(model, c, start_month) for c in CASES}
    likely = cases["likely"]
    contribution = likely["revenue"] - likely["variable"]
    units = likely["units"]
    margin_unit = contribution / units if units else 0
    breakeven = math.ceil(likely["fixed"] / margin_unit - 1e-9) if margin_unit > 0 else None
    gap = max(0.0, -likely["lowest_cash"])
    loan = gap + likely["fixed"] if gap else 0.0
    instalment = emi(loan)
    profit = likely["profit"]

    def pct(x):
        return max(0, min(100, round(100 * x)))

    n = {
        "units": units, "margin_per_unit": round(margin_unit, 2), "breakeven_units": breakeven,
        "loan_needed": round(loan), "emi": round(instalment), "profit_after_emi": round(profit - instalment),
        "loan_rate_pct": round(LOAN_RATE * 100), "loan_months": LOAN_MONTHS,
        "payback_months": math.ceil(likely["setup"] / profit) if profit > 0 and likely["setup"] else None,
        "annual_turnover": likely["revenue"] * 12,
        "can_fall": {"sales_pct": pct(profit / contribution) if contribution > 0 else 0,
                     "price_pct": pct(profit / likely["revenue"]) if likely["revenue"] else 0,
                     "cost_rise_pct": max(0, round(100 * profit / likely["variable"])) if likely["variable"] else None},
    }
    items = [i for o in model["offerings"] for i in o["cost_items"]] + model["monthly_costs"] + model["setup_costs"]
    n["estimated_items"] = sum(i["basis"] == "estimate" for i in items)
    n["total_items"] = len(items)

    flags = []

    def flag(code, severity, **params):
        flags.append({"code": code, "severity": severity, "params": params})

    complete = bool(model["offerings"]) and likely["revenue"] > 0
    if not complete:
        flag("NO_SALES_DATA", "fix")
    else:
        for o in model["offerings"]:
            cost = sum(i["amount"]["likely"] for i in o["cost_items"])
            if o["price"]["likely"] <= cost:
                flag("LOSS_PER_UNIT", "stop", name=o["name"], price=round(o["price"]["likely"]), cost=round(cost))
        if profit <= 0:
            flag("BELOW_BREAKEVEN", "stop", units=units, breakeven=breakeven or 0)
        elif cases["worst"]["profit"] < 0:
            flag("WORST_CASE_LOSS", "fix", loss=-cases["worst"]["profit"])
        if loan and profit > 0 and profit <= instalment:
            flag("LOAN_UNAFFORDABLE", "fix", emi=round(instalment), profit=profit)
    cap = model["capacity_per_month"]
    wanted = sum(o["units_per_month"]["likely"] for o in model["offerings"])
    if cap and wanted > cap:
        flag("OVER_CAPACITY", "fix", wanted=round(wanted), capacity=round(cap))
    if items and n["estimated_items"] > len(items) / 2:
        flag("MOSTLY_GUESSES", "fix", guesses=n["estimated_items"], total=len(items))

    verdict = "stop" if any(f["severity"] == "stop" for f in flags) else "fix" if flags else "go"
    return {"cases": cases, "numbers": n, "flags": flags, "verdict": verdict, "complete": complete}


# Tried on every business, on top of the scenarios the stress agent writes for this idea.
STANDARD = [("sales_half", {"units": -50}), ("cost_up", {"variable": 30}), ("price_cut", {"price": -20}),
            ("rent_up", {"fixed": 25}), ("closed", {"closed_months": 1}),
            ("all_bad", {"units": -30, "variable": 20, "price": -10})]


def run_scenario(model, changes, start_month=1):
    safe = {k: num(changes.get(k), 0, -100, 1000) for k in ("price", "variable", "fixed", "units")}
    safe["one_time"] = num(changes.get("one_time"))
    safe["closed_months"] = int(num(changes.get("closed_months"), 0, 0, 8))
    normal = simulate(model, "likely", start_month)
    hit = simulate(model, "likely", start_month, **safe)
    extra_cash = max(0, normal["lowest_cash"] - hit["lowest_cash"])
    state = "breaks" if hit["profit"] <= 0 else "strained" if hit["profit"] < 0.5 * normal["profit"] or extra_cash > normal["fixed"] else "survives"
    return {"changes": safe, "profit": hit["profit"], "year_profit": hit["year_profit"],
            "extra_cash_needed": extra_cash, "state": state}


def stress(model, scenarios, start_month=1):
    out = [{"id": key, "standard": True, **run_scenario(model, ch, start_month)} for key, ch in STANDARD]
    for s in _list(scenarios, 14):
        changes = {"price": s.get("price_pct"), "variable": s.get("variable_cost_pct"), "fixed": s.get("fixed_cost_pct"),
                   "units": s.get("units_pct"), "one_time": s.get("one_time_cost"), "closed_months": s.get("months_closed")}
        out.append({"standard": False, "name": _text(s.get("name"), 120), "story": _text(s.get("story"), 500),
                    "mitigation": _text(s.get("mitigation"), 500), "warning": _text(s.get("early_warning"), 300),
                    **run_scenario(model, changes, start_month)})
    return out
