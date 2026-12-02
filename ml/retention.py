"""Retention actions for one customer, and the retention picture of a region.

How an action is chosen (transparent, so every suggestion can be explained):
1. The customer's SHAP values are added up per REASON (9 groups, e.g. "Late recharge").
   Adding them up matters because related features (inactive days, active-day share) split the influence.
2. A reason counts only if it raises THIS customer's risk AND the customer's own values show it
   (nobody with a good network is offered a network fix).
3. Reasons are ordered by their influence on this customer, so the first action differs per customer.
4. The action text depends on the customer's values, plan type, spend and telecom circle.
5. The risk level decides HOW the customer is contacted (call, message or nothing).

Actions are SUGGESTIONS. Their effect on churn has not been measured (that needs an A/B test).
"""

import math

import pandas as pd

from ml.business import HIGH_VALUE_ARPU
from ml.features import add_engineered_features

# Reason -> model features that belong to it. Operator, circle and plan type are left out:
# they influence the model, but nobody can "fix" them for a customer.
REASONS = {
    "Late recharge": ["days_since_last_recharge", "recharge_delay_ratio"],
    "Spending less": ["recharge_amount_change_pct", "recharge_frequency_change_pct",
                      "recharge_frequency_per_month", "avg_recharge_amount", "arpu"],
    "Price increase": ["tariff_hike_exposure_pct"],
    "Usage dropping": ["usage_change_pct", "data_usage_gb_per_month", "call_minutes_per_month", "sms_per_month"],
    "SIM inactive": ["inactive_days_last_30", "activity_ratio", "days_since_last_usage"],
    "Network problems": ["call_drop_rate_pct", "signal_strength_dbm", "internet_speed_mbps", "network_issue_score"],
    "Complaints": ["complaints_last_90d", "customer_service_calls_90d"],
    "Second SIM": ["has_secondary_sim"],
    "New customer": ["tenure_months"],
}
NO_REASON = "No single clear reason"
MIN_INFLUENCE = 0.05      # log-odds; smaller influences are too weak to act on
MAX_ACTIONS = 3
CLEAR_DIFFERENCE_Z = 3.0  # strict, because hundreds of region/reason pairs are compared
MIN_EXPECTED = 5          # a reason needs at least this many expected customers to be compared fairly

# What suits each plan type (no invented prices).
RECHARGE_OFFER = {"budget": "a low-cost validity pack", "data_heavy": "a high-data pack",
                  "voice_heavy": "an unlimited-calling pack", "balanced": "a combined data and calling pack"}
USAGE_OFFER = {"budget": "a small free data trial", "data_heavy": "a free data booster",
               "voice_heavy": "bonus calling minutes", "balanced": "bonus data and calling minutes"}


# A number from the customer's values; missing measurements become the given default.
def _num(values: dict, key: str, default: float = 0.0) -> float:
    value = values.get(key)
    return default if value is None or value != value else float(value)


# The customer's own values must confirm a reason before we act on it.
def _is_confirmed(reason: str, v: dict) -> bool:
    return {
        "Late recharge": _num(v, "days_since_last_recharge") >= 30 or _num(v, "recharge_delay_ratio") >= 1.3,
        "Spending less": _num(v, "recharge_amount_change_pct") <= -10 or _num(v, "recharge_frequency_change_pct") <= -15,
        "Price increase": _num(v, "tariff_hike_exposure_pct") > 0,
        "Usage dropping": _num(v, "usage_change_pct") <= -10,
        "SIM inactive": _num(v, "inactive_days_last_30") >= 5,
        "Network problems": bool(_network_issues(v)),
        "Complaints": _num(v, "complaints_last_90d") >= 1 or _num(v, "customer_service_calls_90d") >= 3,
        "Second SIM": _num(v, "has_secondary_sim") == 1,
        "New customer": _num(v, "tenure_months", 99) <= 6,
    }[reason]


# This customer's network problems, worst first, as (short name, readable value).
def _network_issues(v: dict) -> list[tuple[str, str]]:
    drops, signal, speed = _num(v, "call_drop_rate_pct"), _num(v, "signal_strength_dbm", -85), _num(v, "internet_speed_mbps", 20)
    issues = [((drops - 3) / 3, "call drops", f"{drops:.1f}% of calls drop"),
              ((-95 - signal) / 10, "weak signal", f"signal {signal:.0f} dBm"),
              ((8 - speed) / 4, "slow internet", f"internet {speed:.1f} Mbps")]
    return [(name, text) for severity, name, text in sorted(issues, reverse=True) if severity >= 0]


