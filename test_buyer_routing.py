import unittest
from router import Router

class BuyerRouterTest(unittest.TestCase):
    def setUp(self):
        self.router = Router({})
        self.req = dict(network="testnet", payer="buyer", model="test/model",
                        snapshot_id="block-100", finalized_block=100,
                        required_gn=368640, duration_blocks=90,
                        inference_limit_raw=100, all_in_limit_raw=150)
        self.ev = dict(network="testnet", payer="buyer", model="test/model",
                       snapshot_id="block-100", finalized_block=100, quote_block=99,
                       expiry_block=130, rate_gn_per_block=4096,
                       max_duration_blocks=120, min_escrow_raw=100, escrow_raw=100,
                       open_fee_raw=10, recovery_fee_reserve_raw=20, spendable_raw=150,
                       balance_reserve_raw=10, verified_same_snapshot=True, ready=True,
                       independent_operator_verified=True, signed_offer_verified=True,
                       identity_model_verified=True, fee_quote_verified=True)
    def row(self, miner, **changes):
        return dict(miner=miner, evidence=dict(self.ev, miner=miner, **changes))
    def route(self, rows, req=None):
        return self.router.route_buyer_inference(req or self.req, rows)
    def test_select_after_preflight(self):
        bad=self.row("cheap", rate_gn_per_block=265, open_fee_raw=0)
        good=self.row("valid")
        out=self.route([bad,good])
        self.assertEqual(out["selected_miner"],"valid")
        self.assertIn("INSUFFICIENT_CAPACITY",out["rejected"][0]["reasons"])
        self.assertFalse(out["live_dispatch_allowed"])
        self.assertTrue(out["manual_signing_required"])
    def test_no_selection_without_valid_route(self):
        for changes, reason in [
            ({"escrow_raw":101},"INFERENCE_FUNDING_EXCEEDED"),
            ({"spendable_raw":100},"SPENDABLE_BALANCE_INSUFFICIENT"),
            ({"quote_block":83},"QUOTE_STALE_OR_FUTURE"),
            ({"expiry_block":116},"QUOTE_EXPIRING"),
            ({"ready":False},"UNVERIFIED_OR_UNREADY"),
            ({"snapshot_id":"other"},"REQUEST_EVIDENCE_BINDING_MISMATCH"),
            ({"model":"different"},"REQUEST_EVIDENCE_BINDING_MISMATCH"),
            ({"network":"mainnet"},"REQUEST_EVIDENCE_BINDING_MISMATCH"),
            ({"payer":"other"},"REQUEST_EVIDENCE_BINDING_MISMATCH"),
            ({"finalized_block":99},"REQUEST_EVIDENCE_BINDING_MISMATCH"),
            ({"independent_operator_verified":False},"UPSTREAM_VERIFICATION_REQUIRED"),
            ({"signed_offer_verified":False},"UPSTREAM_VERIFICATION_REQUIRED"),
            ({"identity_model_verified":False},"UPSTREAM_VERIFICATION_REQUIRED"),
            ({"fee_quote_verified":False},"UPSTREAM_VERIFICATION_REQUIRED"),
        ]:
            with self.subTest(reason=reason):
                out=self.route([self.row("candidate",**changes)])
                self.assertEqual(out["decision"],"ABSTAIN")
                self.assertIsNone(out["selected_miner"])
                self.assertIn(reason,out["rejected"][0]["reasons"])
    def test_deterministic_order(self):
        rows=[self.row("b"),self.row("a"),self.row("c",open_fee_raw=9)]
        self.assertEqual(self.route(rows)["selected_miner"],"c")
        self.assertEqual(self.route(rows[:2])["selected_miner"],"a")
    def test_duplicate_and_self(self):
        out=self.route([self.row("same"),self.row("same"),self.row("buyer")])
        self.assertEqual(out["decision"],"ABSTAIN")
        self.assertIn("DUPLICATE_MINER_EVIDENCE",out["rejected"][0]["reasons"])
        self.assertIn("SELF_ROUTE",out["rejected"][2]["reasons"])
    def test_missing_and_bad_request(self):
        self.assertEqual(self.route([{"miner":"foo"}])["decision"],"ABSTAIN")
        self.assertEqual(self.route([self.row("foo")], dict(self.req,network="mainnet"))["decision"],"ABSTAIN")
    def test_empty(self):
        self.assertEqual(self.route([])["decision"],"ABSTAIN")
