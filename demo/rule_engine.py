"""
rule_engine.py — Declarative accounting articulation rules (Layer 2A).

Rules are written in a tiny DSL, interpreted at runtime.
Every result carries a derivation path → auditors can see exactly what was compared.

Status codes:
  ✅ PASS      — equality holds within tolerance
  ⚠️ MISMATCH  — numerical gap computed, both sides traced to source blocks
  ❌ INCOMPLETE — required facts missing
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from ontology import Fact, SOURCE_TRUST, TOLERANCE


# ---------------------------------------------------------------------------
# Rule DSL
# ---------------------------------------------------------------------------

@dataclass
class Rule:
    """A single accounting articulation rule."""
    rule_id: str
    description: str
    metric_ids_required: List[str]  # All Facts needed to evaluate
    # Evaluator: callable taking {metric_id: List[Fact]} → (left_expr, right_expr)
    evaluator: Callable[[Dict[str, List[Fact]]], object]   # returns (left_label, left_value, right_label, right_value) or None


def _require(facts_by_metric: Dict[str, List[Fact]], metric_id: str) -> Optional[List[Fact]]:
    """Get facts for a metric_id or return None if missing."""
    facts = facts_by_metric.get(metric_id)
    if not facts:
        return None
    return facts


def _pick_main(facts: List[Fact]) -> Fact:
    """Pick the single highest-trust fact for a metric (tie-break by page)."""
    return sorted(
        facts,
        key=lambda f: (-SOURCE_TRUST.get(f.source.source_type, 0), f.source.page),
    )[0]


# ---------------------------------------------------------------------------
# Built-in rules (expand with real A-share accounting standards)
# ---------------------------------------------------------------------------

def rule_balance_sheet_identity(facts_by_metric: Dict[str, List[Fact]]):
    """total_asset == total_liability + total_equity."""
    ta = _require(facts_by_metric, "total_asset")
    tl = _require(facts_by_metric, "total_liability")
    te = _require(facts_by_metric, "total_equity")
    if not (ta and tl and te):
        return None
    ta_f = _pick_main(ta)
    tl_f = _pick_main(tl)
    te_f = _pick_main(te)
    right = tl_f.value + te_f.value
    return (
        f"total_asset ({ta_f.source.source_type}, p{ta_f.source.page})",
        ta_f.value,
        f"total_liability + total_equity ({tl_f.source.source_type} + {te_f.source.source_type}, p{tl_f.source.page}+p{te_f.source.page})",
        round(right, 6),
    )


def rule_revenue_minus_cost_equals_gross_profit(facts_by_metric: Dict[str, List[Fact]]):
    """operating_revenue - operating_cost == gross_profit."""
    rev = _require(facts_by_metric, "operating_revenue")
    cost = _require(facts_by_metric, "operating_cost")
    gp = _require(facts_by_metric, "gross_profit")
    if not (rev and cost and gp):
        return None
    rev_f = _pick_main(rev)
    cost_f = _pick_main(cost)
    gp_f = _pick_main(gp)
    left = rev_f.value - cost_f.value
    return (
        f"operating_revenue - operating_cost (p{rev_f.source.page} - p{cost_f.source.page})",
        round(left, 6),
        f"gross_profit (p{gp_f.source.page})",
        gp_f.value,
    )


def rule_cf_three_components_sum(facts_by_metric: Dict[str, List[Fact]]):
    """ocf + icf + fcf == cf_net."""
    ocf = _require(facts_by_metric, "operating_cf_net")
    icf = _require(facts_by_metric, "investing_cf_net")
    fcf = _require(facts_by_metric, "financing_cf_net")
    cfnet = _require(facts_by_metric, "cf_net")
    if not (ocf and icf and fcf and cfnet):
        return None
    ocf_f = _pick_main(ocf)
    icf_f = _pick_main(icf)
    fcf_f = _pick_main(fcf)
    net_f = _pick_main(cfnet)
    left = ocf_f.value + icf_f.value + fcf_f.value
    return (
        f"ocf + icf + fcf (p{ocf_f.source.page}+p{icf_f.source.page}+p{fcf_f.source.page})",
        round(left, 6),
        f"cf_net (p{net_f.source.page})",
        net_f.value,
    )


BUILTIN_RULES: List[Rule] = [
    Rule(
        rule_id="BS-IDENTITY",
        description="Balance sheet identity: total_asset = total_liability + total_equity",
        metric_ids_required=["total_asset", "total_liability", "total_equity"],
        evaluator=rule_balance_sheet_identity,
    ),
    Rule(
        rule_id="IS-GROSS-PROFIT",
        description="Income statement: operating_revenue − operating_cost = gross_profit",
        metric_ids_required=["operating_revenue", "operating_cost", "gross_profit"],
        evaluator=rule_revenue_minus_cost_equals_gross_profit,
    ),
    Rule(
        rule_id="CF-SUM",
        description="Cash flow: operating + investing + financing = net change",
        metric_ids_required=["operating_cf_net", "investing_cf_net", "financing_cf_net", "cf_net"],
        evaluator=rule_cf_three_components_sum,
    ),
]


# ---------------------------------------------------------------------------
# Evaluation result
# ---------------------------------------------------------------------------

@dataclass
class RuleResult:
    rule: Rule
    status: str                 # "PASS" | "MISMATCH" | "INCOMPLETE"
    left_label: str = ""
    left_value: float = 0.0
    right_label: str = ""
    right_value: float = 0.0
    gap: float = 0.0
    gap_pct: float = 0.0


def evaluate_rule(rule: Rule, all_facts: List[Fact]) -> RuleResult:
    """Run one rule against the fact graph."""
    # Group by metric_id
    facts_by_metric: Dict[str, List[Fact]] = {}
    for f in all_facts:
        facts_by_metric.setdefault(f.metric_id, []).append(f)

    # Check completeness
    missing = [m for m in rule.metric_ids_required if m not in facts_by_metric]
    if missing:
        return RuleResult(rule=rule, status="INCOMPLETE")

    result = rule.evaluator(facts_by_metric)
    if result is None:
        return RuleResult(rule=rule, status="INCOMPLETE")

    left_label, left_val, right_label, right_val = result
    gap = left_val - right_val
    ref = max(abs(left_val), abs(right_val)) or 1.0
    gap_pct = abs(gap) / ref

    status = "PASS" if gap_pct <= TOLERANCE else "MISMATCH"

    return RuleResult(
        rule=rule,
        status=status,
        left_label=left_label,
        left_value=left_val,
        right_label=right_label,
        right_value=right_val,
        gap=round(gap, 6),
        gap_pct=round(gap_pct * 100, 3),
    )


def evaluate_all(all_facts: List[Fact]) -> List[RuleResult]:
    return [evaluate_rule(r, all_facts) for r in BUILTIN_RULES]
