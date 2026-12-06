# Direction Two: Financial Agent (Use This for Jidu Capital Application)

## One Sentence

**Build an AI research assistant for small-to-medium private equity funds and securities research departments — one that can read documents, run the numbers, and let you audit every step.**

The keyword isn't "fast." It's **"auditable."**

---

## What the Market Looks Like Today

Existing products fall into two categories, and neither solves the real problem:

**Category One: Wind, iFinD, Choice**

Data is comprehensive; AI is a bolt-on. They will never do auditing because **data is their moat. Opening it up for auditing means exposing the foundation.**

**Category Two: Various "AI Writes Research Reports" Tools**

Fast generation, but the output is a black box. Analysts won't submit it directly, and compliance won't sign off.

**There's a gap between the two: nobody is building "AI research reports that can pass compliance."**

**This gap isn't a technical problem — it's a positioning problem. Big companies won't touch it; startups don't think to build it.**

---

## How We're Different

**Others build "generation." We build "auditable generation."**

The difference is three words: **click to inspect.**

- Every conclusion? Click to see which page of the source document it came from.
- Every number? Click to see how it was calculated.
- Every judgment? Click to see who used what model at what time.

**This is a product courage issue, not a technical one. Most teams dare not let users click — because clicking reveals the flaws.**

---

## Five Feature Modules (This Is the Core)

### Module 1: Document Interpretation (With Citations + Cross-Checking)

Upload financial statements, research reports, announcement PDFs. Output structured summaries.

**What ordinary products do:** Extract a paragraph, summarize it into three lines.

**Two extra things we do:**

**1. Page-Level Back-References**

Each conclusion carries superscripts `[1][2]`. Click them and you see the original screenshot + page number + highlighted sentence. Not "this document was referenced" — but "this specific sentence on page 47, paragraph 3, line 2 was referenced."

**2. Cross-Checking**

The same number appears three times — in the main text, in a table, and in a footnote. If they don't match, auto-highlight:

> ⚠️ Revenue figure inconsistency: Main text 1.23B / Table 1.228B / Footnote 1.231B

**No product does this today. Because it requires genuinely understanding the three contexts, not just keyword matching.**

**Only people who've done audits know: when numbers don't line up, that's usually where the problem lives.**

### Module 2: Data Verification (Recalculable)

User states a judgment; the Agent cross-checks whether the data supports it.

> **User:** "This company's gross margin is improving."
> **Agent:** Gross margin over the past three years: 18.2% → 17.9% → 16.4%. **It's worsening. The judgment is unsupported.**

Next to every number:

- Formula (`Gross Margin = (Revenue - Cost) / Revenue`)
- Input values (Revenue 1.23B, Cost 1.028B)
- Source (Page 12, 2025 Annual Report)

**Not giving answers — giving the derivation process.**

### Module 3: Strategy Backtesting (Traceable Conditions)

Natural language → filter conditions → backtest.

> "Companies with ROE above 15% over the past three years and declining debt ratios"

Output: matching list + backtest curve + **the data field and source for each condition.**

**Key: conditions are clickable.** Users can see which ROE definition is used (weighted vs. diluted), and whether "debt ratio" includes minority interest.

**Others give you a curve. We give you a curve plus a manual.**

### Module 4: Audit Log (Timeline View)

A dedicated page listing every step of the session in reverse chronological order:

```
14:02:11  Call pdf_extract   Params: 2025-annual-report.pdf
14:02:19  Call stock_query  Params: 600519, roe, 3y
14:02:23  Call calc         Params: Gross margin formula
14:02:25  Model output      Based on: [1][3][7]
```

**Exportable as PDF. Hand it directly to compliance during reviews.**

**This layer is your core competitive advantage — and the hardest to copy. Because it requires the entire system to be designed for "leaving traces" from day one. You can't bolt it on afterward.**

### Module 5: Confidence Score (Daring to Say "I'm Not Sure")

Every output is automatically tagged:

- 🟢 **Strong Evidence:** Multiple sources agree, data is complete
- 🟡 **Moderate Evidence:** Single source, or partial data missing
- 🔴 **Weak Evidence:** Only indirect inference, or conflicting sources

**Weak evidence must state explicitly "why it's weak."**

