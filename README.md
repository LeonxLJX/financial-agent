# Auditable Financial Agent

Product research and plan for an AI research assistant for small-to-medium private equity funds and securities research departments.

## TL;DR

An AI research assistant built around one core differentiator: **auditable generation**. Every conclusion, number, and judgment is clickable, traceable, and exportable for compliance.

**Five modules:**

1. **Document Interpretation** — page-level back-references + cross-checking across main text / tables / footnotes.
2. **Data Verification** — recalculable formulas, visible input values, data-source citations.
3. **Strategy Backtesting** — natural-language filters, each condition traceable to a specific data field and definition.
4. **Audit Log Timeline** — every call in reverse chronological order, exportable to PDF for compliance.
5. **Confidence Scoring** — 🟢 / 🟡 / 🔴 labels, weak evidence must explicitly state why it's weak.

**Positioning:** Others sell faster research reports. We sell **reports someone will sign their name to**.

## Why This Wins

Existing products split into two camps and neither covers the gap:

- **Wind / iFinD / Choice** — comprehensive data, AI as a bolt-on. Will never open their foundation for auditing.
- **AI report writers** — fast, but black-box output that analysts won't submit and compliance won't sign.

The gap is empty not because it's technically hard, but because it requires **product courage**: daring to let users click and inspect.

## Documents

| File | Description |
|---|---|
| [`financial-agent.md`](./financial-agent.md) | Full product plan — feature modules, audit model design, narrative, updated 5-day MVP, pricing |
| [`open-source-benchmarks.md`](./open-source-benchmarks.md) | Ecosystem classification (3 buckets), what to copy (Docling / LangGraph / FinRobot / FinRAG / a-stock-data), what is uniquely ours |
| [`demo/`](./demo/) | Runnable Streamlit skeleton — clickable back-references, numeric consistency checking, honest refusal. Runs out of the box with mock data. |

## Quick Spec

- **5-day demo path:** Docling+LangGraph ingestion → clickable bbox overlay → consistency engine → confidence+refusal → record Jidu video
- **Pricing:** Seat-based (20K–50K RMB / analyst / year) + per-report (5K–20K RMB / deep-dive)
- **Moat (3 layers):** Clickable bbox anchors + numeric+accounting consistency rule engine + evidence-hierarchy refusal gate — all designed in from day one, not bolted on

## Narrative

What open-source and startups say: *"We build a financial agent that auto-writes research reports, picks stocks, extracts financial data."*

**What we say:** *"We build an auditable financial agent that fixes financial-AI hallucination. Click any number and jump back to the original page. The system auto-checks report-articulation conflicts. If evidence is missing, it refuses to answer."*

All content in this repository is written in English and released publicly.
