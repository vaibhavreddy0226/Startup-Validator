"""Eligibility is decided by these fixed rules, never by the language model."""
import json
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "schemes.json").read_text(encoding="utf-8"))

# GST registration thresholds (annual turnover, rupees)
GOODS_20L = {"Telangana", "Arunachal Pradesh", "Meghalaya", "Sikkim", "Uttarakhand", "Puducherry"}
SPECIAL_10L = {"Manipur", "Mizoram", "Nagaland", "Tripura"}


def gst_threshold(state: str, goods_only: bool) -> int:
    if state in SPECIAL_10L:
        return 1_000_000
    if not goods_only or state in GOODS_20L:
        return 2_000_000
    return 4_000_000


def match(profile: dict, category: str, loan: float, annual_turnover: float) -> list:
    out = []

    def add(key, status, reason, **params):
        meta = DATA["schemes"][key]
        out.append({"id": key, "status": status, "reason": reason, "params": params,
                    "checked_on": DATA["checked_on"], **meta})

    adult = profile.get("age18", True)
    new = profile.get("is_new", True)

    add("udyam", "eligible", "udyam")

    if category == "food":
        add("fssai", "eligible" if annual_turnover <= 15_000_000 else "check",
            "fssai_basic" if annual_turnover <= 15_000_000 else "fssai_state")

    if loan > 0:
        if not adult:
            add("mudra", "no", "need_adult")
        elif loan > 2_000_000:
            add("mudra", "no", "mudra_too_big")
        elif loan > 1_000_000:
            ok = profile.get("tarun_repaid", False)
            add("mudra", "check" if ok else "no", "mudra_tarunplus" if ok else "mudra_need_tarun")
        else:
            tier = "Shishu" if loan <= 50_000 else "Kishor" if loan <= 500_000 else "Tarun"
            add("mudra", "eligible", "mudra_tier", tier=tier, loan=round(loan))

        if profile.get("woman") or profile.get("sc_st"):
            if not adult:
                add("standup", "no", "need_adult")
            elif not new:
                add("standup", "no", "standup_new_only")
            elif not 1_000_000 < loan <= 10_000_000:
                add("standup", "no", "standup_amount")
            else:
                add("standup", "check", "standup_ok")

        add("pmegp", "no" if not new else "check", "pmegp_existing" if not new else "pmegp_paused")

    if profile.get("street_vendor"):
        add("svanidhi", "check" if adult else "no", "svanidhi" if adult else "need_adult")

    if profile.get("traditional_trade"):
        add("vishwakarma", "check" if adult else "no", "vishwakarma" if adult else "need_adult")

    order = {"eligible": 0, "check": 1, "no": 2}
    out.sort(key=lambda s: order[s["status"]])
    return out