> 🔴 Weak Evidence: Cannot confirm the company's overseas revenue share. Not separately disclosed in the annual report. Inferred only from "overseas subsidiaries."

**All AI products pretend to be confident. Daring to say "I'm not sure" is exactly what financial institutions need most.**

---

## Why It Can't Be Copied

**Answering point by point.**

### 1. Surface-Level Features Are Copyable

PDF parsing, backtesting, logging — a skilled engineer can build these in three months. **This part truly has no moat.**

### 2. What Can't Be Copied: The Audit Model Design

Adding a log is not the same as auditing. A real audit model answers:

- Which pieces of evidence back a conclusion?
- What happens when pieces of evidence conflict?
- When the model version changes, how do you trace back historical conclusions?
- When a user changes a parameter, do previous conclusions still hold?

**This is a system design problem, not a feature problem. It requires thinking from the first day about "how to prove I'm not wrong."**

**Most teams do "features first, add logs later." Logs added as an afterthought are just decorations.**

### 3. What Can't Be Copied: Industry Rule Encoding

What counts as "gross margin improving"? When do you use weighted ROE vs. diluted ROE? How do you identify related-party transactions?

**These rules live in senior practitioners' heads, not in documents. You have a quantitative background — you can ask the right people and understand their answers. That takes time to earn.**

### 4. What's Least Copyable: Positioning

**Wind won't build this because they don't want to open their foundational data. Startups won't build this because generating results is faster to ship and easier to raise money with.**

**This spot is empty not because it's hard — but because nobody wants to stand on the side of "letting users audit me."**

**Step into it, and it's yours.**

---

## Comparison Table

| Capability | Wind / iFinD | AI Report Tools | Us |
|---|---|---|---|
| Data coverage | Strong | Weak | Medium (akshare + user uploads) |
| Generation speed | Slow | Fast | Medium |
| Citations on conclusions | Partial | None | **Page-level** |
| Recalculable numbers | None | None | **Yes** |
| Cross-checking | None | None | **Yes** |
| Audit log | None | None | **Yes** |
| Confidence labeling | None | None | **Yes** |
| Dares users to inspect | N/A | No | **Yes** |

**We don't win on features. We win on daring to be audited.**

---

## 5-Day Demo

| Day | Task | Deliverable |
|---|---|---|
| 1 | PDF parsing + page localization | Can extract a passage and mark its page |
| 2 | Structured extraction + superscript back-links | Every conclusion in the summary is clickable |
| 3 | Connect to akshare, implement conditional filtering | One natural language sentence produces results |
| 4 | Add logging layer + confidence tags | Every step recorded, every output scored |
| 5 | Single-page web UI + one sample report | Demo-ready, screenshot-ready |

**Do NOT build: login, multi-user, permissions, deployment. In five days, only build the path that demos.**

**Demo script (deliverable in 3 minutes during an interview):**

1. Upload a real annual report
2. Generate a summary. Click a superscript — see page 47 of the original
3. Ask "is gross margin improving?" Agent says "it's worsening" and lists three years of numbers
4. Open the audit log — see every step you just took
5. Say one line: "This is why it can pass compliance."

---

## Pricing

- **Seat-based:** 20K–50K RMB per analyst per year
- **Per-report:** 5K–20K RMB per deep-dive report
- **Sell seats first** — simpler to account for, easier to renew

**Where the first customers come from:** In the quant circles you already know, find 3 people doing research at small private funds. Let them use it for free for a month. In exchange, get one line: "We'd actually use this."

---

## One Sentence

**Others sell "faster research reports." We sell "reports someone will sign their name to."**

**The financial industry doesn't pay for efficiency. It pays for "being able to explain what happened when something goes wrong."**

---

## Open-Source Landscape — What We Build On, What Is Uniquely Ours

Detailed classification of the open-source ecosystem + copyable components + our three-layer moat is in [`open-source-benchmarks.md`](./open-source-benchmarks.md). Summary below.

### Three Ecosystem Categories

| Category | Examples | Goal |
|---|---|---|
| Multi-agent investment research | TradingAgents, FinRobot, Vibe‑Research | Write reports, debate bulls/bears |
| Document RAG / financial parsing | Docling, sec‑parser, FinRAG, dd‑agents | Extract text + structure from filings |
| Data acquisition layer | OpenEDGAR, a‑stock‑data | Pull announcements, prices, XBRL |

