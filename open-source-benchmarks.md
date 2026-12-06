# Open-Source Landscape Benchmark

This document classifies the open-source financial-agent ecosystem and anchors **what we build on vs. what is uniquely ours**. The takeaway: infrastructure and pipelines are copyable. The **audit fidelity layer** and **A-share cross-check engine** are not.

---

## 1. Three Categories

Existing projects cluster neatly into three buckets. None of them natively do what we do.

| Category | Representative Projects | Core Goal |
|---|---|---|
| **Multi-agent investment research** | TradingAgents (TauricResearch), FinRobot (AI4FinanceFoundation), Vibe‑Research | Generate investment theses, write reports, debate bull/bear cases |
| **Document RAG / financial statement parsing** | sec‑ai, sec‑parser, Docling, FinRAG, due‑diligence‑agents | Extract text and structured data from filings |
| **Data acquisition layer** | OpenEDGAR, a‑stock‑data | Pull announcements, prices, XBRL, MCP-exposed feeds |

**What nobody does natively:** Clickable page-level back-references + cross-position numeric consistency checking + honest refusal.

---

## 2. What to Copy (Safe Copy: Architecture, Pipelines, Components)

### 2.1 TradingAgents (TauricResearch)
- **Copy:** Multi-agent orchestration pattern, task decomposition, tool-call scheduling, debate/verification state machine, LangGraph workflow template
- **Why it's weak for us:** Center of gravity is investment theses and bull/bear debate. No strong evidence provenance, no numeric consistency checks, hallucination-prone. Optimized for **convincing output**, not **auditable output**.
- **Our twist:** Retarget the "debate agent" into a **verification agent** — it doesn't debate bull/bear; it cross-checks source conflicts.

### 2.2 FinRobot (AI4FinanceFoundation)
- **Copy:** Financial metric extraction pipeline, earnings-call QA prompt patterns, structured financial field extraction logic
- **Why it's weak for us:** Built for US SEC filings and academic demos. Poor handling of A-share PDFs — mixed scanned documents, irregular table layouts, scattered footnotes. Citations are weak; no page-level anchoring; does not proactively flag contradictions.
- **Our twist:** Adapt to A-share filings. Add table / main-text / footnote triple-source comparison.

### 2.3 sec‑ai / sec‑parser / Docling
- **Copy:** PDF/HTML financial filing parsing, XBRL parsing, block-level structuring, **position metadata extraction** (bounding boxes, page numbers), document ingestion pipeline. Docling in particular converts documents into structured documents with position marks — perfect for provenance.
- **Why it's weak for us:** Optimized for US SEC filings. Adaptation for Chinese annual report layouts, scanned PDFs, and consolidated-footnote structures is weak. Only does "extraction," never "cross-check audit."
- **Our twist:** Build A-share annual report position anchoring. Generate clickable back-references — the frontend opens the PDF and jumps to the exact text block.

### 2.4 FinRAG / due‑diligence‑agents
- **Copy:** Grounded-citation philosophy, source verification, refusal mechanism (no evidence → don't answer), evidence bound to text-block architecture. dd‑agents is literally about due-diligence cross-referencing — directionally the closest to us.
- **Why it's weak for us:** Most projects do "find a text snippet as evidence," not "numerical values across multiple pieces of evidence must be consistent." Confidence scoring is simplistic; no accounting-standard calibration rules.
- **Our twist:** Upgrade from single-evidence citation to a **multi-evidence consistency graph**. On conflict, highlight in red. Output a calibrated confidence score.

### 2.5 a‑stock‑data / Vibe‑Research (Phoenix Tree)
- **Copy:** A-share announcement / annual-report metadata fetching, MCP-exposed interfaces, local-document workbench pattern
- **Why it's weak for us:** Optimized for analyst productivity (get data fast, write research fast), not audit verification. Validation logic is shallow.
- **Our twist:** Use as a data-supply layer. Our layer is the audit-verification layer on top.

---

## 3. What Is Uniquely Ours (Hard to Copy)

These three things are the core of the Jidu story. They don't appear in open-source demos because they are engineering-hard, not prompt-hard.

### 3.1 Clickable Page-Level Back-References

A normal RAG writes `Source: page 47`. We output a **clickable anchor**: the frontend opens the PDF, locates the exact text block via its bounding box, and highlights it. OCR-preserved coordinates on scanned PDFs.

Most open-source projects store only a page number, not a bbox anchor.

### 3.2 Cross-Position Numeric Consistency Engine (Accounting Calibration Layer)

This is **not** vector-similarity retrieval. It is **numeric + accounting-standard calibration**:

- Income statement, cash-flow statement, footnotes, and management discussion — does the same metric agree across all four?
- Articulation checks (e.g., assets = liabilities + equity)
- Auto-flag when the same metric uses different definitions in different places (weighted ROE vs. diluted ROE, gross debt vs. total liabilities)

Open-source projects almost always "extract separately" — no dedicated accounting-articulation rule engine. This is where "老师傅行业规则编码进去" lives.

### 3.3 Quantified Confidence Scoring + Honest Refusal

Not a simple "confidence score." Our score comes from:

- Number of independent evidence sources
- Agreement between evidence sources
- Evidence type hierarchy (XBRL structured > in-table > plain-text narrative > OCR-fuzzy block)

**Default behavior:** if no document supports the claim, the agent says "I don't have supporting evidence" instead of fabricating a number.

Most financial agents are optimized to **always give an answer**. Ours is optimized to **refuse when evidence is insufficient**.

### Bonus Differentiators

- **Audit log timeline** — every numeric conclusion carries a full evidence graph + verification path. Exportable to PDF.
- **A-share conflict test corpus** — self-built, publicly benchmarkable (consistency recall, hallucination rate).

---

## 4. Build Plan (5-Day MVP — Jidu Demo Target)

| Day | Task | What We Reuse | What We Add |
|---|---|---|---|
| 1 | Docling + LangGraph ingestion; evidence blocks with page + bbox | Docling parser, LangGraph state machine, FinRAG grounded-citation pattern | A-share layout adaptation |
| 2 | Page-jump frontend back-reference | Streamlit (quickest) | Clickable bbox overlay on PDF preview |
| 3 | Simple numeric consistency logic | Custom | Same metric across 3 positions → auto-detect mismatch, highlight red |
| 4 | Confidence scoring + no-evidence refusal branch | Custom | Evidence-type hierarchy + forced refusal gate |
| 5 | Record 1-minute demo, package Jidu materials | — | Demo script, application form |

---

## 5. Narrative Distinction

What open-source and other startups say:
> *"We build a financial agent that auto-writes research reports, picks stocks, and extracts financial data."*

**What we say:**
> *"We build an auditable financial agent that fixes financial-AI hallucination. Analysts can click any number and jump back to the original page. The system auto-checks report-articulation conflicts. If evidence is missing, it refuses to answer."*

> *Financial institutions don't pay for efficiency. They pay for being able to explain what happened when something goes wrong.*

---

## License Note

All referenced open-source projects use permissive licenses (Apache 2.0, MIT). We **reuse components and patterns, not full projects**. Our contribution is the audit fidelity layer on top — the rule engine, the bbox anchor system, and the consistency graph — all original.
