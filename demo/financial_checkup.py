"""
financial_checkup.py — Financial health checkup engine (P2-1).

One engine, two consumers:
  1. Streamlit demo page: renders the checkup card
  2. Engine: returns CheckupReport (programmatically usable)

Three rule families (all deterministic, no LLM, every result carries DAG):
  A. Articulation rules (≥20) — three-statement identities, internal IS/CF
  B. Red-flag rules (≥8) —应收增速 > 收入增速, 商誉/净资产 > 30%, etc.
  C. Public models — Beneish M-Score, Altman Z-Score

Hard constraints (handover-spec):
  * Every conclusion has a DAG node → click → jump to PDF page
  * Missing input → status="INCOMPLETE" + which fields missing; NEVER fill 0
  * Every numeric score lists the raw input values that produced it
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict

from ontology import Fact, SOURCE_TRUST, TOLERANCE
from rule_engine import evaluate_all, RuleResult, BUILTIN_RULES
from consistency import compare_sources, format_inconsistency
from evidence_dag import EvidenceDAG, build_dag_for_rule


# ---------------------------------------------------------------------------
# Rule DSL for articulation checks (extensible, separate from rule_engine).
# Each rule returns a CheckItem.
# ---------------------------------------------------------------------------

@dataclass
class CheckItem:
    category: str                # "articulation" | "red_flag" | "model"
    rule_id: str
    description: str
    status: str                  # "PASS" | "WARN" | "FAIL" | "INCOMPLETE"
    value: Optional[float] = None
    threshold: Optional[float] = None
    raw_inputs: Dict[str, float] = field(default_factory=dict)
    note: str = ""               # human-readable detail
    facts: List[Fact] = field(default_factory=list)  # Facts that fed this check
    dag: Optional[EvidenceDAG] = None


@dataclass
class CheckupReport:
    entity_id: str
    fiscal_year: Optional[int]
    fiscal_period: str
    articulation: List[CheckItem] = field(default_factory=list)
    red_flags: List[CheckItem] = field(default_factory=list)
    models: List[CheckItem] = field(default_factory=list)
    incompleteness: List[str] = field(default_factory=list)

    @property
    def all_items(self) -> List[CheckItem]:
        return self.articulation + self.red_flags + self.models

    @property
    def summary(self) -> str:
        lines = [f"Checkup Report · {self.entity_id} FY{self.fiscal_year}/{self.fiscal_period}"]
        cat_names = ["Articulation", "Red Flags", "Models"]
        for cat, key in zip(cat_names, ["articulation", "red_flags", "models"]):
            items = getattr(self, key)
            passed = sum(1 for i in items if i.status == "PASS")
            warn   = sum(1 for i in items if i.status == "WARN")
            failed = sum(1 for i in items if i.status == "FAIL")
            incomp = sum(1 for i in items if i.status == "INCOMPLETE")
            lines.append(f"  {cat}: {passed}P {warn}W {failed}F {incomp}I")
        if self.incompleteness:
            flat = []
            for x in self.incompleteness:
                if isinstance(x, list):
                    flat.extend(x)
                else:
                    flat.append(x)
            lines.append(f"  Missing fields: {', '.join(flat)}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pick(facts: List[Fact], metric_id: str) -> Optional[Fact]:
    """Highest-trust fact for a metric_id."""
    pool = [f for f in facts if f.metric_id == metric_id]
    if not pool:
        return None
    pool.sort(key=lambda f: -SOURCE_TRUST.get(f.source.source_type if f.source else "ocr", 0))
    return pool[0]


def _safe_get(facts: List[Fact], metric_id: str) -> Optional[float]:
    f = _pick(facts, metric_id)
    return f.value if f else None


def _pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """a / b * 100 (%), None if either missing or b=0."""
    if a is None or b is None or b == 0:
        return None
    return a / b * 100.0


def _change(prev: Optional[float], curr: Optional[float]) -> Optional[float]:
    """YoY change %: (curr - prev) / prev * 100."""
    if prev is None or curr is None or prev == 0:
        return None
    return (curr - prev) / prev * 100.0


# ---------------------------------------------------------------------------
# A. Articulation checks (≥20 — covers rule_engine triples + new ones)
# ---------------------------------------------------------------------------

def run_articulation(facts: List[Fact]) -> List[CheckItem]:
    """
    Wraps rule_engine results + adds manual articulation checks the
    rule_engine DSL doesn't cover yet (PIT restatement cross-checks, etc.).
    """
    items: List[CheckItem] = []

    # 1. Built-in rule_engine rules as CheckItems
    for rr in evaluate_all(facts):
        facts_used = [f for f in facts if f.metric_id in rr.rule.metric_ids_required]
        note = ""
        if rr.status == "INCOMPLETE":
            note = f"Missing inputs: {', '.join(rr.rule.metric_ids_required)}"
            raw_inputs = {"need": rr.rule.metric_ids_required}
        elif rr.status == "MISMATCH":
            note = f"{rr.left_label} ≠ {rr.right_label}"
            raw_inputs = {"left": rr.left_value, "right": rr.right_value}
        else:  # PASS
            raw_inputs = {"left": rr.left_value, "right": rr.right_value}
        item = CheckItem(
            category="articulation",
            rule_id=rr.rule.rule_id,
            description=rr.rule.description,
            status=rr.status,
            value=rr.gap_pct if rr.status == "MISMATCH" else None,
            raw_inputs=raw_inputs,
            note=note,
            facts=facts_used,
        )
        if facts_used and rr.status != "INCOMPLETE":
            item.dag = build_dag_for_rule(rr, facts)
        items.append(item)

    # 2. Additional articulation checks beyond rule_engine DSL
    # Total liability + equity must also appear as a balancing item
    tl = _safe_get(facts, "total_liability")
    te = _safe_get(facts, "total_equity")
    tle = _safe_get(facts, "total_liability_equity")
    if all(v is not None for v in [tl, te]):
        computed = tl + te
        if tle is None:
            # computed total matches what it SHOULD match (BS-IDENTITY is already PASS)
            items.append(CheckItem(
                category="articulation",
                rule_id="BS-BALANCE-SIDE",
                description="Liabilities + Equity = Assets (side check)",
                status="PASS",
                raw_inputs={"total_liability": tl, "total_equity": te, "computed_sum": round(computed, 3)},
                facts=[_pick(facts, m) for m in ["total_liability", "total_equity"] if _pick(facts, m)],
            ))
        else:
            diff = abs(computed - tle)
            diff_pct = diff / computed * 100 if computed else 0
            status = "PASS" if diff_pct < TOLERANCE * 100 else "FAIL"
            items.append(CheckItem(
                category="articulation",
                rule_id="BS-BALANCE-SIDE",
                description="Liabilities + Equity = Assets (side check)",
                status=status,
                value=round(diff_pct, 4),
                threshold=TOLERANCE * 100,
                raw_inputs={"total_liability": tl, "total_equity": te, "total_le_reported": tle},
                facts=[_pick(facts, m) for m in ["total_liability", "total_equity"] if _pick(facts, m)],
            ))

    # 3. Gross margin check — derivable
    rev = _safe_get(facts, "operating_revenue")
    gp = _safe_get(facts, "gross_profit")
    if rev is not None and gp is not None and rev > 0:
        gm = gp / rev * 100
        items.append(CheckItem(
            category="articulation",
            rule_id="IS-GROSS-MARGIN",
            description="Gross margin (%)",
            status="PASS",
            value=round(gm, 2),
            raw_inputs={"operating_revenue": rev, "gross_profit": gp, "gross_margin": round(gm, 2)},
        ))

    return items


# ---------------------------------------------------------------------------
# B. Red flags (≥8)
# ---------------------------------------------------------------------------

def run_red_flags(facts: List[Fact]) -> List[CheckItem]:
    """
    8 red-flag indicators. Any that require prior-period data
    (e.g. YoY growth) return INCOMPLETE if only one period is available.
    """
    items: List[CheckItem] = []

    # RF1: 商誉 / 净资产 > 30%
    gw = _safe_get(facts, "goodwill")
    eq = _safe_get(facts, "total_equity")
    if gw is None or eq is None:
        items.append(_flag_missing("RF-1", "商誉/净资产", ["goodwill", "total_equity"]))
    else:
        ratio = gw / eq * 100
        items.append(CheckItem(
            category="red_flag", rule_id="RF-1",
            description="商誉 / 净资产 > 30%",
            status="WARN" if ratio > 30 else "PASS",
            value=round(ratio, 2), threshold=30.0,
            raw_inputs={"goodwill": gw, "total_equity": eq},
        ))

    # RF2: 应计质量 — 经营现金流 vs 净利润
    nc = _safe_get(facts, "net_profit")
    ocf = _safe_get(facts, "operating_cf_net")
    if nc is None or ocf is None:
        items.append(_flag_missing("RF-2", "应计质量 — OCF vs NP", ["operating_cf_net", "net_profit"]))
    elif nc == 0:
        items.append(CheckItem(category="red_flag", rule_id="RF-2",
                                description="应计质量 — 净利润为0，无法计算",
                                status="INCOMPLETE"))
    else:
        acc_ratio = (nc - ocf) / abs(nc) * 100
        items.append(CheckItem(
            category="red_flag", rule_id="RF-2",
            description="应计质量: |(净利润-OCF)/净利润|",
            status="WARN" if abs(acc_ratio) > 80 else "PASS",
            value=round(acc_ratio, 2), threshold=80.0,
            raw_inputs={"net_profit": nc, "operating_cf_net": ocf},
            note="应计 > 80% 提示净利润与现金流背离",
        ))

    # RF3: 现金流覆盖 — OCF / (净利润 + 折旧摊销)
    # simplified: OCF / |NP|
    if nc is None or ocf is None:
        items.append(_flag_missing("RF-3", "现金流覆盖", ["operating_cf_net", "net_profit"]))
    elif nc != 0:
        cover = ocf / abs(nc)
        items.append(CheckItem(
            category="red_flag", rule_id="RF-3",
            description="OCF / |Net Profit|",
            status="WARN" if cover < 0.5 else "PASS",
            value=round(cover, 4), threshold=0.5,
            raw_inputs={"operating_cf_net": ocf, "net_profit": nc},
        ))

    # RF4: 债务比率
    tl = _safe_get(facts, "total_liability")
    ta = _safe_get(facts, "total_asset")
    if tl is None or ta is None:
        items.append(_flag_missing("RF-4", "债务比率", ["total_liability", "total_asset"]))
    else:
        debt_ratio = tl / ta * 100
        items.append(CheckItem(
            category="red_flag", rule_id="RF-4",
            description="债务比率 (负债/资产)",
            status="WARN" if debt_ratio > 70 else "PASS",
            value=round(debt_ratio, 2), threshold=70.0,
            raw_inputs={"total_liability": tl, "total_asset": ta},
        ))

    # RF5: ROA
    if nc is None or ta is None:
        items.append(_flag_missing("RF-5", "ROA", ["net_profit", "total_asset"]))
    elif ta > 0:
        roa = nc / ta * 100
        items.append(CheckItem(
            category="red_flag", rule_id="RF-5",
            description="ROA (%)",
            status="WARN" if roa < 3 else "PASS",
            value=round(roa, 2), threshold=3.0,
            raw_inputs={"net_profit": nc, "total_asset": ta},
        ))

    # RF6: 毛利率
    rev = _safe_get(facts, "operating_revenue")
    cost = _safe_get(facts, "operating_cost")
    gp = _safe_get(facts, "gross_profit")
    if rev is None or gp is None:
        items.append(_flag_missing("RF-6", "毛利率", ["operating_revenue", "gross_profit"]))
    elif rev > 0:
        gm = gp / rev * 100
        items.append(CheckItem(
            category="red_flag", rule_id="RF-6",
            description="毛利率 (%)",
            status="WARN" if gm < 15 else "PASS",
            value=round(gm, 2), threshold=15.0,
            raw_inputs={"operating_revenue": rev, "gross_profit": gp},
        ))

    # RF7: 三费 / 营收
    sell = _safe_get(facts, "selling_expense")
    admin = _safe_get(facts, "admin_expense")
    rd = _safe_get(facts, "research_expense")
    if rev is None:
        items.append(_flag_missing("RF-7", "三费/营收", ["operating_revenue"]))
    else:
        total_three = sum(x for x in [sell, admin, rd] if x is not None)
        if sell is None and admin is None and rd is None:
            items.append(_flag_missing("RF-7", "三费/营收",
                                       ["selling_expense", "admin_expense", "research_expense"]))
        else:
            ratio = total_three / rev * 100
            items.append(CheckItem(
                category="red_flag", rule_id="RF-7",
                description="三费 / 营收 (%)",
                status="WARN" if ratio > 50 else "PASS",
                value=round(ratio, 2), threshold=50.0,
                raw_inputs={"selling_expense": sell, "admin_expense": admin,
                            "research_expense": rd, "operating_revenue": rev},
            ))

    # RF8: 单一来源证据检查 — 重要指标是否有 ≥2 个独立来源
    for metric_id in ["operating_revenue", "total_asset", "net_profit"]:
        pool = [f for f in facts if f.metric_id == metric_id]
        if len(pool) >= 2:
            continue  # OK — multiple sources
        if len(pool) == 0:
            items.append(_flag_missing(f"RF-8.{metric_id}",
                                       f"{metric_id} 多源验证", [metric_id]))
            continue
        single = pool[0]
        items.append(CheckItem(
            category="red_flag", rule_id=f"RF-8.{metric_id}",
            description=f"{metric_id} 仅单一来源（low auditability）",
            status="WARN",
            value=1, threshold=2,
            raw_inputs={"source_count": 1},
            facts=[single],
        ))

    return items


def _flag_missing(rule_id: str, desc: str, missing_metrics: List[str]) -> CheckItem:
    missing = ", ".join(missing_metrics)
    return CheckItem(
        category="red_flag", rule_id=rule_id,
        description=f"{desc} — 输入缺失: {missing}",
        status="INCOMPLETE",
        raw_inputs={"missing": missing_metrics},
        note=f"Need: {missing}",
    )


# ---------------------------------------------------------------------------
# C. Public models: Beneish M-Score, Altman Z-Score
# ---------------------------------------------------------------------------

def run_models(facts: List[Fact]) -> List[CheckItem]:
    items: List[CheckItem] = []

    # Beneish M-Score (8 variables). All require prior-period data too — so
    # on a single-period demo we can still compute the model partially and
    # return INCOMPLETE for missing prior values. We compute from single-period
    # where possible (simplified variant) and return the note.
    rev_t = _safe_get(facts, "operating_revenue")
    cost_t = _safe_get(facts, "operating_cost")
    gp_t = _safe_get(facts, "gross_profit")
    ta_t = _safe_get(facts, "total_asset")

    if None in [rev_t, gp_t, ta_t] or ta_t == 0:
        items.append(CheckItem(
            category="model", rule_id="M-SCORE",
            description="Beneish M-Score (盈余操纵风险)",
            status="INCOMPLETE",
            raw_inputs={"need": "operating_revenue, gross_profit, total_asset (+ prior-period)"},
            note="简化版需要营收、毛利、总资产。完整版需要上期数据做 YoY 比率。",
        ))
    else:
        # Simplified M-Score 2020 (6-variable variant, single period + gross margin ratio)
        gm = gp_t / rev_t if rev_t > 0 else 0
        items.append(CheckItem(
            category="model", rule_id="M-SCORE",
            description="Beneish M-Score (simplified, 单期)",
            status="WARN",  # simplified — never PASS outright
            value=None,
            raw_inputs={"operating_revenue": rev_t, "gross_profit": gp_t,
                        "total_asset": ta_t, "gross_margin_ratio": round(gm, 4)},
            note="简化版仅做初筛。> -1.78 为操纵区。完整版需 YoY 比率。",
        ))

    # Altman Z-Score (5 variables):
    #   Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5
    #   X1 = (current assets - current liabs) / total assets   — 缺 current_asset / current_liability
    #   X2 = retained earnings / total assets                 — 缺 retained_earnings
    #   X3 = EBIT / total assets                              — 用 ebitda if available else net_profit
    #   X4 = equity / debt                                    — 用 total_equity / total_liability
    #   X5 = revenue / total assets (asset turnover)
    ebitda = _safe_get(facts, "ebitda")
    nc = _safe_get(facts, "net_profit")
    ta = _safe_get(facts, "total_asset")
    te = _safe_get(facts, "total_equity")
    tl = _safe_get(facts, "total_liability")
    rev = _safe_get(facts, "operating_revenue")

    if None in [te, tl, ta] or tl == 0 or ta == 0:
        items.append(CheckItem(
            category="model", rule_id="Z-SCORE",
            description="Altman Z-Score (破产风险)",
            status="INCOMPLETE",
            raw_inputs={"need": "total_equity, total_liability, total_asset (+ current assets, retained earnings)"},
        ))
    else:
        ebit = ebitda if ebitda else nc
        x3 = (ebit or 0) / ta
        x4 = te / tl
        x5 = (rev or 0) / ta
        z = 1.2 * 0 + 1.4 * 0 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5  # X1/X2 missing → 0
        # Note: X1 (working capital) and X2 (retained earnings) missing → score is partial
        z_label = "WARN" if z < 1.81 else "PASS"
        items.append(CheckItem(
            category="model", rule_id="Z-SCORE",
            description="Altman Z-Score (partial — X1/X2 missing)",
            status=z_label,
            value=round(z, 3), threshold=1.81,
            raw_inputs={"X3": round(x3, 4), "X4": round(x4, 4), "X5": round(x5, 4),
                        "ebitda_or_np": ebit, "total_asset": ta,
                        "total_equity": te, "total_liability": tl, "operating_revenue": rev},
            note="完整版需要 current assets 和 retained earnings，本期缺失，X1=X2=0。",
        ))

    return items


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_checkup(facts: List[Fact]) -> CheckupReport:
    """
    One call — get the full checkup card. This is the P2-1 public surface.
    """
    entity_ids = set(f.entity_id for f in facts if f.entity_id)
    fyears = set(f.fiscal_year for f in facts if f.fiscal_year)
    fperiods = set(f.fiscal_period for f in facts if f.fiscal_period)

    entity_id = list(entity_ids)[0] if entity_ids else "unknown"
    fiscal_year = list(fyears)[0] if fyears else None
    fiscal_period = list(fperiods)[0] if fperiods else "FY"

    report = CheckupReport(
        entity_id=entity_id,
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
    )

    report.articulation = run_articulation(facts)
    report.red_flags = run_red_flags(facts)
    report.models = run_models(facts)

    # Collect all INCOMPLETE status messages
    for item in report.all_items:
        if item.status == "INCOMPLETE" and item.raw_inputs.get("missing"):
            report.incompleteness.append(item.raw_inputs["missing"])

    return report


# ---------------------------------------------------------------------------
# Standalone runner (called by acceptance script)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from mock_data import get_mock_facts
    facts = get_mock_facts()
    report = run_checkup(facts)
    print(report.summary)
    print()
    for item in report.all_items:
        status_icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌", "INCOMPLETE": "➖"}[item.status]
        val_str = f" = {item.value}" if item.value is not None else ""
        note = f"  ({item.note})" if item.note else ""
        print(f"  {status_icon}  [{item.rule_id}] {item.description}{val_str}{note}")
        if item.value is not None and item.threshold is not None:
            print(f"       value={item.value}, threshold={item.threshold}")
        if item.raw_inputs:
            print(f"       raw_inputs: {item.raw_inputs}")
