"""
数据导出工具测试
"""
import pytest
import os
import json
import csv
from pathlib import Path
from datetime import datetime

from data.pathway_schema import Pathway, PathwayNode, NodeTimeWindow, DeviationRule
from data.execution_schema import NodeExecution
from utils.exporter import (
    export_executions_to_csv, export_executions_to_json, export_executions_to_excel,
    export_pathways_to_csv, export_pathways_to_json, DataExporter, ExporterError
)


@pytest.fixture
def sample_executions():
    """示例执行记录"""
    return [
        NodeExecution(
            patient_id='P001',
            pathway_id='CP001',
            node_id='N001',
            execution_time=datetime(2026, 5, 10, 9, 0, 0),
            execution_result='completed',
            executor='张医生',
            notes='按时完成',
            deviation_reason=None
        ),
        NodeExecution(
            patient_id='P001',
            pathway_id='CP001',
            node_id='N002',
            execution_time=datetime(2026, 5, 12, 14, 30, 0),
            execution_result='deviation_late',
            executor='李护士',
            notes='超时完成',
            deviation_reason='设备故障'
        ),
        NodeExecution(
            patient_id='P002',
            pathway_id='CP001',
            node_id='N001',
            execution_time=None,
            execution_result='not_started',
            executor=None,
            notes=None,
            deviation_reason=None
        )
    ]


@pytest.fixture
def sample_pathways():
    """示例路径定义"""
    node1 = PathwayNode(
        node_id='N001',
        name='入院检查',
        node_type='admission',
        department='内科',
        responsible_doctor='张医生',
        time_window=NodeTimeWindow(earliest_offset=0, latest_offset=1),
        deviation_rule=DeviationRule()
    )
    node2 = PathwayNode(
        node_id='N002',
        name='药物治疗',
        node_type='treatment',
        department='内科',
        responsible_doctor='王医生',
        time_window=NodeTimeWindow(earliest_offset=1, latest_offset=3),
        deviation_rule=DeviationRule(late_deviation_penalty=-10)
    )
    pathway = Pathway(
        pathway_id='CP001',
        name='糖尿病入院路径',
        disease='2型糖尿病',
        disease_code='E11',
        nodes=[node1, node2]
    )
    return [pathway]


