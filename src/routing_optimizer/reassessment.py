"""Read-only technical reassessment. Investment review belongs in Routing Decider."""
from .assessment import assess


def reassess(profile, terms=None):
    """Technical review only. Historical transition costs do not enter this decision."""
    report=assess(profile)
    return dict(decision=report["decision"], run_id=report["run_id"],
                proposal=report["policy"], comparison=report.get("comparison"),
                cost_scope="execution_only", investment_owner="Routing Decider")
