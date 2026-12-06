"""
end_to_end_test.py — Exercise all four layers together.

LLM mock (candidate facts) → Normalize → Verify → DAG → Boundary decision.

Run:
    cd demo/
    python end_to_end_test.py
"""

from ontology import (
    Fact, ValuationBasis, SourceRef, normalize, NAME_TO_METRIC_ID
)
from rule_engine import evaluate_all, RuleResult
from evidence_dag import EvidenceDAG, build_dag_for_rule


def make_source(document_id: str, page: int, source_type: str,
                text: str, footnote_id=None) -> SourceRef:
    return SourceRef.make(
        document_id=document_id,
        page=page,
        bbox=(100.0, 100.0, 600.0, 140.0),
        block_id=f"blk_{document_id}_{page}",
        source_type=source_type,
        footnote_id=footnote_id,
        text_snippet=text,
    )


def build_mock_facts():
    """
    Build a fact graph with:
      - revenue inconsistent across 3 positions (main_text 12.3 / table 12.28 / footnote 12.31)
      - balance sheet numbers that DO balance (total_asset = 1000, liab=600, equity=400)
      - gross profit numbers that DO reconcile (revenue - cost = gp)
      - missing investing_cf_net + financing_cf_net (so CF rule returns INCOMPLETE)
    """
    doc = "mock_2024_annual_report.pdf"

    facts = [
        # --- Revenue (intentionally inconsistent across sources) ---
        Fact(metric_id="operating_revenue", value=12.30, unit="亿元", period="annual",
             source=make_source(doc, 7, "main_text",
                                "2024年公司实现营业收入12.3亿元，同比增长8.2%。")),
        Fact(metric_id="operating_revenue", value=12.28, unit="亿元", period="annual",
             source=make_source(doc, 15, "table", "营业收入\t\t1,228,000,000")),
        Fact(metric_id="operating_revenue", value=12.31, unit="亿元", period="annual",
             source=make_source(doc, 47, "footnote",
                                "注12：营业收入合并口径调整后为12.31亿元", footnote_id="注12")),

        # --- Balance sheet (balances correctly) ---
        Fact(metric_id="total_asset", value=1000.0, unit="亿元", period="annual",
             source=make_source(doc, 12, "table", "资产合计\t\t100,000,000,000")),
        Fact(metric_id="total_liability", value=600.0, unit="亿元", period="annual",
             source=make_source(doc, 12, "table", "负债合计\t\t60,000,000,000")),
        Fact(metric_id="total_equity", value=400.0, unit="亿元", period="annual",
             source=make_source(doc, 12, "table", "股东权益合计\t40,000,000,000")),

        # --- Income statement (reconciles) ---
        Fact(metric_id="operating_cost", value=8.0, unit="亿元", period="annual",
             source=make_source(doc, 15, "table", "营业成本\t\t800,000,000")),
        # Pick the highest-trust revenue fact (table, 12.28) for IS rule
        # → 12.28 - 8.0 = 4.28 ≈ gross_profit 4.28 → PASS
        Fact(metric_id="gross_profit", value=4.28, unit="亿元", period="annual",
             source=make_source(doc, 15, "table", "毛利润\t\t428,000,000")),

        # --- Cash flow (partial → INCOMPLETE) ---
        Fact(metric_id="operating_cf_net", value=1.85, unit="亿元", period="annual",
             source=make_source(doc, 47, "table", "经营活动现金流\t185,000,000")),
    ]
    return facts


# ---------------------------------------------------------------------------
# Layer 2B: consensus clustering (soft verification)
# ---------------------------------------------------------------------------

def cross_evidence_consensus(facts: list) -> dict:
    """
    Per-metric soft consensus: weighted voting on numerical clusters.
    Returns dict: metric_id → {consensus_value, clusters, conflict_score,
                               confidence}
    """
    results = {}
    trust = {"xbrl": 5, "table": 4, "footnote": 3, "main_text": 2, "ocr": 1}

    # Group facts by grouping key
    grouped = {}
    for f in facts:
        grouped.setdefault(f.grouping_key, []).append(f)

    for key, group in grouped.items():
        values = [f.value for f in group]
        weights = [trust.get(f.source.source_type, 1) for f in group]

        # Cluster (2-cluster by centroid distance — simple, replace with k-means later)
        if len(set(round(v, 4) for v in values)) <= 1:
            # Single cluster → consensus = weighted mean
            wsum = sum(v * w for v, w in zip(values, weights))
            total_w = sum(weights)
            consensus = wsum / total_w
            results[key] = {
                "metric_id": group[0].metric_id,
                "consensus_value": round(consensus, 4),
                "clusters": 1,
                "conflict_score": 0.0,
                "evidence_count": len(group),
                "quality_weight": round(total_w / (len(group) * 5), 3),
            }
        else:
            # Two clusters (simple: split at mean)
            mean_val = sum(values) / len(values)
            c1 = [v for v in values if v <= mean_val]
            c2 = [v for v in values if v > mean_val]
            results[key] = {
                "metric_id": group[0].metric_id,
                "consensus_value": None,  # conflict → no single answer
                "clusters": 2,
                "cluster_values": [c1, c2],
                "conflict_score": round(abs(max(values) - min(values)) / mean_val, 4),
                "evidence_count": len(group),
                "quality_weight": round(sum(weights) / (len(group) * 5), 3),
            }
    return results