**None natively does:** clickable page-level back-references + cross-position numeric consistency + honest refusal.

### Copyable (Architecture, Pipelines, Components)

- **Docling** → PDF ingestion with page + bbox metadata (perfect for provenance)
- **TradingAgents + LangGraph** → multi-agent orchestration, state machine
- **FinRobot** → financial metric extraction prompt patterns
- **FinRAG / dd‑agents** → grounded-citation architecture, refusal mechanism
- **a‑stock‑data** → A-share document feed as data-supply layer

### Uniquely Ours (Hard to Copy)

1. **Clickable page-level back-references** — frontend locates exact bbox in PDF and highlights it, not just a page number.
2. **Cross-position numeric consistency engine** — numeric + accounting-standard checks (main text / tables / footnotes / MD&A must agree; articulation like assets = liabilities + equity). Rule engine, not vector similarity.
3. **Quantified confidence scoring + honest refusal** — score based on source hierarchy (XBRL > tables > text > OCR) + multi-source agreement; default refusal when evidence is missing.

### Narrative Distinction

**What others say:** *"We build a financial agent that auto-writes research reports, picks stocks, extracts financial data."*

**What we say:** *"We build an auditable financial agent that fixes financial-AI hallucination. Click any number and jump back to the original page. The system auto-checks report-articulation conflicts. If evidence is missing, it refuses to answer."*

### Updated 5-Day MVP (Jidu Demo Target)

| Day | Task | Reuse | Add |
|---|---|---|---|
| 1 | Docling + LangGraph ingestion; evidence blocks with page + bbox | Docling parser, LangGraph, FinRAG grounded-citation | A-share layout adaptation |
| 2 | Page-jump frontend back-reference | Streamlit | Clickable bbox overlay on PDF preview |
| 3 | Numeric consistency logic | — | Same metric across 3 positions → auto-detect mismatch, highlight red |
| 4 | Confidence scoring + no-evidence refusal branch | — | Evidence-type hierarchy + forced refusal gate |
| 5 | Record 1-minute demo, package Jidu materials | — | Demo script + application form |

Demo implementation skeleton lives in [`demo/`](./demo/).

---

## Technical Architecture: Decouple LLM from Truth Judgment

> **Jidu narrative line:** *"We decouple the LLM from the truth judgment. The LLM extracts candidate facts, while a deterministic accounting rule engine and evidence graph decide consistency, with every number traceable back to its original PDF block. This eliminates hallucination for financial audit scenarios."*

The core insight: **verification is neither string matching nor LLM guesswork.** It is a four-layer pipeline — fact normalization → dual verification engines → audit provenance DAG → LLM boundary control — where the LLM is only a candidate-fact extractor, never the final arbiter.

### Layer 1 — Fact Normalization (Ontology)

Normal open-source pattern: LLM reads a sentence and directly emits `revenue = 1234`. The same metric is named differently across main text, tables, and footnotes — so side-by-side comparison produces false conflicts.

**Our pattern:** A stable financial ontology, expressed as structured labels, not prompt text.

Each normalized fact carries:

| Field | Purpose |
|---|---|
| `metric_id` | Stable ID (`operating_cash_flow`, `net_profit`) |
| `valuation_basis` | Consolidated vs. parent-only, YoY vs. period-end, non-recurring included, restated or not |
| `unit`, `currency`, `period` | Units, RMB/USD, annual/half-year |
| `document_id + page + bbox + block_id` | Exact source location |
| `source_type` | `xbrl` / `table` / `main_text` / `footnote` / `ocr` |

**LLM boundary:** the LLM extracts candidate facts. A normalizer maps them to canonical metric IDs plus valuation-basis tags. Only facts that share `(metric_id, valuation_basis, period)` are compared. Facts with *different* valuation bases are **not flagged as conflicts** — they are different things.

This converts "口径歧义" from LLM free-form explanation into structured labels, downstream-verifiable by a deterministic engine.

### Layer 2 — Dual Verification Engines (Core Moat)

Two separate lines. Never mixed.

#### A. Deterministic Articulation Rule Engine

Declarative rules in a simple DSL, not hand-written if-else.

```
balance_sheet:   total_asset     = total_liability + total_equity
cashflow:        ocf_derivation  check
income:          ebitda          reconciliation
```

