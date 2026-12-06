"""
mock_data.py — Fake annual report content with intentional numeric inconsistencies.

This simulates what Docling / sec-parser would produce after parsing a real
A-share annual report: a list of evidence blocks, each with page number,
bounding box, source type, and text.

INTENTIONALLY BUILT IN: three different values for the same metric (revenue)
across main text, table, and footnote — so the consistency engine has
something real to flag on Day 3 of the build plan.
"""

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class EvidenceBlock:
    """A single evidence block extracted from a document."""
    metric: str            # Normalized metric name, e.g. "营业收入", "operating_revenue"
    value: float           # Numeric value (in 亿元 for this demo)
    unit: str              # "亿元", "万元", "%" ...
    source_type: str       # "main_text" | "table" | "footnote" | "xbrl" | "ocr"
    page: int              # 1-indexed page number
    bbox: tuple            # (x0, y0, x1, y1) bounding box on the page
    text_snippet: str      # The raw text that was parsed
    footnote_id: Optional[str] = None  # If source_type is footnote, which one


# ---------------------------------------------------------------------------
# Mock evidence — this is what comes out of the document ingestion layer.
# Revenue has THREE different values on purpose (to trigger the consistency engine).
# ---------------------------------------------------------------------------

MOCK_EVIDENCE: List[EvidenceBlock] = [
    # --- Revenue (经营收入) — THREE VALUES, inconsistent ---
    EvidenceBlock(
        metric="operating_revenue",
        value=12.30,
        unit="亿元",
        source_type="main_text",
        page=7,
        bbox=(120, 580, 720, 620),
        text_snippet="2024年公司实现营业收入12.3亿元，同比增长8.2%。"
    ),
    EvidenceBlock(
        metric="operating_revenue",
        value=12.28,
        unit="亿元",
        source_type="table",
        page=15,
        bbox=(100, 340, 780, 380),
        text_snippet="营业收入\t\t1,228,000,000"
    ),
    EvidenceBlock(
        metric="operating_revenue",
        value=12.31,
        unit="亿元",
        source_type="footnote",
        footnote_id="注12",
        page=47,
        bbox=(140, 720, 740, 760),
        text_snippet="注12：营业收入合并口径调整后为12.31亿元，与管理层讨论存在0.01亿元差异系汇率折算所致。"
    ),

    # --- Operating cash flow (经营性现金流净额) — CONSISTENT across two sources ---
    EvidenceBlock(
        metric="operating_cf_net",
        value=1.85,
        unit="亿元",
        source_type="table",
        page=47,
        bbox=(140, 520, 760, 560),
        text_snippet="经营活动产生的现金流量净额\t\t185,000,000"
    ),
    EvidenceBlock(
        metric="operating_cf_net",
        value=1.85,
        unit="亿元",
        source_type="main_text",
        page=7,
        bbox=(120, 640, 720, 660),
        text_snippet="2024年经营性现金流量净额为1.85亿元。"
    ),

    # --- Overseas revenue % — NOT DISCLOSED anywhere (honest refusal test) ---
    # Deliberately missing from MOCK_EVIDENCE.
]


def get_evidence_blocks() -> List[EvidenceBlock]:
    """
    Public API. Day 1 of the build plan: replace the body of this function
    with Docling / sec-parser parsing and return real blocks from a real PDF.
    """
    return MOCK_EVIDENCE


def metric_sources(metric: str) -> List[EvidenceBlock]:
    """Filter evidence blocks to those mentioning a given metric."""
    return [b for b in get_evidence_blocks() if b.metric == metric]
