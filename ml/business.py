"""Business logic on top of the model: revenue at risk and retention recommendations.

Both are transparent rules, so every number and suggestion can be explained.
Recommendations are SUGGESTIONS for the retention team. Their effect on churn has not
been measured (that would need a real experiment, e.g. an A/B test).
"""

# Months of future revenue we assume a customer would still bring if they stay.
# It is a project assumption (a 1-year planning horizon), not a measured lifetime.
DEFAULT_REVENUE_HORIZON_MONTHS = 12

# Monthly revenue (Rs) above which a customer counts as "high value" (top ~25% in the data).
HIGH_VALUE_ARPU = 500


# Revenue at Risk = Monthly ARPU x Expected Remaining Months x Churn Probability.
# It is an EXPECTED value for planning, not guaranteed lost revenue.
def revenue_at_risk(arpu: float, churn_probability: float,
                    horizon_months: int = DEFAULT_REVENUE_HORIZON_MONTHS) -> float:
    if arpu is None or arpu != arpu:      # missing ARPU -> no estimate
        return 0.0
    return round(float(arpu) * horizon_months * float(churn_probability), 2)


# Each rule: (feature it reacts to, condition on the customer's values, action, reason).
# A rule only fires if its feature is one of the model's top risk-INCREASING factors
# for this customer, or if the condition is strongly true on its own.
RULES = [
    ("network_issue_score", lambda v: v["network_issue_score"] >= 1.0,
     "Network complaint follow-up",
     "Poor network experience (call drops / weak signal / slow data) is pushing this customer's risk up."),
    ("call_drop_rate_pct", lambda v: (v["call_drop_rate_pct"] or 0) >= 4,
     "Check call-drop issues in the customer's area",
     "High call-drop rate."),
    ("complaints_last_90d", lambda v: (v["complaints_last_90d"] or 0) >= 2,
     "Priority complaint resolution call",
     "Several complaints in the last 90 days."),
    ("recharge_delay_ratio", lambda v: v["recharge_delay_ratio"] >= 1.5,
     "Send a recharge reminder with a suitable plan offer",
     "The customer is much later than usual with their recharge."),
    ("days_since_last_recharge", lambda v: v["days_since_last_recharge"] >= 45,
     "Send a recharge reminder",
     "No recharge for a long time."),
    ("usage_change_pct", lambda v: v["usage_change_pct"] <= -25,
     "Targeted engagement offer (e.g. data booster)",
     "Usage has dropped sharply compared with earlier months."),
    ("activity_ratio", lambda v: v["activity_ratio"] <= 0.6,
     "Re-activation campaign",
     "The SIM was inactive on many recent days."),
    ("recharge_amount_change_pct", lambda v: v["recharge_amount_change_pct"] <= -20,
     "Offer a cheaper plan that fits the customer's budget",
     "The customer is spending less on recharges."),
    ("has_secondary_sim", lambda v: v["has_secondary_sim"] == 1,
     "Highlight network and plan advantages over the second SIM",
     "The customer also uses another operator's SIM, so switching is easy."),
]


# Builds a short, prioritised list of retention actions for one customer.
# Inputs: the customer's raw + engineered values, the SHAP factors that INCREASE risk,
# the risk level and churn probability.
def recommend(values: dict, increasing_factors: list[dict], risk: str, arpu: float | None) -> list[dict]:
    top_features = {f["feature"] for f in increasing_factors[:5]}
    actions = []

    if risk == "High" and arpu is not None and arpu >= HIGH_VALUE_ARPU:
        actions.append({"action": "Priority retention review by a senior agent",
                        "reason": f"High churn risk and high monthly revenue (Rs {arpu:.0f}).",
                        "priority": "Urgent"})

    for feature, condition, action, reason in RULES:
        try:
            fires = condition(values)
        except (KeyError, TypeError):
            continue
        if fires and (feature in top_features or risk == "High"):
            actions.append({"action": action, "reason": reason,
                            "priority": "High" if risk == "High" else "Medium",
                            "based_on": feature})

    if not actions:
        actions.append({"action": "No special action. Keep regular engagement." if risk == "Low"
                        else "Monitor the customer and include them in the next loyalty campaign",
                        "reason": "No strong risk factor matched a retention rule.",
                        "priority": "Low" if risk == "Low" else "Medium"})

    # Remove duplicate actions while keeping order, and keep the list short.
    seen, unique = set(), []
    for a in actions:
        if a["action"] not in seen:
            seen.add(a["action"])
            unique.append(a)
    # A plain reminder is redundant when the more specific reminder-with-offer is already suggested.
    unique = [a for a in unique if SUPERSEDED_BY.get(a["action"]) not in seen]
    return unique[:4]


# Action -> the more specific action that makes it redundant.
SUPERSEDED_BY = {"Send a recharge reminder": "Send a recharge reminder with a suitable plan offer"}
