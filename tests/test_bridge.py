import unittest
from routing_optimizer import optimise
from routing_optimizer.bridge import from_routing_decider


class Mapping(unittest.TestCase):
    def test_reconcile(self):
        settings = dict(pairs=1, growth=0, decline=0, volume=100000, routine=80,
                        input=2000, output=500, price=100, capable=10, capableOutput=40,
                        medium=5, mediumOutput=20, small=1.25, smallOutput=5,
                        extraReview=0, reviewCost=2, upkeep=310, releases=1,
                        retest=300, automation=0, route=.001, buildHours=80, hourly=60, months=24)
        rows = {k: dict(eligible=True, first=dict(ledger=dict(repeat=v)))
                for k,v in zip('BC', [.0004, .0013])}
        report = dict(settings=settings, rows=rows)
        out = dict(coverage=1, acceptance=.99, critical_error=0, rework=.02042, extra_ms=0)
        limits = dict(min_coverage=.9, min_acceptance=.95, max_critical_error=0, max_ms=6000)
        args = dict(legacy_example=True, outcomes=dict(routine=out, complex=out), limits=dict(routine=limits, complex=limits),
                    durations=dict(Capable=2000, Medium=1000, Small=500))
        for amortise, expected in [(False, 8142), (True, 8342)]:
            r = optimise(from_routing_decider(report, amortise=amortise, **args))
            self.assertEqual(r["baselines"]["fixed"]["monthly_usd"] + 500, 8542)
            self.assertEqual(r["recommendation"]["monthly_usd"] + 500, expected)
        del args["outcomes"]["routine"]
        with self.assertRaises(ValueError):
            from_routing_decider(report, **args)
