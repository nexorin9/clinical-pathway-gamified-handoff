"""
临床路径数据模型定义
定义路径、节点、时间窗口、扣分规则等核心概念
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta


@dataclass
class NodeTimeWindow:
    """节点时间窗口"""

    earliest_offset: int  # 从入院开始计算，最早可在第几天执行（天）
    latest_offset: int  # 从入院开始计算，最晚可在第几天执行（天）
    target_offset: Optional[int] = None  # 目标执行时间（天），可选

    def is_on_time(self, executed_day: int) -> bool:
        """判断是否按时完成（在时间窗口内）"""
        return self.earliest_offset <= executed_day <= self.latest_offset

    def is_early(self, executed_day: int) -> bool:
        """是否提前执行（在最早时间之前）"""
        return executed_day < self.earliest_offset

    def is_late(self, executed_day: int) -> bool:
        """是否超时执行（在最晚时间之后）"""
        return executed_day > self.latest_offset


@dataclass
class DeviationRule:
    """偏离扣分规则"""

    early_deviation_penalty: int = -5  # 提前偏离扣分
    late_deviation_penalty: int = -10  # 超时偏离扣分
    missed_penalty: int = -20  # 未执行扣分
    early_tolerance_days: int = 1  # 提前容忍天数（在此范围内不扣分）


@dataclass
class PathwayNode:
    """临床路径节点"""

    node_id: str
    name: str
    node_type: str  # admission/diagnosis/treatment/monitoring/discharge
    department: str
    responsible_doctor: Optional[str] = None
    time_window: Optional[NodeTimeWindow] = None
    deviation_rule: DeviationRule = field(default_factory=DeviationRule)
    description: Optional[str] = None
    prerequisites: List[str] = field(default_factory=list)  # 前置节点ID列表
    key_indicators: List[str] = field(default_factory=list)  # 关键指标


@dataclass
class Pathway:
    """临床路径定义"""

    pathway_id: str
    name: str
    disease: str  # 病种
    disease_code: Optional[str] = None  # 疾病编码（如ICD-10）
    version: str = "1.0"
    nodes: List[PathwayNode] = field(default_factory=list)
    description: Optional[str] = None
    applicable_departments: List[str] = field(default_factory=list)
    average_length_of_stay: Optional[int] = None  # 平均住院天数

    def get_node(self, node_id: str) -> Optional[PathwayNode]:
        """根据节点ID获取节点"""
        for node in self.nodes:
            if node.node_id == node_id:
                return node
        return None

    def get_nodes_by_department(self, department: str) -> List[PathwayNode]:
        """获取指定科室的所有节点"""
        return [n for n in self.nodes if n.department == department]

    def get_nodes_by_doctor(self, doctor: str) -> List[PathwayNode]:
        """获取指定医生的所有节点"""
        return [n for n in self.nodes if n.responsible_doctor == doctor]

    def get_total_nodes(self) -> int:
        """获取节点总数"""
        return len(self.nodes)


@dataclass
class PatientPathwayExecution:
    """患者路径执行记录"""

    patient_id: str
    pathway_id: str
    patient_name: Optional[str] = None
    admission_date: Optional[datetime] = None
    discharge_date: Optional[datetime] = None
    department: Optional[str] = None
    diagnosis: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patient_id": self.patient_id,
            "pathway_id": self.pathway_id,
            "patient_name": self.patient_name,
            "admission_date": (
                self.admission_date.isoformat() if self.admission_date else None
            ),
            "discharge_date": (
                self.discharge_date.isoformat() if self.discharge_date else None
            ),
            "department": self.department,
            "diagnosis": self.diagnosis,
        }