Rules come directly from accounting standards — **deterministic, reproducible, exportable to auditors.**

Input: normalized fact graph.
Output:

| Status | Meaning |
|---|---|
| ✅ PASS | Equality holds within tolerance |
| ⚠️ MISMATCH | Numerical gap computed, both sides traced to source blocks |
| ❌ INCOMPLETE | Required facts missing — cannot verify |

Key: **every conflict carries a derivation path.** Not just "inconsistent" — but:
> Total assets = 1000 (p12 table), liabilities + equity = 992 (p14 footnote), Δ = 8.

Virtually no open-source project has an independent rule interpreter. They delegate to the LLM. That is our technical wedge.

#### B. Cross-Evidence Consensus (Soft Verification)

For statements without hard accounting equalities — e.g., management discussion vs. financial table both claiming revenue X. Multi-source voting on the fact graph:

1. Collect all evidence nodes sharing `(metric_id, valuation_basis, period)`.
2. Weight each by source-type trust: `XBRL > table > footnote > main_text > OCR`.
3. Numerical cluster analysis. If two far-separated clusters form → conflict.
4. Final score = **evidence-consensus score** × **evidence-quality weight** − **conflict penalty**.

This is clustering + weighted graph, not "LLM thinks they're similar."

### Layer 3 — Audit Provenance DAG

Every verification conclusion produces a directed acyclic graph:

```
[Conclusion + Confidence]   ← root
         │
  [Rule Calc / Consensus Vote]
         │
  [Normalization + Unit Conv + Basis Align]
         │
  [Original PDF Block + bbox + Hash]   ← leaves
```

**Exportable forms:**

- Audit report JSON for compliance
- Interactive visualization (click any conclusion → traverse back to the original PDF location — the clickable back-reference)

**Bonus: block hash locking.** Original text blocks are hashed. If the PDF is ever replaced or modified, the evidence hash no longer matches → all prior verification results are invalidated. Auditors love this.

### Layer 4 — LLM Boundary Control (Honest Refusal)

The LLM is never the final authority. The full flow:

```
User question
  → retrieve evidence blocks
  → extract candidate facts (LLM)
  → normalize to canonical IDs
  → run both verification engines
```

| Engine Output | System Response |
|---|---|
| Verify pass + sufficient evidence | Assemble answer with full DAG back-links |
| Evidence conflicts | *Do not force a number.* List both sources, flag conflict |
| No matching evidence | **Fixed branch output:** *"I do not have supporting evidence."* LLM is forbidden from filling gaps |

Most financial RAG treats the LLM as the endpoint. We treat it as a **fact-extraction worker.** The deterministic engine is the arbiter. That architectural difference is why this is not a clone.

### Comparison Table (For Judges)

| Typical Open-Source FinAgent | Our Design |
|---|---|
| LLM outputs answer, appends a page number | Independent fact ontology + evidence DAG. Verification engine decides, not the LLM |
| Prompt guessing for metric valuation basis | Declarative normalizer → metric ID + structured basis tags |
| Similarity retrieval only; no articulation | Deterministic accounting rule interpreter + soft consensus clustering |
| "Confidence" = LLM internal probability | Interpretable score: consensus × quality − conflict penalty |
| Source = a text snippet reference | bbox + page + block hash + clickable anchor |

### Updated 5-Day MVP (Jidu Demo Target)

| Day | Task | Reuse | Add |
|---|---|---|---|
| 1 | Docling PDF ingestion → blocks with page + bbox + block hash | Docling parser | A-share layout adaptation |
| 2 | Lightweight financial ontology + normalizer | — | Canonical metric IDs + basis tags |
| 3 | Mini rule interpreter → 3–5 articulation rules (balance sheet identity, simple CF checks) | — | Rule DSL, mismatch derivation path output |
| 4 | Consensus voting + conflict flag + no-evidence refusal | — | Evidence-weighted clustering, forced refusal gate |
| 5 | Frontend chain: click conclusion → jump PDF block; record video | Streamlit | Clickable bbox overlay, DAG trace view |

Minimal Python prototype of all four layers lives in [`demo/`](./demo/): `ontology.py`, `rule_engine.py`, `evidence_dag.py`, `consistency.py`, `confidence.py`.
