"""
临床路径数据加载模块
负责加载YAML路径定义和CSV执行记录
"""

import csv
import yaml
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from .pathway_schema import (
    Pathway,
    PathwayNode,
    NodeTimeWindow,
    DeviationRule,
    PatientPathwayExecution,
)
from .execution_schema import NodeExecution, ExecutionStats


class PathwayLoadError(Exception):
    """路径加载异常"""

    pass


class ExecutionLoadError(Exception):
    """执行记录加载异常"""

    pass


def load_yaml(path: str) -> Dict[str, Any]:
    """加载YAML文件"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        raise PathwayLoadError(f"文件不存在: {path}")
    except yaml.YAMLError as e:
        raise PathwayLoadError(f"YAML解析错误: {e}")


def parse_time_window(tw_data: Dict[str, Any]) -> NodeTimeWindow:
    """解析时间窗口数据"""
    return NodeTimeWindow(
        earliest_offset=tw_data.get("earliest_offset", 0),
        latest_offset=tw_data.get("latest_offset", 0),
        target_offset=tw_data.get("target_offset"),
    )


def parse_deviation_rule(dr_data: Optional[Dict[str, Any]]) -> DeviationRule:
    """解析偏离规则数据"""
    if dr_data is None:
        return DeviationRule()
    return DeviationRule(
        early_deviation_penalty=dr_data.get("early_deviation_penalty", -5),
        late_deviation_penalty=dr_data.get("late_deviation_penalty", -10),
        missed_penalty=dr_data.get("missed_penalty", -20),
        early_tolerance_days=dr_data.get("early_tolerance_days", 1),
    )


def parse_pathway_node(node_data: Dict[str, Any]) -> PathwayNode:
    """解析路径节点数据"""
    time_window = None
    if "time_window" in node_data and node_data["time_window"]:
        time_window = parse_time_window(node_data["time_window"])

    deviation_rule = None
    if "deviation_rule" in node_data:
        deviation_rule = parse_deviation_rule(node_data["deviation_rule"])

    return PathwayNode(
        node_id=node_data["node_id"],
        name=node_data["name"],
        node_type=node_data.get("node_type", "treatment"),
        department=node_data.get("department", ""),
        responsible_doctor=node_data.get("responsible_doctor"),
        time_window=time_window,
        deviation_rule=deviation_rule or DeviationRule(),
        description=node_data.get("description"),
        prerequisites=node_data.get("prerequisites", []),
        key_indicators=node_data.get("key_indicators", []),
    )


def parse_pathway(pathway_data: Dict[str, Any]) -> Pathway:
    """解析临床路径数据"""
    nodes = []
    for node_data in pathway_data.get("nodes", []):
        nodes.append(parse_pathway_node(node_data))

    return Pathway(
        pathway_id=pathway_data["pathway_id"],
        name=pathway_data["name"],
        disease=pathway_data.get("disease", ""),
        disease_code=pathway_data.get("disease_code"),
        version=pathway_data.get("version", "1.0"),
        nodes=nodes,
        description=pathway_data.get("description"),
        applicable_departments=pathway_data.get("applicable_departments", []),
        average_length_of_stay=pathway_data.get("average_length_of_stay"),
    )


def load_pathways(yaml_path: str) -> Tuple[List[Pathway], List[str]]:
    """
    加载临床路径定义

    Returns:
        (pathways, warnings): 路径列表和警告信息列表
    """
    warnings = []

    try:
        data = load_yaml(yaml_path)
    except PathwayLoadError as e:
        raise e

    pathways = []
    pathways_data = data.get("pathways", [])

    if not pathways_data:
        warnings.append("警告: YAML文件中未找到pathways数据")

    for idx, pathway_data in enumerate(pathways_data):
        try:
            pathway = parse_pathway(pathway_data)
            pathways.append(pathway)
        except Exception as e:
            warnings.append(f"警告: 解析路径 {idx+1} 失败 - {e}")

    return pathways, warnings


def validate_pathway(pathway: Pathway) -> List[str]:
    """验证路径定义的完整性和一致性"""
    errors = []

    if not pathway.pathway_id:
        errors.append("路径ID不能为空")

    if not pathway.name:
        errors.append(f"路径 {pathway.pathway_id}: 名称不能为空")

    if not pathway.nodes:
        errors.append(f"路径 {pathway.pathway_id}: 节点列表为空")
        return errors

    node_ids = {node.node_id for node in pathway.nodes}

    for node in pathway.nodes:
        if not node.node_id:
            errors.append(f"节点ID不能为空")

        if node.time_window:
            if node.time_window.earliest_offset > node.time_window.latest_offset:
                errors.append(f"节点 {node.node_id}: 时间窗口 earliest > latest")

        for prereq in node.prerequisites:
            if prereq not in node_ids:
                errors.append(f"节点 {node.node_id}: 前置节点 {prereq} 不存在")

    return errors


def load_executions(csv_path: str) -> Tuple[List[NodeExecution], List[str]]:
    """
    加载执行记录CSV

    Returns:
        (executions, warnings): 执行记录列表和警告信息列表
    """
    warnings = []

    if not Path(csv_path).exists():
        raise ExecutionLoadError(f"文件不存在: {csv_path}")

    executions = []

    try:
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                try:
                    execution_time = None
                    if row.get("execution_time"):
                        try:
                            execution_time = datetime.strptime(
                                row["execution_time"], "%Y-%m-%d %H:%M:%S"
                            )
                        except ValueError:
                            try:
                                execution_time = datetime.strptime(
                                    row["execution_time"], "%Y-%m-%d"
                                )
                            except ValueError:
                                warnings.append(
                                    f"警告: 第{row_num}行时间格式错误: {row['execution_time']}"
                                )

                    execution = NodeExecution(
                        patient_id=row.get("patient_id", ""),
                        pathway_id=row.get("pathway_id", ""),
                        node_id=row.get("node_id", ""),
                        execution_time=execution_time,
                        execution_result=row.get("execution_result", "not_started"),
                        executor=row.get("executor"),
                        notes=row.get("notes"),
                        deviation_reason=row.get("deviation_reason"),
                    )
                    executions.append(execution)

                except Exception as e:
                    warnings.append(f"警告: 第{row_num}行解析失败 - {e}")

    except csv.Error as e:
        raise ExecutionLoadError(f"CSV解析错误: {e}")

    return executions, warnings


def validate_execution(execution: NodeExecution, pathways: List[Pathway]) -> List[str]:
    """验证执行记录的合法性"""
    errors = []

    pathway_ids = {p.pathway_id for p in pathways}
    if execution.pathway_id and execution.pathway_id not in pathway_ids:
        errors.append(
            f"执行记录 {execution.patient_id}/{execution.node_id}: "
            f"路径ID {execution.pathway_id} 不存在"
        )

    if execution.pathway_id:
        for pathway in pathways:
            if pathway.pathway_id == execution.pathway_id:
                node_ids = {n.node_id for n in pathway.nodes}
                if execution.node_id and execution.node_id not in node_ids:
                    errors.append(
                        f"执行记录 {execution.patient_id}/{execution.node_id}: "
                        f"节点ID不存在于路径中"
                    )
                break

    valid_results = {
        "completed",
        "deviation_early",
        "deviation_late",
        "not_started",
        "missed",
    }
    if execution.execution_result and execution.execution_result not in valid_results:
        errors.append(
            f"执行记录 {execution.patient_id}/{execution.node_id}: "
            f"无效的执行结果 {execution.execution_result}"
        )

    return errors


class PathwayLoader:
    """临床路径数据加载器"""

    def __init__(self, yaml_path: str, csv_path: str):
        self.yaml_path = yaml_path
        self.csv_path = csv_path
        self._pathways: Optional[List[Pathway]] = None
        self._executions: Optional[List[NodeExecution]] = None
        self._warnings: List[str] = []

    def load(self) -> Tuple[List[Pathway], List[NodeExecution]]:
        """
        加载所有数据

        Returns:
            (pathways, executions): 路径列表和执行记录列表
        """
        self._warnings = []

        pathways, path_warnings = load_pathways(self.yaml_path)
        self._warnings.extend(path_warnings)

        for pathway in pathways:
            errors = validate_pathway(pathway)
            if errors:
                self._warnings.extend(f"路径 {pathway.pathway_id}: {e}" for e in errors)

        self._pathways = pathways

        executions, exec_warnings = load_executions(self.csv_path)
        self._warnings.extend(exec_warnings)

        for execution in executions:
            errors = validate_execution(execution, pathways)
            if errors:
                self._warnings.extend(errors)

        self._executions = executions

        return pathways, executions

    @property
    def warnings(self) -> List[str]:
        """获取加载过程中的警告信息"""
        return self._warnings

    def get_pathway(self, pathway_id: str) -> Optional[Pathway]:
        """根据ID获取路径"""
        if self._pathways is None:
            self.load()
        assert self._pathways is not None
        for pathway in self._pathways:
            if pathway.pathway_id == pathway_id:
                return pathway
        return None

    def get_executions_by_patient(self, patient_id: str) -> List[NodeExecution]:
        """获取指定患者的所有执行记录"""
        if self._executions is None:
            self.load()
        assert self._executions is not None
        return [e for e in self._executions if e.patient_id == patient_id]

    def get_executions_by_pathway(self, pathway_id: str) -> List[NodeExecution]:
        """获取指定路径的所有执行记录"""
        if self._executions is None:
            self.load()
        assert self._executions is not None
        return [e for e in self._executions if e.pathway_id == pathway_id]

    def get_executions_by_node(
        self, pathway_id: str, node_id: str
    ) -> List[NodeExecution]:
        """获取指定节点的所有执行记录"""
        if self._executions is None:
            self.load()
        assert self._executions is not None
        return [
            e
            for e in self._executions
            if e.pathway_id == pathway_id and e.node_id == node_id
        ]

    def get_executions_by_executor(self, executor: str) -> List[NodeExecution]:
        """获取指定执行人的所有执行记录"""
        if self._executions is None:
            self.load()
        assert self._executions is not None
        return [e for e in self._executions if e.executor == executor]
