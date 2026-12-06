"""
mock_data.py — Fake annual report EvidenceBlocks + extracted CandidateFacts
+ normalized Facts for demo / tests.

Built with intentional inconsistencies (revenue ≠ revenue ≠ revenue across
main_text / table / footnote) so the consistency engine has real issues to
flag. All other metrics are consistent so rules can PASS.

Single pipeline enforced everywhere:
  EvidenceBlock → CandidateFact → Fact (through ontology.normalize)
"""

from dataclasses import dataclass
from typing import Optional

from ontology import EvidenceBlock, SourceRef, ValuationBasis, normalize


MOCK_ENTITY = "600519.SH"
MOCK_FY = 2024
MOCK_REPORT_DATE = "2025-04-26"


# ---------------------------------------------------------------------------
# Step 1: EvidenceBlocks — raw PDF ingestion output. Only has source
# locations + text_snippet + metric_name_hint. NO numeric value here —
# the extractor (Step 2) is where value/unit get pulled.
# ---------------------------------------------------------------------------

def _block(**kw) -> EvidenceBlock:
    defaults = dict(
        document_id="mock_2024_annual_report.pdf",
        entity_id=MOCK_ENTITY,
        fiscal_year=MOCK_FY,
        fiscal_period="FY",
        report_date=MOCK_REPORT_DATE,
        block_id="",          # filled below
        bbox=(100.0, 100.0, 600.0, 140.0),
    )
    defaults.update(kw)
    if not defaults["block_id"]:
        # Deterministic block_id from (document, page, metric_name_hint)
        defaults["block_id"] = (
            f"{defaults['document_id'].replace('.pdf', '')}"
            f"_p{defaults.get('page', 0)}"
            f"_{defaults.get('metric_name_hint', 'x')}"
        )
    return EvidenceBlock.make(**defaults)


def get_evidence_blocks() -> list[EvidenceBlock]:
    return [
        # Revenue — THREE different values (intentional inconsistency)
        _block(metric_name_hint="operating_revenue",
               source_type="main_text", page=7, bbox=(120, 580, 720, 620),
               text_snippet="2024年公司实现营业收入12.3亿元，同比增长8.2%。"),
        _block(metric_name_hint="operating_revenue",
               source_type="table", page=15, bbox=(100, 340, 780, 380),
               text_snippet="营业收入\t\t1,228,000,000"),
        _block(metric_name_hint="operating_revenue", footnote_id="注12",
               source_type="footnote", page=47, bbox=(140, 720, 740, 760),
               text_snippet="注12：营业收入合并口径调整后为12.31亿元，与管理层讨论存在0.01亿元差异系汇率折算所致。"),

        # Operating CF — CONSISTENT
        _block(metric_name_hint="operating_cf_net",
               source_type="table", page=47, bbox=(140, 520, 760, 560),
               text_snippet="经营活动产生的现金流量净额\t\t185,000,000"),
        _block(metric_name_hint="operating_cf_net",
               source_type="main_text", page=7, bbox=(120, 640, 720, 660),
               text_snippet="2024年经营性现金流量净额为1.85亿元。"),

        # Balance sheet (perfect identity)
        _block(metric_name_hint="total_asset",
               source_type="table", page=12, bbox=(100, 100, 600, 140),
               text_snippet="资产合计\t\t100,000,000,000"),
        _block(metric_name_hint="total_liability",
               source_type="table", page=12, bbox=(100, 140, 600, 180),
               text_snippet="负债合计\t\t60,000,000,000"),
        _block(metric_name_hint="total_equity",
               source_type="table", page=12, bbox=(100, 180, 600, 220),
               text_snippet="股东权益合计\t40,000,000,000"),

        # Income statement (12.28 - 8.0 = 4.28)
        _block(metric_name_hint="operating_cost",
               source_type="table", page=15, bbox=(100, 400, 780, 440),
               text_snippet="营业成本\t\t800,000,000"),
        _block(metric_name_hint="gross_profit",
               source_type="table", page=15, bbox=(100, 440, 780, 480),
               text_snippet="毛利润\t\t428,000,000"),
    ]


# ---------------------------------------------------------------------------
# Step 2: CandidateFact — the extractor (mock here) pulls a numeric value
# and unit from each EvidenceBlock. In production this is LLM/rule-based.
# ---------------------------------------------------------------------------

@dataclass
class CandidateFact:
    metric_name: str     # raw name before normalization (e.g. "营业收入")
    value: float
    unit: str
    quote: str           # exact text snippet that produced the value (hash-check anchor)
    evidence_block: EvidenceBlock


def _extract_mock(block: EvidenceBlock) -> Optional[CandidateFact]:
    """
    Hardcoded mock extractor — one per block. In production: Docling →
    rule-based parser + optional LLM. Must return None if the block has
    no clearly identifiable numeric value (honest refusal).
    """
    text = block.text_snippet
    hints = {
        "营业收入12.3亿元":  ("operating_revenue", 12.30, "亿元"),
        "1,228,000,000":    ("operating_revenue", 12.28, "亿元"),
        "12.31亿元":        ("operating_revenue", 12.31, "亿元"),
        "现金流量净额\t\t185,000,000": ("operating_cf_net", 1.85, "亿元"),
        "现金流量净额为1.85亿元":      ("operating_cf_net", 1.85, "亿元"),
        "资产合计\t\t100,000,000,000": ("total_asset", 1000.0, "亿元"),
        "负债合计\t\t60,000,000,000": ("total_liability", 600.0, "亿元"),
        "股东权益合计\t40,000,000,000": ("total_equity", 400.0, "亿元"),
        "营业成本\t\t800,000,000":    ("operating_cost", 8.0, "亿元"),
        "毛利润\t\t428,000,000":      ("gross_profit", 4.28, "亿元"),
    }
    for needle, (mn, val, unit) in hints.items():
        if needle in text:
            return CandidateFact(
                metric_name=mn, value=val, unit=unit,
                quote=text, evidence_block=block,
            )
    return None


# ---------------------------------------------------------------------------
# Step 3: EvidenceBlock → CandidateFact → Fact (single pipeline).
# ---------------------------------------------------------------------------

def get_candidate_facts() -> list[CandidateFact]:
    candidates = []
    for blk in get_evidence_blocks():
        c = _extract_mock(blk)
        if c:
            candidates.append(c)
    return candidates


def get_mock_facts() -> list:
    """
    The ONLY place Facts are assembled for tests/demos.
    Pipeline enforced: EvidenceBlock → CandidateFact → ontology.normalize → Fact.
    """
    facts = []
    for cand in get_candidate_facts():
        eb = cand.evidence_block
        src = eb.to_source_ref()
        fact = normalize(
            candidate_metric=cand.metric_name,
            value=cand.value,
            source=src,
            unit=cand.unit,
            entity_id=eb.entity_id,
            fiscal_year=eb.fiscal_year,
            fiscal_period=eb.fiscal_period,
            report_date=eb.report_date,
        )
        if fact:
            facts.append(fact)
    return facts


# ---------------------------------------------------------------------------
# Legacy compat (deprecated — use get_mock_facts / get_evidence_blocks above).
# These functions exist only so app.py (which drives the Streamlit demo)
# keeps working without a full rewrite. They will be removed in P1-3.
# ---------------------------------------------------------------------------

def metric_sources(metric_id: str) -> list:
    """Deprecated compatibility shim. Use get_mock_facts() filtered by metric_id."""
    return [f for f in get_mock_facts() if f.metric_id == metric_id]
