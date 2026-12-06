"""Offline buyer admission check, not a signer or offer verifier.
All evidence must be supplied by the upstream verifier for the same
miner/model/payer and finalized snapshot. Integers are raw units or blocks.
"""
def preflight(request, evidence, *, max_age=16, buffer=16):
    out = {"decision": "ABSTAIN", "reasons": [],
           "manual_signing_required": True, "live_dispatch_allowed": False}
    r = out["reasons"]
    positive = [(request, "required_gn"), (request, "duration_blocks"),
                (evidence, "max_duration_blocks")]
    nonnegative = [(request, k) for k in ("inference_limit_raw", "all_in_limit_raw")]
    nonnegative += [(evidence, k) for k in (
        "finalized_block", "quote_block", "expiry_block", "rate_gn_per_block",
        "min_escrow_raw", "escrow_raw", "open_fee_raw", "recovery_fee_reserve_raw",
        "spendable_raw", "balance_reserve_raw")]
    if (any(type(d.get(k)) is not int or d[k] <= 0 for d,k in positive)
        or any(type(d.get(k)) is not int or d[k] < 0 for d,k in nonnegative)
        or type(buffer) is not int or buffer <= 0
        or type(max_age) is not int or max_age < 0):
        r.append("INVALID_INTEGER_EVIDENCE")
        return out
    if evidence.get("verified_same_snapshot") is not True or evidence.get("ready") is not True:
        r.append("UNVERIFIED_OR_UNREADY")
    if not 0 <= evidence["finalized_block"] - evidence["quote_block"] <= max_age:
        r.append("QUOTE_STALE_OR_FUTURE")
    if evidence["expiry_block"] <= evidence["finalized_block"] + buffer:
        r.append("QUOTE_EXPIRING")
    duration = request["duration_blocks"]
    required = request["required_gn"]
    out["capacity_gn"] = duration * evidence["rate_gn_per_block"]
    out["minimum_rate_gn_per_block"] = (required + duration - 1) // duration
    if duration > evidence["max_duration_blocks"]:
        r.append("DURATION_EXCEEDS_OFFER")
    if out["capacity_gn"] < required:
        r.append("INSUFFICIENT_CAPACITY")
    escrow = evidence["escrow_raw"]
    if escrow < evidence["min_escrow_raw"]:
        r.append("ESCROW_BELOW_OFFER_MINIMUM")
    if escrow > min(request["inference_limit_raw"], evidence["spendable_raw"]):
        r.append("INFERENCE_FUNDING_EXCEEDED")
    debit = escrow + evidence["open_fee_raw"] + evidence["recovery_fee_reserve_raw"]
    out["maximum_estimated_debit_raw"] = debit
    if debit > request["all_in_limit_raw"]:
        r.append("ALL_IN_BUDGET_EXCEEDED")
    if debit + evidence["balance_reserve_raw"] > evidence["spendable_raw"]:
        r.append("SPENDABLE_BALANCE_INSUFFICIENT")
    if not r:
        out["decision"] = "SUBGATE_PASS_REVERIFY_BEFORE_SIGNING"
    return out
