"""
执行记录数据模型定义
定义患者路径执行记录：患者ID、路径ID、节点ID、执行时间、执行结果等
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime


@dataclass
class NodeExecution:
    """节点执行记录"""

    patient_id: str  # 患者ID
    pathway_id: str  # 路径ID
    node_id: str  # 节点ID
    execution_time: Optional[datetime] = None  # 执行时间
    execution_result: str = (
        "not_started"  # 执行结果：completed/on_time/deviation_early/deviation_late/not_started
    )
    executor: Optional[str] = None  # 执行人
    notes: Optional[str] = None  # 备注说明
    deviation_reason: Optional[str] = None  # 偏离原因

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patient_id": self.patient_id,
            "pathway_id": self.pathway_id,
            "node_id": self.node_id,
            "execution_time": (
                self.execution_time.isoformat() if self.execution_time else None
            ),
            "execution_result": self.execution_result,
            "executor": self.executor,
            "notes": self.notes,
            "deviation_reason": self.deviation_reason,
        }


@dataclass
class ExecutionStatus:
    """执行状态枚举"""

    COMPLETED_ON_TIME = "completed"  # 按时完成
    COMPLETED_EARLY = "completed"  # 提前完成（仍在窗口内）
    COMPLETED_LATE = "deviation_late"  # 超时完成（偏离）
    DEVIATION_EARLY = "deviation_early"  # 提前偏离
    DEVIATION_LATE = "deviation_late"  # 超时偏离
    NOT_STARTED = "not_started"  # 未开始
    MISSED = "missed"  # 遗漏/跳过


# 结果分类统计
@dataclass
class ExecutionStats:
    """执行统计汇总"""

    total_nodes: int = 0
    on_time_count: int = 0
    early_deviation_count: int = 0
    late_deviation_count: int = 0
    not_started_count: int = 0
    missed_count: int = 0

    def get_completion_rate(self) -> float:
        """计算完成率"""
        if self.total_nodes == 0:
            return 0.0
        return (
            self.on_time_count + self.early_deviation_count + self.late_deviation_count
        ) / self.total_nodes

    def get_deviation_rate(self) -> float:
        """计算偏离率"""
        if self.total_nodes == 0:
            return 0.0
        return (
            self.early_deviation_count + self.late_deviation_count
        ) / self.total_nodes

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_nodes": self.total_nodes,
            "on_time_count": self.on_time_count,
            "early_deviation_count": self.early_deviation_count,
            "late_deviation_count": self.late_deviation_count,
            "not_started_count": self.not_started_count,
            "missed_count": self.missed_count,
            "completion_rate": round(self.get_completion_rate() * 100, 2),
            "deviation_rate": round(self.get_deviation_rate() * 100, 2),
        }
