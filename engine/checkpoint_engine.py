"""
打卡引擎与评分系统
建模关卡结构，计算完成率、偏离率、综合得分（战队分）
主管医生/科室主任/质控办三方各自积分汇聚成战队总分
"""

from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime

from data.pathway_schema import Pathway, PathwayNode
from data.execution_schema import NodeExecution
from engine.node_status_engine import (
    NodeStatusResult,
    NodeStatusEngine,
    compute_execution_stats,
)


@dataclass
class TeamScore:
    """战队得分"""

    team_id: str  # 战队ID（如科室代码）
    team_name: str  # 战队名称（如科室名称）
    team_type: str  # 战队类型：doctor/department/qc
    total_score: int = 0  # 总积分
    completion_rate: float = 0.0  # 完成率
    deviation_rate: float = 0.0  # 偏离率
    on_time_count: int = 0
    early_deviation_count: int = 0
    late_deviation_count: int = 0
    not_started_count: int = 0
    missed_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "team_id": self.team_id,
            "team_name": self.team_name,
            "team_type": self.team_type,
            "total_score": self.total_score,
            "completion_rate": round(self.completion_rate * 100, 2),
            "deviation_rate": round(self.deviation_rate * 100, 2),
            "on_time_count": self.on_time_count,
            "early_deviation_count": self.early_deviation_count,
            "late_deviation_count": self.late_deviation_count,
            "not_started_count": self.not_started_count,
            "missed_count": self.missed_count,
        }


@dataclass
class CheckpointResult:
    """关卡打卡结果"""

    pathway_id: str
    pathway_name: str
    node_id: str
    node_name: str
    department: str
    responsible_doctor: Optional[str]
    status: str
    patient_id: str
    execution_time: Optional[datetime] = None
    penalty: int = 0
    team_score: Optional[TeamScore] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pathway_id": self.pathway_id,
            "pathway_name": self.pathway_name,
            "node_id": self.node_id,
            "node_name": self.node_name,
            "department": self.department,
            "responsible_doctor": self.responsible_doctor,
            "status": self.status,
            "patient_id": self.patient_id,
            "execution_time": (
                self.execution_time.isoformat() if self.execution_time else None
            ),
            "penalty": self.penalty,
        }