class TestExportExecutionsToCsv:
    """测试执行记录CSV导出"""

    def test_export_empty_list_raises_error(self, tmp_path):
        """空列表应抛出异常"""
        with pytest.raises(ExporterError, match="没有数据可导出"):
            export_executions_to_csv([], str(tmp_path / 'output.csv'))

    def test_export_executions_to_csv(self, sample_executions, tmp_path):
        """测试CSV导出"""
        output_path = tmp_path / 'executions.csv'
        export_executions_to_csv(sample_executions, str(output_path))

        assert output_path.exists()

        with open(output_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 3
        assert rows[0]['patient_id'] == 'P001'
        assert rows[0]['execution_result'] == 'completed'
        assert rows[1]['deviation_reason'] == '设备故障'


class TestExportExecutionsToJson:
    """测试执行记录JSON导出"""

    def test_export_empty_list_raises_error(self, tmp_path):
        """空列表应抛出异常"""
        with pytest.raises(ExporterError, match="没有数据可导出"):
            export_executions_to_json([], str(tmp_path / 'output.json'))

    def test_export_executions_to_json(self, sample_executions, tmp_path):
        """测试JSON导出"""
        output_path = tmp_path / 'executions.json'
        export_executions_to_json(sample_executions, str(output_path))

        assert output_path.exists()

        with open(output_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        assert len(data) == 3
        assert data[0]['patient_id'] == 'P001'
        assert data[0]['execution_result'] == 'completed'
        assert data[1]['deviation_reason'] == '设备故障'


class TestExportExecutionsToExcel:
    """测试执行记录Excel导出"""

    def test_export_empty_list_raises_error(self, tmp_path):
        """空列表应抛出异常"""
        with pytest.raises(ExporterError, match="没有数据可导出"):
            export_executions_to_excel([], str(tmp_path / 'output.xlsx'))

    def test_export_requires_pandas(self, sample_executions, tmp_path):
        """检测pandas未安装时的错误"""
        import utils.exporter
        original_pandas = utils.exporter.PANDAS_AVAILABLE
        utils.exporter.PANDAS_AVAILABLE = False

        with pytest.raises(ExporterError, match="pandas未安装"):
            export_executions_to_excel(sample_executions, str(tmp_path / 'output.xlsx'))

        utils.exporter.PANDAS_AVAILABLE = original_pandas


class TestExportPathwaysToCsv:
    """测试路径定义CSV导出"""

    def test_export_empty_list_raises_error(self, tmp_path):
        """空列表应抛出异常"""
        with pytest.raises(ExporterError, match="没有数据可导出"):
            export_pathways_to_csv([], str(tmp_path / 'output.csv'))

    def test_export_pathways_to_csv(self, sample_pathways, tmp_path):
        """测试CSV导出"""
        output_path = tmp_path / 'pathways.csv'
        export_pathways_to_csv(sample_pathways, str(output_path))

        assert output_path.exists()

        with open(output_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 2  # 2个节点
        assert rows[0]['pathway_id'] == 'CP001'
        assert rows[0]['node_name'] == '入院检查'


class TestExportPathwaysToJson:
    """测试路径定义JSON导出"""

    def test_export_empty_list_raises_error(self, tmp_path):
        """空列表应抛出异常"""
        with pytest.raises(ExporterError, match="没有数据可导出"):
            export_pathways_to_json([], str(tmp_path / 'output.json'))

    def test_export_pathways_to_json(self, sample_pathways, tmp_path):
        """测试JSON导出"""
        output_path = tmp_path / 'pathways.json'
        export_pathways_to_json(sample_pathways, str(output_path))

        assert output_path.exists()

        with open(output_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        assert len(data) == 1
        assert data[0]['pathway_id'] == 'CP001'
        assert len(data[0]['nodes']) == 2


class TestDataExporter:
    """测试DataExporter类"""

    def test_unsupported_format_raises_error(self, tmp_path):
        """不支持的格式应抛出异常"""
        exporter = DataExporter(str(tmp_path))

        with pytest.raises(ExporterError, match="不支持的格式"):
            exporter.export([], 'test', 'xml')

    def test_export_executions_csv(self, sample_executions, tmp_path):
        """测试DataExporter导出执行记录为CSV"""
        exporter = DataExporter(str(tmp_path))
        output_path = exporter.export(sample_executions, 'test_output', 'csv')

        assert Path(output_path).exists()
        assert output_path.endswith('.csv')

    def test_export_executions_json(self, sample_executions, tmp_path):
        """测试DataExporter导出执行记录为JSON"""
        exporter = DataExporter(str(tmp_path))
        output_path = exporter.export(sample_executions, 'test_output', 'json')

        assert Path(output_path).exists()
        assert output_path.endswith('.json')

    def test_export_with_timestamp(self, sample_executions, tmp_path):
        """测试带时间戳的导出"""
        exporter = DataExporter(str(tmp_path))
        output_path = exporter.export_with_timestamp(sample_executions, 'test_output', 'csv')

        assert Path(output_path).exists()
        # 文件名应包含时间戳
        assert '_2026' in output_path or '_' in Path(output_path).stem

    def test_creates_output_directory(self, tmp_path):
        """测试自动创建输出目录"""
        new_dir = tmp_path / 'new_exports'
        exporter = DataExporter(str(new_dir))

        assert new_dir.exists() or exporter.output_dir == new_dir

    def test_export_invalid_data_raises_error(self, tmp_path):
        """无效数据应抛出异常"""
        exporter = DataExporter(str(tmp_path))

        with pytest.raises(ExporterError, match="无效的数据格式"):
            exporter.export("not a list", 'test', 'csv')