# Reasons that raise this customer's risk and are confirmed by their values, strongest first.
def ranked_reasons(values: dict, contributions: dict) -> list[str]:
    influence = {r: sum(contributions.get(f, 0.0) for f in features) for r, features in REASONS.items()}
    active = [r for r, score in influence.items() if score >= MIN_INFLUENCE and _is_confirmed(r, values)]
    return sorted(active, key=lambda r: -influence[r])


# The action and its explanation for one reason, written with the customer's own values.
def _action_for(reason: str, v: dict, arpu: float, region: dict | None) -> tuple[str, str]:
    plan, circle = v.get("plan_type") or "balanced", v.get("circle") or "this region"
    if reason == "Late recharge":
        days = _num(v, "days_since_last_recharge")
        usual = 30 / max(_num(v, "recharge_frequency_per_month", 1), 0.1)
        kind = "Win-back recharge" if days >= 60 else "Recharge reminder"
        return (f"{kind} with {RECHARGE_OFFER.get(plan, RECHARGE_OFFER['balanced'])}",
                f"{days:.0f} days since the last recharge; this customer usually recharges every {usual:.0f} days.")
    if reason == "Spending less":
        change = min(_num(v, "recharge_amount_change_pct"), _num(v, "recharge_frequency_change_pct"))
        action = ("Loyalty benefit on the current plan" if arpu >= HIGH_VALUE_ARPU
                  else "Move to a smaller plan that fits the budget")
        return action, f"Recharges are down {abs(change):.0f}% compared with earlier months (spends about Rs {arpu:.0f} a month)."
    if reason == "Price increase":
        return ("Price-protection offer: keep the old price for a while",
                f"The plan price went up {_num(v, 'tariff_hike_exposure_pct'):.0f}% in the last 90 days.")
    if reason == "Usage dropping":
        return (f"Offer {USAGE_OFFER.get(plan, USAGE_OFFER['balanced'])}",
                f"Usage fell {abs(_num(v, 'usage_change_pct')):.0f}% compared with earlier months.")
    if reason == "SIM inactive":
        days = _num(v, "inactive_days_last_30")
        offer = USAGE_OFFER.get(plan, USAGE_OFFER["balanced"])
        if _num(v, "has_secondary_sim") == 1:
            return (f"Win usage back from the second SIM with {offer}",
                    f"Inactive on {days:.0f} of the last 30 days while another operator's SIM is also in use.")
        if days >= 15:
            return ("Ask whether this is still the main number, then re-activate",
                    f"The SIM was inactive on {days:.0f} of the last 30 days.")
        return f"Re-activate with {offer}", f"The SIM was inactive on {days:.0f} of the last 30 days."
    if reason == "Network problems":
        name, text = _network_issues(v)[0]
        status = (region or {}).get("network_status")
        if status == "worse":
            return (f"Escalate {name} in {circle} to the network team",
                    f"{text}, and {circle} has a worse network than the rest of India in this data, so it is an area problem.")
        detail = f", while {circle} is not worse than the rest of India" if status else ""
        return f"Check this customer's own {name} (phone, SIM, home location)", f"{text}{detail}."
    if reason == "Complaints":
        complaints, calls = _num(v, "complaints_last_90d"), _num(v, "customer_service_calls_90d")
        action = "Close the open complaints personally" if complaints >= 2 else "Follow up the recent customer-care contact"
        return action, f"{complaints:.0f} complaints and {calls:.0f} customer-care calls in the last 90 days."
    if reason == "Second SIM":
        action = ("Fix the network first, then offer a main-SIM bundle" if _network_issues(v)
                  else "Make this the main SIM: show the network and plan advantage")
        return action, "The customer also uses another operator's SIM, so switching is easy."
    return "Welcome programme with a personal plan check", f"Only {_num(v, 'tenure_months'):.0f} months with the operator."


# How to reach the customer, and how urgent it is, by risk level and monthly spend.
def _contact(risk: str, arpu: float) -> tuple[str, str]:
    if risk == "High":
        return ("Urgent", "Call by a senior agent within 24 hours") if arpu >= HIGH_VALUE_ARPU else ("High", "Call by an agent within 2 days")
    if risk == "Medium":
        return "Medium", "Message or app offer this week"
    return "Low", "Automatic app message only"


