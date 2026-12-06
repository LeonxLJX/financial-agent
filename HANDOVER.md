# financial-agent 仓库・缺口清单与交接说明

> **接手方注意**：P0-1（app.py 语法错误）已修复 —— 当前版本在 `http://localhost:8501` 可打开，三个 demo case 全部渲染。P0-2 / P0-3 / P1 / P2 / P3 待完成，按本文档顺序执行。

---

用途：把这份文档整份贴给另一个 AI / 另一个工程师，让它按 P0 → P3 顺序补完。仓库：`https://github.com/LeonxLJX/financial-agent` （public，main 分支）当前定位：可审计金融 Agent —— 每个数字能回链原文页，多处数字自动核对，无证据则拒绝作答。

## 0. 先说清楚现状（贴给接手方看的上下文）

这个仓库现在有四层骨架，都能跑，但用的全是 mock 数据：

| 层 | 文件 | 状态 |
|---|---|---|
| L1 归一化 | demo/ontology.py | 有指标本体、口径标签、SourceRef（含 block_hash）、20 条中英指标映射 |
| L2A 规则引擎 | demo/rule_engine.py | 3 条会计勾稽规则（资产负债表恒等式、毛利、现金流合计） |
| L2B 一致性 | demo/consistency.py | 两两数值比对，超 0.2% 标冲突 |
| L3 审计 DAG | demo/evidence_dag.py | 结论 → 校验 → 归一 → 原文块，可导 JSON |
| L4 门控 | demo/confidence.py | 证据层级打分 + 证据不足强制拒绝 |
| 端到端 | demo/end_to_end_test.py | 零依赖，python end_to_end_test.py 直接跑，输出三个决策 |
| 界面 | demo/app.py | ✅ 已修，三个 demo case 默认展开全部渲染 |

核心设计原则（接手方不要改）：**LLM 只负责提取候选事实，判定冲突的是确定性引擎。** 任何 "让模型判断数字对不对" 的改法都是倒退。

---

## P0・不修就跑不起来

### P0-2　Fact 缺公司维度，这是架构级缺口

现状：ontology.Fact 的字段只有 metric_id / value / unit / currency / period / basis / source。没有 entity_id。

后果是：同业对比做不了、跨公司宽表做不了、PIT 数据源做不了、因子输出做不了。这一条不补，deck 上那四个格子全是空的。

要求：给 Fact 增加

```python
entity_id: str          # 股票代码或统一社会信用代码，如 "600519.SH"
fiscal_year: int        # 会计年度，不是自然年
fiscal_period: str      # "FY" | "H1" | "Q1"..."Q4"
report_date: str        # 财报披露日（PIT 必需）
```

### P0-3　两套数据结构并存，流水线是断的

现状：mock_data.EvidenceBlock 和 ontology.Fact 是两套结构，app.py 走前者，end_to_end_test.py 走后者。同一个概念两套定义，接真实数据时会立刻打架。

要求：统一成一条流水线

```
PDF → EvidenceBlock（带 page/bbox/block_hash/entity_id/fiscal_period）
    → 候选事实 (metric_name, value, unit, context)
    → Fact（归一化后）
    → 规则引擎 + 一致性
    → DAG
    → 门控
```

删掉任何绕过这条链路的旁路。

---

## P1・接真实数据（这是 "能不能演" 的分水岭）

### P1-1　PDF ingestion

新增 demo/ingest.py：
```python
def parse_pdf(path: str, entity_id: str, fiscal_year: int, fiscal_period: str) -> list[EvidenceBlock]
```
用 docling（首选）或 pdfplumber，必须保留 page、bbox、block_hash
表格要单独识别，source_type="table"，并保留 table_id 与行列坐标
扫描件走 OCR 时 source_type="ocr"，可信度最低
验收：给一份真实 A 股年报 PDF，能输出 ≥ 200 个带 page/bbox 的块。

### P1-2　数字解析与单位归一

新增 demo/numeric.py：
```python
def parse_amount(text: str) -> tuple[float, str]   # ("1,228,000,000",) → (12.28, "亿元")
```
必须处理：
千分位逗号、全角逗号
单位混排：元 / 千元 / 万元 / 亿元，统一折到亿元
括号表示负数：(1,228) → -1228
百分号与百分点区分
"同比 8.2%" 不能被当成数值事实

### P1-3　口径推断

现状：NAME_TO_METRIC_ID 只有 20 条，且不判断口径。
要求：
映射表扩到 ≥ 150 条（含 A 股年报常用表述）
从上下文推断 ValuationBasis 的四个维度：合并 / 母公司、含 / 不含非经常性、原始 / 重述、期末 / 同比
推断不出时留空并标记 basis_uncertain=True，不要默认值硬填

### P1-4　抽取层（LLM 或规则）

