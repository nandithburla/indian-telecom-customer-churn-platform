"""Business numbers on top of the model: revenue at risk. Retention actions are in ml/retention.py."""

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
