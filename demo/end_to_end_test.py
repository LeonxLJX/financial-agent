"""
end_to_end_test.py — Exercise all four layers through the SINGLE pipeline:
EvidenceBlock → CandidateFact → Fact → rule_engine + consensus → DAG → gatekeeper.

This file is the acceptance runner. It MUST work with ONLY get_mock_facts() —
no manual Fact construction with old field names.

Run:
    cd demo/
    python end_to_end_test.py
"""

from ontology import Fact
from rule_engine import evaluate_all, RuleResult
from evidence_dag import build_dag_for_rule
from mock_data import get_mock_facts


def cross_evidence_consensus(facts: list) -> dict:
    """Layer 2B — per-grouping_key weighted consensus clustering."""
    results = {}
    trust = {"xbrl": 5, "table": 4, "footnote": 3, "main_text": 2, "ocr": 1}

    grouped = {}
    for f in facts:
        grouped.setdefault(f.grouping_key, []).append(f)

    for key, group in grouped.items():
        values = [f.value for f in group]
        weights = [trust.get(f.source.source_type if f.source else "ocr", 1) for f in group]

        if len(set(round(v, 4) for v in values)) <= 1:
            wsum = sum(v * w for v, w in zip(values, weights))
            total_w = sum(weights)
            results[key] = {
                "metric_id": group[0].metric_id,
                "consensus_value": round(wsum / total_w, 4) if total_w else None,
                "clusters": 1,
                "conflict_score": 0.0,
                "evidence_count": len(group),
                "quality_weight": round(total_w / (len(group) * 5), 3),
            }
        else:
            mean_val = sum(values) / len(values)
            c1 = [v for v in values if v <= mean_val]
            c2 = [v for v in values if v > mean_val]
            results[key] = {
                "metric_id": group[0].metric_id,
                "consensus_value": None,
                "clusters": 2,
                "cluster_values": [c1, c2],
                "conflict_score": round(abs(max(values) - min(values)) / mean_val, 4) if mean_val else 0.0,
                "evidence_count": len(group),
                "quality_weight": round(sum(weights) / (len(group) * 5), 3),
            }
    return results


def decide(rule_results: list, consensus: dict, query_metric_id: str) -> dict:
    """Layer 4 boundary control."""
    cons = None
    for key, c in consensus.items():
        # key = "entity_id|metric_id|basis_key|FYyear|period"
        segments = key.split("|")
        if len(segments) >= 2 and segments[1] == query_metric_id:
            cons = c
            break

    if cons is None or cons.get("evidence_count", 0) == 0:
        return {"decision": "REFUSE", "reason": f"No evidence for `{query_metric_id}`.",
                "confidence_label": "Weak", "value": None}

    mismatches = [r for r in rule_results
                  if r.status == "MISMATCH" and query_metric_id in r.rule.metric_ids_required]
    if mismatches:
        r = mismatches[0]
        return {"decision": "CONFLICT",
                "reason": f"Rule {r.rule.rule_id}: {r.left_label} ≠ {r.right_label} (gap {r.gap_pct}%)",
                "confidence_label": "Moderate", "value": None}

    if cons.get("clusters", 1) > 1:
        return {"decision": "CONFLICT",
                "reason": f"Cross-evidence split: {cons['cluster_values']}",
                "confidence_label": "Moderate", "value": None}

    confidence = cons["quality_weight"] * 0.6 + (1.0 - cons["conflict_score"]) * 0.4
    label = "Strong" if confidence >= 0.7 else "Moderate" if confidence >= 0.4 else "Weak"
    return {"decision": "ANSWER",
            "reason": "All sources agree; articulation rules pass.",
            "confidence_label": label, "confidence_score": round(confidence, 3),
            "value": cons["consensus_value"]}


def main():
    print("=" * 70)
    print("LAYERS 1–4 · END-TO-END SANITY CHECK (unified pipeline)")
    print("=" * 70)

    facts = get_mock_facts()
    entity_ids = set(f.entity_id for f in facts)
    fyears = set(f.fiscal_year for f in facts)
    print(f"\n[Layer 1] Facts: {len(facts)} nodes, "
          f"entities={entity_ids}, fiscal_years={fyears}")

    print(f"\n[Layer 2A] Deterministic rule engine:")
    rule_results = evaluate_all(facts)
    for r in rule_results:
        icon = {"INCOMPLETE": "❌", "MISMATCH": "⚠️", "PASS": "✅"}[r.status]
        extra = ""
        if r.status == "INCOMPLETE":
            extra = f" (need {r.rule.metric_ids_required})"
        elif r.status == "MISMATCH":
            extra = f" ({r.left_value} ≠ {r.right_value}, gap {r.gap_pct}%)"
        else:
            extra = f" ({r.left_value} = {r.right_value})"
        print(f"  {icon}  {r.rule.rule_id}: {r.status}{extra}")

    print(f"\n[Layer 2B] Cross-evidence consensus:")
    consensus = cross_evidence_consensus(facts)
    for key, c in consensus.items():
        icon = "⚠️" if c.get("clusters", 1) > 1 else "✅"
        val = (f"split into {c['clusters']} clusters" if c.get("clusters", 1) > 1
               else f"consensus={c['consensus_value']}")
        print(f"  {icon}  {key[:60]}: {val} "
              f"(n={c['evidence_count']}, conflict={c['conflict_score']})")

    print(f"\n[Layer 3] Audit DAG example — BS-IDENTITY (top 25 lines):")
    dag = build_dag_for_rule(rule_results[0], facts)
    for i, line in enumerate(dag.trace().splitlines()[:25]):
        print("  " + line)

    print(f"\n[Layer 4] Boundary decisions for 3 queries:")
    for query_id in ["operating_revenue", "overseas_revenue_pct", "total_asset"]:
        dec = decide(rule_results, consensus, query_id)
        emoji = {"ANSWER": "🟢", "CONFLICT": "🟡", "REFUSE": "🔴"}[dec["decision"]]
        print(f"  {emoji}  {query_id:24s} → {dec['decision']:8s} "
              f"label={dec['confidence_label']:10s} value={dec['value']}")
        print(f"       reason: {dec['reason']}")

    print("\n" + "=" * 70)
    print("ALL LAYERS EXECUTED SUCCESSFULLY")
    print("=" * 70)


if __name__ == "__main__":
    main()
