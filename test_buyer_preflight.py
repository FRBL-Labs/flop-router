import unittest
from buyer_preflight import preflight

class BuyerPreflightTest(unittest.TestCase):
    def setUp(self):
        self.req = dict(required_gn=368640, duration_blocks=90,
                        inference_limit_raw=100, all_in_limit_raw=150)
        self.ev = dict(finalized_block=100, quote_block=99, expiry_block=130,
                       rate_gn_per_block=4096, max_duration_blocks=120,
                       min_escrow_raw=100, escrow_raw=100, open_fee_raw=10,
                       recovery_fee_reserve_raw=20, spendable_raw=150,
                       balance_reserve_raw=10, verified_same_snapshot=True, ready=True)
    def test_pass(self):
        out = preflight(self.req,self.ev)
        self.assertEqual(out["decision"],"SUBGATE_PASS_REVERIFY_BEFORE_SIGNING")
        self.assertFalse(out["live_dispatch_allowed"])
        self.assertTrue(out["manual_signing_required"])
    def test_capacity(self):
        out = preflight(self.req,dict(self.ev,rate_gn_per_block=265))
        self.assertEqual(out["capacity_gn"],23850)
        self.assertEqual(out["minimum_rate_gn_per_block"],4096)
        self.assertIn("INSUFFICIENT_CAPACITY",out["reasons"])
    def test_limits(self):
        for req,ev,reason in [
            (dict(self.req,inference_limit_raw=99),self.ev,"INFERENCE_FUNDING_EXCEEDED"),
            (self.req,dict(self.ev,spendable_raw=99),"INFERENCE_FUNDING_EXCEEDED"),
            (self.req,dict(self.ev,spendable_raw=139),"SPENDABLE_BALANCE_INSUFFICIENT"),
            (dict(self.req,all_in_limit_raw=129),self.ev,"ALL_IN_BUDGET_EXCEEDED"),
            (self.req,dict(self.ev,quote_block=83),"QUOTE_STALE_OR_FUTURE"),
            (self.req,dict(self.ev,quote_block=101),"QUOTE_STALE_OR_FUTURE"),
            (self.req,dict(self.ev,expiry_block=116),"QUOTE_EXPIRING"),
            (self.req,dict(self.ev,min_escrow_raw=101),"ESCROW_BELOW_OFFER_MINIMUM"),
            (self.req,dict(self.ev,max_duration_blocks=89),"DURATION_EXCEEDS_OFFER"),
            (self.req,dict(self.ev,verified_same_snapshot=False),"UNVERIFIED_OR_UNREADY"),
            (self.req,dict(self.ev,ready=False),"UNVERIFIED_OR_UNREADY"),
            (dict(self.req,duration_blocks=0),self.ev,"INVALID_INTEGER_EVIDENCE"),
            (self.req,dict(self.ev,open_fee_raw=True),"INVALID_INTEGER_EVIDENCE"),
            (self.req,dict(self.ev,open_fee_raw=None),"INVALID_INTEGER_EVIDENCE"),
            (self.req,dict(self.ev,open_fee_raw=-1),"INVALID_INTEGER_EVIDENCE"),
        ]:
            with self.subTest(reason=reason):
                out = preflight(req,ev)
                self.assertEqual(out["decision"],"ABSTAIN")
                self.assertIn(reason,out["reasons"])
                self.assertFalse(out["live_dispatch_allowed"])