新增 demo/extract.py：
```python
def extract_candidates(block: EvidenceBlock) -> list[CandidateFact]
```
允许用 LLM，但输出必须结构化（metric_name / value / unit / quote）
必须支持拒答：块里没有明确数值就返回空列表，不许猜
每条候选事实必须带 quote（原文片段），用于后续 hash 校验

---

## P2・deck 上那四个格子（对外讲的东西，必须真能跑）

### P2-1　demo/financial_checkup.py　财务体检（共用层，优先级最高）

一次计算，两个出口。要求输出一张体检卡：
```python
def run_checkup(facts: list[Fact]) -> CheckupReport
```

三组规则：

**勾稽体检（≥ 20 条）**：三表恒等式、利润表内部勾稽、现金流量表补充资料勾稽

**红旗清单（≥ 8 条）**：
- 应收增速 / 收入增速 > 1.5
- 存货增速异常
- 经营现金流与净利润背离
- 商誉占净资产 > 30%
- 其他应收款异常
- 关联交易占比
- 审计意见非标
- 频繁变更会计政策

**两个公开模型**：
- Beneish M-Score（8 个比率，> -1.78 提示盈余操纵风险）
- Altman Z-Score（5 个比率，< 1.81 为困境区）

硬性要求：
每条结论必须挂 DAG 节点，能回链到原文页
输入缺失时输出 status="INCOMPLETE" + 缺哪个字段，不许用 0 补齐
每个分数旁边必须给出参与计算的原始值清单

### P2-2　demo/pit_feed.py　Point-in-time 与重述检测

```python
def diff_periods(old: list[EvidenceBlock], new: list[EvidenceBlock]) -> list[Restatement]
def to_pit_wide_table(facts: list[Fact]) -> pd.DataFrame
```

用 block_hash 对齐同一段原文，跨期比对，找出 "这个数后来被改过"
输出重述清单：entity / metric / 原值 / 新值 / 变动幅度 / 两版原文页与 hash
宽表索引：(entity_id, fiscal_period)，列是 metric，附 report_date 用于 PIT 对齐
验收：造两期 mock（2023 年报 vs 2024 年报里重述的 2023 数据），能准确标出被改的那几个数。

### P2-3　demo/factor_export.py　因子输出

```python
def export_qlib(df: pd.DataFrame, out_dir: str) -> None
```

输出 qlib 标准目录结构（calendars / instruments / features）
至少 5 个因子：M-Score、Z-Score、应计质量、经营现金流 / 净利润、毛利率变动
每个因子附一份 factor_meta.json：口径、数据来源、是否受重述影响

### P2-4　demo/backtest_adapter.py　回测对接（薄封装）

只写适配层，不要自己实现回测引擎
接 vectorbt（轻）或 qlib（全），二选一即可
验收标准：用 PIT 宽表跑一个最简单的单因子分层回测，出净值曲线

---

## P3・工程卫生（评委点开仓库会看这些）

| 项 | 要求 |
|---|---|
| 规则外置 | rule_engine.py 里的规则现在是硬编码 Python，改成 rules/*.yaml 声明式 + 校验器。"规则是资产" 这句话才立得住 |
| 测试 | 加 pytest，现在 end_to_end_test.py 只有 print 没有断言 |
| 金标准样例 | samples/ 放一份公开年报 + 期望输出 JSON，CI 里比对 |
| LICENSE | 加一个（Apache-2.0 或 MIT） |
| CI | .github/workflows/ci.yml，跑 py_compile + pytest |
| README | 补一张架构图（现在只有文字） |

---

## 硬性禁止事项（接手方注意）

- 不要重写规则引擎、DAG、门控这三层 —— 它们是这个项目唯一站得住的部分。
- 不要引入向量数据库当主检索。这套东西的核心是数值校验，不是语义相似度。
- 不要在证据缺失时让模型 "尽量给一个答案"。拒绝作答是产品特性，不是缺陷。
- 不要自己写回测引擎。
- 不要把 mock 数据说成真实数据 —— README 和文档里必须标明哪些是 mock。

---

## 验收命令（交付前必须全过）

```bash
cd demo
python -m py_compile *.py          # 全部通过
python end_to_end_test.py          # 三个决策：ANSWER / CONFLICT / REFUSE
pytest -q                          # 全绿
streamlit run app.py               # 界面能开，三个预设问题能答
python -c "from financial_checkup import run_checkup; ..."   # 体检卡出得来
python -c "from pit_feed import diff_periods; ..."           # 重述能标出来
```

---

## 优先级建议（如果只能做三件事）

1. **P0-1 修 app.py** —— ✅ 已修
2. **P0-2 加 entity_id** —— 不加，P2 全部做不了
3. **P2-1 财务体检** —— deck 上唯一标注为 "共用层" 的东西，也是最能证明引擎有料的部分
