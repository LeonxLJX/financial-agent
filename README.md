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
| [`financial-agent.md`](./financial-agent.md) | Full product plan — feature modules, audit model design, 5-day demo, pricing |

## Quick Spec

- **5-day demo path:** PDF page localization → structured extraction with superscripts → akshare-backed filtering → audit log + confidence tags → single-page web UI + sample report
- **Pricing:** Seat-based (20K–50K RMB / analyst / year) + per-report (5K–20K RMB / deep-dive)
- **Moat:** System designed for "leaving traces" from day one — cannot be bolted on afterward

All content in this repository is written in English and released publicly.
