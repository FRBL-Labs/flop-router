"""Read-only routing for one paid inference request, independent of TCLK plans.

Candidate evidence MUST originate from an upstream verifier. This module does
not authenticate signatures, inspect RPC, contact endpoints, or spend money.
It selects only a review candidate; re-verification and manual approval remain
mandatory. No automatic fallback or retries.
"""
from collections import Counter
from buyer_preflight import preflight


def route_buyer_inference(request, candidates):
    result = {"decision": "ABSTAIN", "selected_miner": None,
              "manual_signing_required": True, "live_dispatch_allowed": False,
              "rejected": [], "qualified_review_candidates": []}
    if (not isinstance(request, dict) or not isinstance(candidates, (list, tuple))
            or request.get("network") != "testnet"
            or any(not isinstance(request.get(k), str) or not request[k].strip()
                   for k in ("payer", "model", "snapshot_id"))
            or type(request.get("finalized_block")) is not int
            or request["finalized_block"] < 0):
        result["rejected"].append({"miner": None, "reasons": ["INVALID_REQUEST_BINDING"]})
        return result
    counts = Counter(c["miner"] for c in candidates if isinstance(c, dict)
                     and isinstance(c.get("miner"), str) and c["miner"].strip())
    for candidate in candidates:
        if not isinstance(candidate, dict):
            result["rejected"].append({"miner": None, "reasons": ["INVALID_CANDIDATE"]})
            continue
        miner = candidate.get("miner")
        if not isinstance(miner, str) or not miner.strip():
            result["rejected"].append({"miner": None, "reasons": ["INVALID_MINER_IDENTITY"]})
            continue
        evidence = candidate.get("evidence")
        reasons = []
        if counts[miner] != 1:
            reasons.append("DUPLICATE_MINER_EVIDENCE")
        if not isinstance(evidence, dict):
            reasons.append("MISSING_EVIDENCE")
        else:
            if (evidence.get("miner") != miner
                    or any(evidence.get(key) != request[key] for key in
                           ("network", "payer", "model", "snapshot_id", "finalized_block"))):
                reasons.append("REQUEST_EVIDENCE_BINDING_MISMATCH")
            if (evidence.get("independent_operator_verified") is not True
                    or evidence.get("signed_offer_verified") is not True
                    or evidence.get("identity_model_verified") is not True
                    or evidence.get("fee_quote_verified") is not True):
                reasons.append("UPSTREAM_VERIFICATION_REQUIRED")
            if miner == request["payer"]:
                reasons.append("SELF_ROUTE")
            checked = preflight(request, evidence)
            reasons.extend(checked["reasons"])
        if reasons:
            result["rejected"].append({"miner": miner, "reasons": list(dict.fromkeys(reasons))})
        else:
            result["qualified_review_candidates"].append({
                "miner": miner,
                "maximum_estimated_debit_raw": checked["maximum_estimated_debit_raw"],
                "capacity_gn": checked["capacity_gn"],
                "minimum_rate_gn_per_block": checked["minimum_rate_gn_per_block"],
            })
    eligible = result["qualified_review_candidates"]
    eligible.sort(key=lambda row: (row["maximum_estimated_debit_raw"], row["miner"]))
    if eligible:
        result["decision"] = "REVIEW_CANDIDATE_REVERIFY_BEFORE_SIGNING"
        result["selected_miner"] = eligible[0]["miner"]
    return result
