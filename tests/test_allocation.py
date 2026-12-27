import unittest
from routing_optimizer.allocation import allocate


def pair(key, score, group="standard"):
    return dict(id=key,path="p",cohort=group,uncertainty=score,source="user",model_usd=1,
                tool_usd=0,grading_usd=0,ceiling_usd=1)


def plan(rows, budget=3, seed=3):
    ids = dict(selection=[r["id"] for r in rows if r["id"] != "secret"],held_out=["secret"],train=[])
    return allocate(rows,partition=dict(ids=ids),budget_usd=budget,minimum=1,material=.1,seed=seed)


class Allocation(unittest.TestCase):
    def test_price_and_reserve(self):
        rows = [pair("base",0), pair("rare",0,"rare"), pair("x",.8), pair("y",.6), {"id":"secret"}]
        rows[2]["ceiling_usd"] = rows[3]["ceiling_usd"] = 2
        r = plan(rows,4)
        self.assertEqual(r["adaptive"]["selected"][-1]["id"],"x")
        self.assertEqual(r["adaptive"]["coverage"]["rare"],1)
        self.assertNotIn("secret",str(r))
        rows[2]["grading_usd"] = 1
        self.assertEqual(plan(rows,4)["adaptive"]["selected"][-1]["id"],"y")
        rows[2]["grading_usd"] = None
        r = plan(rows,4)
        self.assertEqual(r["excluded"]["unpriced"],1)
        self.assertEqual(r["adaptive"]["reason"], "no_material_uncertainty")
        self.assertEqual(r,plan(list(reversed(rows)),4))

    def test_uniform_can_win(self):
        rows = [dict(pair("base",0),model_usd=0,ceiling_usd=0), pair("x",.7), dict(pair("y",.9),model_usd=2,ceiling_usd=2)]
        results = [plan(rows,2,k) for k in range(8)]
        self.assertTrue(any(r["uniform"]["unresolved_score"]<r["adaptive"]["unresolved_score"]
                            for r in results))
        self.assertEqual(plan(rows,0)["adaptive"]["reason"],"budget")
        for r in results:
            for k in ("adaptive","uniform"):
                self.assertEqual(r[k]["reserved_usd"] + r[k]["remaining_usd"],2)
