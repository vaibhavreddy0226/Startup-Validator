"""Tax and registration facts that follow from the numbers. Rules checked 27 December 2026."""
from .schemes import SPECIAL_10L, gst_threshold

SOURCES = {
    "gst": "https://www.gst.gov.in",
    "composition": "https://cleartax.in/s/gst-composition-scheme",
    "presumptive": "https://csmllp.in/presumptive-taxation-under-section-58-businesses-goods-transporters-and-professionals-tax-year-2026-27/",
}
SPECIAL_75L = {"Arunachal Pradesh", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Sikkim", "Tripura", "Uttarakhand", "Himachal Pradesh"}


def taxes(kind: str, turnover: float, state: str) -> list:
    out = []
    turnover = round(turnover)

    def add(key, code, **params):
        out.append({"code": code, "params": params, "url": SOURCES[key]})

    if kind == "agriculture":
        add("gst", "tax_agri")
        return out
    goods = kind in ("goods_retail", "manufacture")
    limit = gst_threshold(state, goods)
    add("gst", "gst_above" if turnover > limit else "gst_below", turnover=turnover, limit=limit)

    if kind in ("service", "professional"):
        comp_limit, rate = 5_000_000, 6
    else:
        comp_limit = 7_500_000 if state in SPECIAL_75L or state in SPECIAL_10L else 15_000_000
        rate = 5 if kind == "restaurant" else 1
    if turnover > limit and turnover <= comp_limit:
        add("composition", "composition", rate=rate, tax=round(turnover * rate / 100))

    if kind == "professional":
        if turnover <= 5_000_000:
            add("presumptive", "presumptive_prof", income=round(turnover * 0.5))
    elif turnover <= 20_000_000:
        low, high = round(turnover * 0.06), round(turnover * 0.08)
        add("presumptive", "presumptive", low=low, high=high)
        if high <= 1_200_000:
            add("presumptive", "income_tax_nil", high=high)
    return out