class CheckpointEngine:
    """打卡引擎"""

    def __init__(self, pathways: List[Pathway], executions: List[NodeExecution]):
        self.pathways = {p.pathway_id: p for p in pathways}
        self.executions = executions
        self.status_engine = NodeStatusEngine(pathways)
        # 预计算所有节点状态
        self._status_results = self.status_engine.evaluate_all_executions(executions)

    def _get_pathway(self, pathway_id: str) -> Optional[Pathway]:
        return self.pathways.get(pathway_id)

    def get_checkpoint_results(self) -> List[CheckpointResult]:
        """获取所有关卡打卡结果"""
        results = []
        for status_result in self._status_results:
            pathway = self._get_pathway(status_result.pathway_id)
            if pathway is None:
                continue

            node = pathway.get_node(status_result.node_id)
            if node is None:
                continue

            results.append(
                CheckpointResult(
                    pathway_id=status_result.pathway_id,
                    pathway_name=pathway.name,
                    node_id=status_result.node_id,
                    node_name=node.name,
                    department=node.department,
                    responsible_doctor=node.responsible_doctor,
                    status=status_result.status,
                    patient_id=status_result.patient_id,
                    execution_time=None,
                    penalty=status_result.penalty,
                )
            )
        return results

    def get_completion_rate(
        self, department: Optional[str] = None, pathway_id: Optional[str] = None
    ) -> float:
        """计算完成率（可按科室/路径筛选）"""
        filtered = self._filter_results(department, pathway_id)
        if not filtered:
            return 0.0

        completed = sum(
            1
            for r in filtered
            if r.status in ("on_time", "early_deviation", "late_deviation")
        )
        return completed / len(filtered)

    def get_deviation_rate(
        self, department: Optional[str] = None, pathway_id: Optional[str] = None
    ) -> float:
        """计算偏离率"""
        filtered = self._filter_results(department, pathway_id)
        if not filtered:
            return 0.0

        deviations = sum(
            1 for r in filtered if r.status in ("early_deviation", "late_deviation")
        )
        return deviations / len(filtered)

    def _filter_results(
        self, department: Optional[str], pathway_id: Optional[str]
    ) -> List[NodeStatusResult]:
        """根据条件筛选状态结果"""
        filtered = self._status_results
        if pathway_id:
            filtered = [r for r in filtered if r.pathway_id == pathway_id]
        return filtered

    def compute_team_scores(self) -> List[TeamScore]:
        """
        计算各战队得分
        战队类型：
        - doctor: 主管医生战队
        - department: 科室战队
        - qc: 质控办战队
        """
        team_map: Dict[str, TeamScore] = {}

        # 初始化战队
        # 1. 科室战队
        departments = set()
        for pathway in self.pathways.values():
            for node in pathway.nodes:
                if node.department:
                    departments.add(node.department)

        for dept in departments:
            team_map[f"dept_{dept}"] = TeamScore(
                team_id=f"dept_{dept}", team_name=dept, team_type="department"
            )

        # 2. 医生战队（从执行记录中获取执行人）
        doctors = set()
        for exec in self.executions:
            if exec.executor:
                doctors.add(exec.executor)

        for doctor in doctors:
            team_map[f"doctor_{doctor}"] = TeamScore(
                team_id=f"doctor_{doctor}", team_name=doctor, team_type="doctor"
            )

        # 3. 质控办战队（固定）
        team_map["qc"] = TeamScore(team_id="qc", team_name="质控办", team_type="qc")

        # 遍历状态结果，汇总到各战队
        for status_result in self._status_results:
            pw_opt = self._get_pathway(status_result.pathway_id)
            if pw_opt is None:
                continue
            pathway_obj: Pathway = pw_opt

            nd_opt = pathway_obj.get_node(status_result.node_id)
            if nd_opt is None:
                continue
            node_obj: PathwayNode = nd_opt

            penalty = status_result.penalty

            # 更新科室战队
            if node_obj.department and f"dept_{node_obj.department}" in team_map:
                team = team_map[f"dept_{node_obj.department}"]
                team.total_score += penalty
                self._update_team_counts(team, status_result.status)

            # 更新医生战队
            if (
                node_obj.responsible_doctor
                and f"doctor_{node_obj.responsible_doctor}" in team_map
            ):
                team = team_map[f"doctor_{node_obj.responsible_doctor}"]
                team.total_score += penalty
                self._update_team_counts(team, status_result.status)

            # 更新质控办战队（所有节点都算）
            team_map["qc"].total_score += penalty
            self._update_team_counts(team_map["qc"], status_result.status)

        # 计算完成率和偏离率
        for team in team_map.values():
            total = (
                team.on_time_count
                + team.early_deviation_count
                + team.late_deviation_count
                + team.not_started_count
                + team.missed_count
            )
            if total > 0:
                team.completion_rate = (
                    team.on_time_count
                    + team.early_deviation_count
                    + team.late_deviation_count
                ) / total
                team.deviation_rate = (
                    team.early_deviation_count + team.late_deviation_count
                ) / total

        return list(team_map.values())

    def _update_team_counts(self, team: TeamScore, status: str):
        """更新战队计数"""
        if status == "on_time":
            team.on_time_count += 1
        elif status == "early_deviation":
            team.early_deviation_count += 1
        elif status == "late_deviation":
            team.late_deviation_count += 1
        elif status == "not_started":
            team.not_started_count += 1
        elif status == "missed":
            team.missed_count += 1

    def get_pathway_checkpoint_summary(self, pathway_id: str) -> Dict[str, Any]:
        """获取某路径的关卡打卡汇总"""
        pathway = self._get_pathway(pathway_id)
        if pathway is None:
            return {}

        pathway_results = [
            r for r in self._status_results if r.pathway_id == pathway_id
        ]
        stats = compute_execution_stats(pathway_results)

        return {
            "pathway_id": pathway_id,
            "pathway_name": pathway.name,
            "total_nodes": pathway.get_total_nodes(),
            "stats": stats,
        }

    def get_department_checkpoint_summary(self, department: str) -> Dict[str, Any]:
        """获取某科室的关卡打卡汇总"""
        dept_results = []
        for status_result in self._status_results:
            pathway = self._get_pathway(status_result.pathway_id)
            if pathway is None:
                continue
            node = pathway.get_node(status_result.node_id)
            if node and node.department == department:
                dept_results.append(status_result)

        stats = compute_execution_stats(dept_results)
        return {"department": department, "stats": stats}


def calculate_checkpoint_score(status_result: NodeStatusResult) -> int:
    """
    计算单个关卡的得分
    基于节点状态和扣分规则
    """
    if status_result.status == "on_time":
        return 100
    elif status_result.status == "early_deviation":
        return max(0, 100 + status_result.penalty)  # penalty是负数
    elif status_result.status == "late_deviation":
        return max(0, 100 + status_result.penalty)
    elif status_result.status == "not_started":
        return 0
    elif status_result.status == "missed":
        return 0
    else:
        return 0


def aggregate_team_score(team_scores: List[TeamScore]) -> Dict[str, Any]:
    """
    汇总战队得分
    返回排序后的战队排行
    """
    sorted_teams = sorted(team_scores, key=lambda t: t.total_score, reverse=True)
    return {
        "rankings": [t.to_dict() for t in sorted_teams],
        "top_team": sorted_teams[0].to_dict() if sorted_teams else None,
        "total_teams": len(sorted_teams),
    }