# The retention actions for one customer (1 to 3), most important first.
#   contributions: SHAP value per feature; region: this circle's entry from network_by_circle()
def recommend(values: dict, contributions: dict, risk: str, arpu: float | None, region: dict | None = None) -> list[dict]:
    spend = 0.0 if arpu is None or arpu != arpu else float(arpu)
    priority, contact = _contact(risk, spend)
    reasons = ranked_reasons(values, contributions)
    if not reasons:
        action = {"High": "Personal call to ask what is wrong", "Medium": "Include in the next loyalty campaign",
                  "Low": "No special action. Keep regular engagement."}[risk]
        return [{"action": action, "reason": "No single factor stands out for this customer.", "priority": priority,
                 "contact": contact if risk != "Low" else "No contact needed", "based_on": NO_REASON}]
    actions, usage_offer = [], USAGE_OFFER.get(values.get("plan_type"), USAGE_OFFER["balanced"])
    for reason in reasons:
        action, why = _action_for(reason, values, spend, region)
        # The same offer is never suggested twice to one customer.
        if usage_offer in action and any(usage_offer in a["action"] for a in actions):
            continue
        actions.append({"action": action, "reason": why[0].upper() + why[1:], "priority": priority,
                        "contact": contact, "based_on": reason})
    return actions[:1 if risk == "Low" else MAX_ACTIONS]


# ---------- regions ----------

# Network quality of every circle compared with the rest of India. "worse"/"better" is only used
# when the difference is statistically clear, otherwise the circle is "average".
def network_by_circle(df: pd.DataFrame) -> dict:
    score = add_engineered_features(df)["network_issue_score"]
    result = {}
    for circle, inside in score.groupby(df["circle"]):
        rest = score[df["circle"] != circle]
        error = math.sqrt(inside.var() / len(inside) + rest.var() / len(rest))
        z = (inside.mean() - rest.mean()) / error if error else 0.0
        status = "worse" if z >= CLEAR_DIFFERENCE_Z else "better" if z <= -CLEAR_DIFFERENCE_Z else "average"
        result[str(circle)] = {"network_issue_score": round(float(inside.mean()), 3),
                               "india_network_issue_score": round(float(score.mean()), 3), "network_status": status}
    return result


# Adds the main reason, the first action with its evidence, and the other reasons to every scored customer.
def add_retention_columns(scored: pd.DataFrame, contributions: pd.DataFrame, network: dict) -> pd.DataFrame:
    engineered = add_engineered_features(scored)
    records = engineered.astype(object).where(engineered.notna(), None).to_dict("records")
    actions = [recommend(v, c, v["risk_level"], v["arpu"], network.get(v["circle"]))
               for v, c in zip(records, contributions.to_dict("records"))]
    return scored.assign(main_reason=[a[0]["based_on"] for a in actions], first_action=[a[0]["action"] for a in actions],
                         evidence=[a[0]["reason"] for a in actions],
                         other_reasons=[", ".join(x["based_on"] for x in a[1:]) or None for a in actions])


# Why customers in one region and risk level are at risk, compared with the same risk level
# in the rest of India (two-proportion z-test; only clear differences are marked as such).
def region_summary(customers: pd.DataFrame, circle: str | None, risk: str | None) -> dict:
    group = customers[customers["risk_level"] == risk] if risk else customers
    inside = group[group["circle"] == circle] if circle else group
    rest = group[group["circle"] != circle] if circle else group.iloc[0:0]
    reasons = []
    for reason, count in inside["main_reason"].value_counts().items():
        share, rest_share, clear = count / len(inside), None, False
        if len(rest):
            rest_share = float((rest["main_reason"] == reason).mean())
            pooled = (count + rest_share * len(rest)) / (len(inside) + len(rest))
            error = math.sqrt(pooled * (1 - pooled) * (1 / len(inside) + 1 / len(rest)))
            clear = bool(error and pooled * len(inside) >= MIN_EXPECTED
                         and abs(share - rest_share) / error >= CLEAR_DIFFERENCE_Z)
        actions = inside.loc[inside["main_reason"] == reason, "first_action"].value_counts()
        reasons.append({"reason": reason, "customers": int(count), "share": round(float(share), 4),
                        "rest_of_india_share": None if rest_share is None else round(rest_share, 4),
                        "clear_difference": clear, "typical_action": str(actions.index[0])})
    return {"circle": circle, "risk": risk, "customers": int(len(inside)),
            "revenue_at_risk": round(float(inside["revenue_at_risk"].sum()), 0), "reasons": reasons}
