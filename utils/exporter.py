"""
数据导出工具
支持将打卡数据导出为CSV/JSON/Excel格式
"""

import csv
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

try:
    import pandas as pd

    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


class ExporterError(Exception):
    """导出异常"""

    pass


def export_executions_to_csv(executions: List[Any], output_path: str) -> None:
    """
    将执行记录导出为CSV格式

    Args:
        executions: 执行记录列表
        output_path: 输出文件路径
    """
    if not executions:
        raise ExporterError("没有数据可导出")

    fieldnames = [
        "patient_id",
        "pathway_id",
        "node_id",
        "execution_time",
        "execution_result",
        "executor",
        "notes",
        "deviation_reason",
    ]

    try:
        with open(output_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for exec_record in executions:
                row = {
                    "patient_id": exec_record.patient_id,
                    "pathway_id": exec_record.pathway_id,
                    "node_id": exec_record.node_id,
                    "execution_time": (
                        exec_record.execution_time.isoformat()
                        if exec_record.execution_time
                        else ""
                    ),
                    "execution_result": exec_record.execution_result,
                    "executor": exec_record.executor or "",
                    "notes": exec_record.notes or "",
                    "deviation_reason": exec_record.deviation_reason or "",
                }
                writer.writerow(row)
    except IOError as e:
        raise ExporterError(f"CSV写入失败: {e}")


def export_executions_to_json(executions: List[Any], output_path: str) -> None:
    """
    将执行记录导出为JSON格式

    Args:
        executions: 执行记录列表
        output_path: 输出文件路径
    """
    if not executions:
        raise ExporterError("没有数据可导出")

    data = []
    for exec_record in executions:
        data.append(
            {
                "patient_id": exec_record.patient_id,
                "pathway_id": exec_record.pathway_id,
                "node_id": exec_record.node_id,
                "execution_time": (
                    exec_record.execution_time.isoformat()
                    if exec_record.execution_time
                    else None
                ),
                "execution_result": exec_record.execution_result,
                "executor": exec_record.executor,
                "notes": exec_record.notes,
                "deviation_reason": exec_record.deviation_reason,
            }
        )

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except IOError as e:
        raise ExporterError(f"JSON写入失败: {e}")


def export_executions_to_excel(executions: List[Any], output_path: str) -> None:
    """
    将执行记录导出为Excel格式

    Args:
        executions: 执行记录列表
        output_path: 输出文件路径
    """
    if not PANDAS_AVAILABLE:
        raise ExporterError(
            "pandas未安装，无法导出Excel格式。请运行: pip install pandas openpyxl"
        )

    if not executions:
        raise ExporterError("没有数据可导出")

    data = []
    for exec_record in executions:
        data.append(
            {
                "患者ID": exec_record.patient_id,
                "路径ID": exec_record.pathway_id,
                "节点ID": exec_record.node_id,
                "执行时间": (
                    exec_record.execution_time.isoformat()
                    if exec_record.execution_time
                    else ""
                ),
                "执行结果": exec_record.execution_result,
                "执行人": exec_record.executor or "",
                "备注": exec_record.notes or "",
                "偏离原因": exec_record.deviation_reason or "",
            }
        )

    try:
        df = pd.DataFrame(data)
        df.to_excel(output_path, index=False, engine="openpyxl")
    except Exception as e:
        raise ExporterError(f"Excel写入失败: {e}")


def export_pathways_to_csv(pathways: List[Any], output_path: str) -> None:
    """
    将路径定义导出为CSV格式

    Args:
        pathways: 路径列表
        output_path: 输出文件路径
    """
    if not pathways:
        raise ExporterError("没有数据可导出")

    rows = []
    for pathway in pathways:
        for node in pathway.nodes:
            rows.append(
                {
                    "pathway_id": pathway.pathway_id,
                    "pathway_name": pathway.name,
                    "disease": pathway.disease,
                    "node_id": node.node_id,
                    "node_name": node.name,
                    "node_type": node.node_type,
                    "department": node.department,
                    "responsible_doctor": node.responsible_doctor or "",
                    "description": node.description or "",
                }
            )

    fieldnames = [
        "pathway_id",
        "pathway_name",
        "disease",
        "node_id",
        "node_name",
        "node_type",
        "department",
        "responsible_doctor",
        "description",
    ]

    try:
        with open(output_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    except IOError as e:
        raise ExporterError(f"CSV写入失败: {e}")


def export_pathways_to_json(pathways: List[Any], output_path: str) -> None:
    """
    将路径定义导出为JSON格式

    Args:
        pathways: 路径列表
        output_path: 输出文件路径
    """
    if not pathways:
        raise ExporterError("没有数据可导出")

    data = []
    for pathway in pathways:
        pathway_dict = {
            "pathway_id": pathway.pathway_id,
            "name": pathway.name,
            "disease": pathway.disease,
            "disease_code": pathway.disease_code,
            "version": pathway.version,
            "description": pathway.description,
            "applicable_departments": pathway.applicable_departments,
            "average_length_of_stay": pathway.average_length_of_stay,
            "nodes": [],
        }
        for node in pathway.nodes:
            node_dict = {
                "node_id": node.node_id,
                "name": node.name,
                "node_type": node.node_type,
                "department": node.department,
                "responsible_doctor": node.responsible_doctor,
                "description": node.description,
                "prerequisites": node.prerequisites,
                "key_indicators": node.key_indicators,
            }
            if node.time_window:
                node_dict["time_window"] = {
                    "earliest_offset": node.time_window.earliest_offset,
                    "latest_offset": node.time_window.latest_offset,
                    "target_offset": node.time_window.target_offset,
                }
            if node.deviation_rule:
                node_dict["deviation_rule"] = {
                    "early_deviation_penalty": node.deviation_rule.early_deviation_penalty,
                    "late_deviation_penalty": node.deviation_rule.late_deviation_penalty,
                    "missed_penalty": node.deviation_rule.missed_penalty,
                    "early_tolerance_days": node.deviation_rule.early_tolerance_days,
                }
            pathway_dict["nodes"].append(node_dict)
        data.append(pathway_dict)

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except IOError as e:
        raise ExporterError(f"JSON写入失败: {e}")


def export_stats_to_csv(stats: Dict[str, Any], output_path: str) -> None:
    """
    将统计数据导出为CSV格式

    Args:
        stats: 统计数据字典
        output_path: 输出文件路径
    """
    rows = []
    for key, value in stats.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                rows.append({"category": key, "metric": sub_key, "value": sub_value})
        else:
            rows.append({"category": "summary", "metric": key, "value": value})

    fieldnames = ["category", "metric", "value"]

    try:
        with open(output_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    except IOError as e:
        raise ExporterError(f"CSV写入失败: {e}")


def export_stats_to_json(stats: Dict[str, Any], output_path: str) -> None:
    """
    将统计数据导出为JSON格式

    Args:
        stats: 统计数据字典
        output_path: 输出文件路径
    """
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
    except IOError as e:
        raise ExporterError(f"JSON写入失败: {e}")


class DataExporter:
    """数据导出器"""

    SUPPORTED_FORMATS = ["csv", "json", "excel"]

    def __init__(self, output_dir: str = "./exports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, data: Any, filename: str, format: str = "csv") -> str:
        """
        导出数据到指定格式

        Args:
            data: 要导出的数据
            filename: 文件名（不含扩展名）
            format: 格式 ('csv', 'json', 'excel')

        Returns:
            导出文件的完整路径
        """
        if format not in self.SUPPORTED_FORMATS:
            raise ExporterError(
                f"不支持的格式: {format}。支持的格式: {self.SUPPORTED_FORMATS}"
            )

        if format == "csv":
            output_path = self.output_dir / f"{filename}.csv"
            if isinstance(data, list) and len(data) > 0:
                if hasattr(data[0], "patient_id"):
                    export_executions_to_csv(data, str(output_path))
                else:
                    export_pathways_to_csv(data, str(output_path))
            else:
                raise ExporterError("无效的数据格式")
        elif format == "json":
            output_path = self.output_dir / f"{filename}.json"
            if isinstance(data, list) and len(data) > 0:
                if hasattr(data[0], "patient_id"):
                    export_executions_to_json(data, str(output_path))
                else:
                    export_pathways_to_json(data, str(output_path))
            else:
                raise ExporterError("无效的数据格式")
        elif format == "excel":
            if not PANDAS_AVAILABLE:
                raise ExporterError("pandas未安装，无法导出Excel格式")
            output_path = self.output_dir / f"{filename}.xlsx"
            if isinstance(data, list) and len(data) > 0:
                if hasattr(data[0], "patient_id"):
                    export_executions_to_excel(data, str(output_path))
                else:
                    raise ExporterError("Excel导出仅支持执行记录数据")
            else:
                raise ExporterError("无效的数据格式")

        return str(output_path)

    def export_with_timestamp(
        self, data: Any, filename: str, format: str = "csv"
    ) -> str:
        """
        带时间戳的导出（避免文件覆盖）

        Args:
            data: 要导出的数据
            filename: 文件名（不含扩展名）
            format: 格式

        Returns:
            导出文件的完整路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self.export(data, f"{filename}_{timestamp}", format)