# ---------------------------------------------------------------------------
# Layer 4: boundary decision
# ---------------------------------------------------------------------------

def decide(rule_results: list, consensus: dict, query_metric_id: str,
           query_grouping_key: str = None) -> dict:
    """
    Layer 4 boundary control: what answer do we give the user?

    consensus dict is keyed by fact.grouping_key. If caller doesn't provide
    query_grouping_key we fall back to looking up by metric_id (loose match).
    """
    cons = consensus.get(query_grouping_key) if query_grouping_key else None
    if cons is None:
        # Fall back: find any consensus entry matching the metric_id prefix
        for key, c in consensus.items():
            if key.startswith(query_metric_id + "|"):
                cons = c
                break
    if cons is None or cons["evidence_count"] == 0:
        return {"decision": "REFUSE",
                "reason": f"No evidence found for `{query_metric_id}` in the document.",
                "confidence_label": "Weak",
                "value": None}

    # Check rule mismatches that mention this metric
    mismatches = [r for r in rule_results
                  if r.status == "MISMATCH"
                  and query_metric_id in r.rule.metric_ids_required]
    if mismatches:
        r = mismatches[0]
        return {"decision": "CONFLICT",
                "reason": f"Rule {r.rule.rule_id}: {r.left_label} ≠ {r.right_label} "
                          f"(gap {r.gap_pct}%)",
                "confidence_label": "Moderate",
                "value": None}

    # Check consensus clustering
    if cons.get("clusters", 1) > 1:
        return {"decision": "CONFLICT",
                "reason": f"Cross-evidence split: {cons['cluster_values']}. "
                          f"Evidence disagrees across positions.",
                "confidence_label": "Moderate",
                "value": None}

    # All clear — return value with confidence
    confidence = cons["quality_weight"] * 0.6 + (1.0 - cons["conflict_score"]) * 0.4
    label = "Strong" if confidence >= 0.7 else "Moderate" if confidence >= 0.4 else "Weak"
    return {"decision": "ANSWER",
            "reason": "All evidence sources agree; articulation rules pass.",
            "confidence_label": label,
            "confidence_score": round(confidence, 3),
            "value": cons["consensus_value"]}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 70)
    print("LAYERS 1–4 · END-TO-END SANITY CHECK")
    print("=" * 70)

    facts = build_mock_facts()
    print(f"\n[Layer 1] Facts normalized: {len(facts)} fact nodes, "
          f"{len(set(f.metric_id for f in facts))} unique metric_ids")

    print(f"\n[Layer 2A] Deterministic rule engine:")
    rule_results = evaluate_all(facts)
    for r in rule_results:
        if r.status == "INCOMPLETE":
            print(f"  ❌ {r.rule.rule_id}: INCOMPLETE "
                  f"(need {r.rule.metric_ids_required})")
        elif r.status == "MISMATCH":
            print(f"  ⚠️  {r.rule.rule_id}: MISMATCH "
                  f"({r.left_value} ≠ {r.right_value}, gap {r.gap_pct}%)")
        else:
            print(f"  ✅ {r.rule.rule_id}: PASS "
                  f"({r.left_value} = {r.right_value})")

    print(f"\n[Layer 2B] Cross-evidence consensus:")
    consensus = cross_evidence_consensus(facts)
    for key, c in consensus.items():
        if c.get("clusters", 1) > 1:
            print(f"  ⚠️  {key}: SPLIT into {c['clusters']} clusters, "
                  f"conflict_score={c['conflict_score']}")
        else:
            print(f"  ✅ {key}: consensus={c['consensus_value']} "
                  f"(n={c['evidence_count']}, quality={c['quality_weight']})")

    print(f"\n[Layer 3] Audit DAG example — BS-IDENTITY rule:")
    dag = build_dag_for_rule(rule_results[0], facts)
    print(dag.trace())

    print(f"\n[Layer 4] Boundary decisions for 3 queries:")
    for query_id in ["operating_revenue", "overseas_revenue_pct", "total_asset"]:
        dec = decide(rule_results, consensus, query_id)
        emoji = {"ANSWER": "🟢", "CONFLICT": "🟡", "REFUSE": "🔴"}[dec["decision"]]
        print(f"  {emoji}  query=`{query_id}` → {dec['decision']} "
              f"label={dec['confidence_label']} "
              f"value={dec['value']}")
        print(f"     reason: {dec['reason']}")

    print("\n" + "=" * 70)
    print("ALL LAYERS EXECUTED SUCCESSFULLY")
    print("=" * 70)


if __name__ == "__main__":
    main()
