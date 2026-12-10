import unittest,hashlib,json
from run import make_fixture,oracle,RATES
class FixtureTests(unittest.TestCase):
    def test_exact_minute_rate_and_reproducible_fixture(self):
        for profile,rate in RATES.items():
            a=make_fixture(profile,42,20,60,60 if profile=="burst" else 0,.1)
            b=make_fixture(profile,42,20,60,60 if profile=="burst" else 0,.1)
            self.assertEqual(a,b)
            self.assertNotEqual(a,make_fixture(profile,43,20,60,60 if profile=="burst" else 0,.1))
            self.assertEqual(sum(len(b["child"]) for b in a["batches"] if 20000<b["tick"]<=80000),rate)
    def test_oracle_has_breaches_and_final_recovery(self):
        fixture=make_fixture("peak",42,3,6,0,1)
        states,final,rows_at=oracle(fixture)
        self.assertTrue(any(states.values()))
        self.assertFalse(states[max(states)])
        self.assertTrue(all(r["expected"]==r["generated"]==r["qty"] for r in final.values()))
if __name__=="__main__":unittest.main()
