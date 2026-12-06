"""
evidence_dag.py — Audit provenance DAG (Layer 3).

Every verification conclusion produces a directed acyclic graph rooted
at the conclusion, with leaves at the original PDF block (bbox, page, text,
content hash). The DAG is exportable as JSON and traversable in the UI.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from ontology import Fact, SourceRef
from rule_engine import RuleResult


class NodeType(str, Enum):
    CONCLUSION   = "conclusion"    # Root: final answer + confidence
    VERIFY       = "verification"  # Engine output (rule or consensus)
    NORMALIZE    = "normalize"     # Metric/basis alignment
    SOURCE_BLOCK = "source_block"  # Leaf: original PDF block


@dataclass
class DagNode:
    node_id: str
    node_type: NodeType
    label: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    children_ids: List[str] = field(default_factory=list)


class EvidenceDAG:
    """
    Builds and stores the audit graph for one verification conclusion.

    Usage:
        dag = EvidenceDAG()
        dag.add_source_block(fact_a.source)
        dag.add_source_block(fact_b.source)
        dag.add_normalize(...)
        dag.add_verification(rule_result)
        dag.add_conclusion(...)
        dag.to_json()
    """

    def __init__(self, root_id: str = "root"):
        self.root_id = root_id
        self._nodes: Dict[str, DagNode] = {}
        self._counter = 0

    def _new_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    def _add(self, node: DagNode, parent_id: Optional[str] = None) -> str:
        self._nodes[node.node_id] = node
        if parent_id and parent_id in self._nodes:
            self._nodes[parent_id].children_ids.append(node.node_id)
        return node.node_id

    def add_source_block(self, source: SourceRef, parent_id: Optional[str] = None) -> str:
        nid = self._new_id("src")
        return self._add(DagNode(
            node_id=nid,
            node_type=NodeType.SOURCE_BLOCK,
            label=f"p{source.page} · {source.source_type}",
            payload={
                "document_id": source.document_id,
                "page": source.page,
                "bbox": list(source.bbox),
                "block_id": source.block_id,
                "source_type": source.source_type,
                "footnote_id": source.footnote_id,
                "text_snippet": source.text_snippet,
                "block_hash": source.block_hash,
            },
        ), parent_id)

    def add_normalize(self, metric_id: str, basis_key: str, fact_ids: List[str],
                      parent_id: Optional[str] = None) -> str:
        nid = self._new_id("norm")
        return self._add(DagNode(
            node_id=nid,
            node_type=NodeType.NORMALIZE,
            label=f"normalize → {metric_id}",
            payload={
                "metric_id": metric_id,
                "basis_key": basis_key,
                "fact_ids": fact_ids,
            },
        ), parent_id)

    def add_verification(self, rule_result: RuleResult, parent_id: Optional[str] = None) -> str:
        nid = self._new_id("verify")
        return self._add(DagNode(
            node_id=nid,
            node_type=NodeType.VERIFY,
            label=f"rule {rule_result.rule.rule_id}: {rule_result.status}",
            payload={
                "rule_id": rule_result.rule.rule_id,
                "status": rule_result.status,
                "description": rule_result.rule.description,
                "left": {"expr": rule_result.left_label, "value": rule_result.left_value},
                "right": {"expr": rule_result.right_label, "value": rule_result.right_value},
                "gap": rule_result.gap,
                "gap_pct": rule_result.gap_pct,
            },
        ), parent_id)

    def add_conclusion(self, text: str, confidence: float,
                        confidence_label: str, parent_id: Optional[str] = None) -> str:
        """Root node. Default parent is None (root)."""
        nid = self.root_id
        # Replace if root already exists
        self._nodes[nid] = DagNode(
            node_id=nid,
            node_type=NodeType.CONCLUSION,
            label=text,
            payload={
                "confidence": confidence,
                "confidence_label": confidence_label,
                "text": text,
            },
        )
        if parent_id and parent_id in self._nodes:
            self._nodes[parent_id].children_ids.append(nid)
        return nid

    # ------------------------------------------------------------------
    # Traversal & export
    # ------------------------------------------------------------------

    def to_json(self) -> Dict[str, Any]:
        return {
            "root_id": self.root_id,
            "nodes": [
                {
                    "node_id": n.node_id,
                    "node_type": n.node_type.value,
                    "label": n.label,
                    "payload": n.payload,
                    "children": n.children_ids,
                }
                for n in self._nodes.values()
            ],
        }

    def trace(self) -> str:
        """
        Human-readable linear trace from root back to leaves.
        Used in audit reports and Streamlit expanders.
        """
        lines = []

        def walk(nid: str, indent: int = 0):
            node = self._nodes.get(nid)
            if not node:
                return
            prefix = "  " * indent
            lines.append(f"{prefix}[{node.node_type.value}] {node.label}")
            if node.node_type == NodeType.SOURCE_BLOCK:
                p = node.payload
                lines.append(
                    f"{prefix}  document={p['document_id']} page={p['page']} "
                    f"bbox={p['bbox']} hash={p['block_hash'][:12]}…"
                )
                if p.get("text_snippet"):
                    lines.append(f"{prefix}  text: {p['text_snippet'][:120]}")
            for c in node.children_ids:
                walk(c, indent + 1)

        walk(self.root_id)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Convenience: build a full DAG from a rule result + facts (Layer 3 wiring)
# ---------------------------------------------------------------------------

def build_dag_for_rule(rule_result: RuleResult, facts: List[Fact]) -> EvidenceDAG:
    """One RuleResult + all input Facts → complete auditable DAG."""
    dag = EvidenceDAG()

    # Group facts that participated in this rule
    involved_metrics = rule_result.rule.metric_ids_required
    involved_facts = [f for f in facts if f.metric_id in involved_metrics]

    # 1. Source blocks (leaves)
    source_ids = []
    for f in involved_facts:
        sid = dag.add_source_block(f.source)
        source_ids.append(sid)

    # 2. Normalization layer (group by metric)
    norm_ids = []
    for metric_id in involved_metrics:
        metric_facts = [f for f in involved_facts if f.metric_id == metric_id]
        basis_key = metric_facts[0].basis.key() if metric_facts else ""
        nid = dag.add_normalize(
            metric_id=metric_id,
            basis_key=basis_key,
            fact_ids=[f"{metric_id}#{i}" for i in range(len(metric_facts))],
        )
        norm_ids.append(nid)
        # Each normalize node points to its source blocks
        for sid, f in zip(source_ids, involved_facts):
            if f.metric_id == metric_id:
                dag._nodes[nid].children_ids.append(sid)

    # 3. Verification node (single, attached to normalize nodes)
    verify_id = dag.add_verification(rule_result)
    for nid in norm_ids:
        dag._nodes[verify_id].children_ids.append(nid)

    # 4. Conclusion (root, attached to verification)
    conf_label = {"PASS": "Strong", "MISMATCH": "Moderate", "INCOMPLETE": "Weak"}[rule_result.status]
    text = rule_result.rule.description
    dag.add_conclusion(text, confidence=1.0 if rule_result.status == "PASS" else 0.3,
                       confidence_label=conf_label)
    dag._nodes[dag.root_id].children_ids.append(verify_id)

    return dag
