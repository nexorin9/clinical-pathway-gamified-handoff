"""
节点状态规则引擎
根据时间窗口规则判断节点状态（按时完成/超时完成/提前偏离/超时偏离/未开始）
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field

from data.pathway_schema import (
    Pathway,
    PathwayNode,
    NodeTimeWindow,
    DeviationRule,
    PatientPathwayExecution,
)
from data.execution_schema import NodeExecution, ExecutionStatus


@dataclass
class NodeStatusResult:
    """节点状态判断结果"""

    patient_id: str
    pathway_id: str
    node_id: str
    status: str  # on_time / early_deviation / late_deviation / not_started / missed
    executed_day: Optional[int] = None  # 从入院开始计算的执行天数
    expected_day: Optional[int] = None  # 应该在第几天完成（target）
    window_start: Optional[int] = None  # 时间窗口起始
    window_end: Optional[int] = None  # 时间窗口结束
    penalty: int = 0  # 扣分（负数）
    deviation_reason: Optional[str] = None  # 偏离原因描述

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patient_id": self.patient_id,
            "pathway_id": self.pathway_id,
            "node_id": self.node_id,
            "status": self.status,
            "executed_day": self.executed_day,
            "expected_day": self.expected_day,
            "window_start": self.window_start,
            "window_end": self.window_end,
            "penalty": self.penalty,
            "deviation_reason": self.deviation_reason,
        }


class NodeStatusEngine:
    """节点状态规则引擎"""

    def __init__(self, pathways: List[Pathway]):
        self.pathways = {p.pathway_id: p for p in pathways}

    def _get_admission_date(
        self, patient_id: str, pathway_id: str, executions: List[NodeExecution]
    ) -> Optional[datetime]:
        """获取患者入院日期（通过查找第一个节点执行时间）"""
        for exec in executions:
            if exec.patient_id == patient_id and exec.pathway_id == pathway_id:
                return exec.execution_time
        return None

    def _calculate_executed_day(
        self, execution_time: Optional[datetime], admission_date: Optional[datetime]
    ) -> Optional[int]:
        """计算从入院到执行的天数"""
        if execution_time is None or admission_date is None:
            return None
        delta = execution_time - admission_date
        return delta.days

    def evaluate_node_status(
        self,
        patient_id: str,
        pathway_id: str,
        node_id: str,
        execution: Optional[NodeExecution],
        admission_date: Optional[datetime],
    ) -> NodeStatusResult:
        """
        评估单个节点的状态

        Args:
            patient_id: 患者ID
            pathway_id: 路径ID
            node_id: 节点ID
            execution: 节点执行记录（可能为None表示未执行）
            admission_date: 入院日期

        Returns:
            NodeStatusResult: 节点状态结果
        """
        pathway = self.pathways.get(pathway_id)
        if pathway is None:
            raise ValueError(f"路径 {pathway_id} 不存在")

        node = pathway.get_node(node_id)
        if node is None:
            raise ValueError(f"节点 {node_id} 不存在于路径 {pathway_id}")

        time_window = node.time_window
        deviation_rule = node.deviation_rule

        if execution is None:
            return NodeStatusResult(
                patient_id=patient_id,
                pathway_id=pathway_id,
                node_id=node_id,
                status="not_started",
                window_start=time_window.earliest_offset if time_window else None,
                window_end=time_window.latest_offset if time_window else None,
                penalty=deviation_rule.missed_penalty if deviation_rule else -20,
                deviation_reason="节点未执行",
            )

        result = NodeStatusResult(
            patient_id=patient_id,
            pathway_id=pathway_id,
            node_id=node_id,
            status="",
            executed_day=self._calculate_executed_day(
                execution.execution_time, admission_date
            ),
        )

        if time_window is None:
            result.status = "on_time"
            result.penalty = 0
            return result

        result.window_start = time_window.earliest_offset
        result.window_end = time_window.latest_offset
        result.expected_day = time_window.target_offset

        executed_day = result.executed_day

        if executed_day is None:
            result.status = "not_started"
            result.penalty = deviation_rule.missed_penalty
            result.deviation_reason = "无法计算执行天数"
            return result

        if executed_day < time_window.earliest_offset:
            if (
                executed_day
                < time_window.earliest_offset - deviation_rule.early_tolerance_days
            ):
                result.status = "early_deviation"
                result.penalty = deviation_rule.early_deviation_penalty
                result.deviation_reason = (
                    f"提前执行{time_window.earliest_offset - executed_day}天"
                )
            else:
                result.status = "on_time"
                result.penalty = 0
        elif executed_day > time_window.latest_offset:
            result.status = "late_deviation"
            result.penalty = deviation_rule.late_deviation_penalty
            result.deviation_reason = (
                f"超时执行{executed_day - time_window.latest_offset}天"
            )
        else:
            result.status = "on_time"
            result.penalty = 0

        return result

    def evaluate_patient_pathway(
        self,
        patient_id: str,
        pathway_id: str,
        executions: List[NodeExecution],
        admission_date: Optional[datetime] = None,
    ) -> List[NodeStatusResult]:
        """
        评估单个患者某路径所有节点的状态

        Args:
            patient_id: 患者ID
            pathway_id: 路径ID
            executions: 该患者该路径的所有执行记录
            admission_date: 入院日期（若为None则用第一条执行记录时间）

        Returns:
            List[NodeStatusResult]: 所有节点的状态列表
        """
        pathway = self.pathways.get(pathway_id)
        if pathway is None:
            raise ValueError(f"路径 {pathway_id} 不存在")

        if admission_date is None:
            admission_date = executions[0].execution_time if executions else None

        exec_map = {
            (e.pathway_id, e.node_id): e
            for e in executions
            if e.patient_id == patient_id
        }

        results = []
        for node in pathway.nodes:
            exec_record = exec_map.get((pathway_id, node.node_id))
            result = self.evaluate_node_status(
                patient_id, pathway_id, node.node_id, exec_record, admission_date
            )
            results.append(result)

        return results

    def evaluate_all_executions(
        self, executions: List[NodeExecution]
    ) -> List[NodeStatusResult]:
        """
        评估所有执行记录的状态

        Args:
            executions: 所有执行记录

        Returns:
            List[NodeStatusResult]: 所有节点状态列表
        """
        patient_pathways: Dict[tuple, list] = {}
        for exec in executions:
            key = (exec.patient_id, exec.pathway_id)
            if key not in patient_pathways:
                patient_pathways[key] = []
            patient_pathways[key].append(exec)

        all_results = []
        for (patient_id, pathway_id), path_executions in patient_pathways.items():
            admission_date = (
                path_executions[0].execution_time if path_executions else None
            )
            results = self.evaluate_patient_pathway(
                patient_id, pathway_id, path_executions, admission_date
            )
            all_results.extend(results)

        return all_results


def compute_execution_stats(status_results: List[NodeStatusResult]) -> Dict[str, Any]:
    """
    从节点状态结果计算统计信息

    Returns:
        Dict包含: total, on_time, early_deviation, late_deviation, not_started, missed, completion_rate, deviation_rate
    """
    total = len(status_results)
    if total == 0:
        return {
            "total": 0,
            "on_time": 0,
            "early_deviation": 0,
            "late_deviation": 0,
            "not_started": 0,
            "missed": 0,
            "completion_rate": 0.0,
            "deviation_rate": 0.0,
        }

    counts = {
        "on_time": 0,
        "early_deviation": 0,
        "late_deviation": 0,
        "not_started": 0,
        "missed": 0,
    }
    for r in status_results:
        if r.status in counts:
            counts[r.status] += 1

    completed = counts["on_time"] + counts["early_deviation"] + counts["late_deviation"]
    completion_rate = completed / total if total > 0 else 0.0
    deviation_rate = (
        (counts["early_deviation"] + counts["late_deviation"]) / total
        if total > 0
        else 0.0
    )

    return {
        "total": total,
        "on_time": counts["on_time"],
        "early_deviation": counts["early_deviation"],
        "late_deviation": counts["late_deviation"],
        "not_started": counts["not_started"],
        "missed": counts["missed"],
        "completion_rate": round(completion_rate * 100, 2),
        "deviation_rate": round(deviation_rate * 100, 2),
        "total_penalty": sum(r.penalty for r in status_results),
    }
