"""
测试临床路径加载器
使用 conftest.py 中的 fixtures
"""
import pytest
from pathlib import Path
from datetime import datetime

from data.pathway_loader import (
    PathwayLoader,
    load_pathways,
    load_executions,
    validate_pathway,
    validate_execution,
    PathwayLoadError,
    ExecutionLoadError
)
from data.pathway_schema import Pathway


class TestLoadPathways:
    """测试路径加载功能"""

    def test_load_sample_pathways(self, temp_yaml_file):
        """测试加载示例路径文件"""
        pathways, warnings = load_pathways(str(temp_yaml_file))
        assert len(pathways) == 1
        assert warnings == []

    def test_pathway_structure(self, sample_pathways):
        """测试路径结构"""
        pathways = sample_pathways
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")

        assert cp001.name == "社区获得性肺炎（CAP）临床路径"
        assert cp001.disease == "社区获得性肺炎"
        assert len(cp001.nodes) == 5

    def test_node_structure(self, sample_pathways):
        """测试节点结构"""
        pathways = sample_pathways
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        node1 = cp001.get_node("CP001-N01")

        assert node1 is not None
        assert node1.name == "入院评估"
        assert node1.time_window is not None
        assert node1.time_window.earliest_offset == 0
        assert node1.time_window.latest_offset == 1

    def test_prerequisites(self, sample_pathways):
        """测试前置节点"""
        pathways = sample_pathways
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        node3 = cp001.get_node("CP001-N03")

        assert "CP001-N01" in node3.prerequisites

    def test_prerequisites_cp001_n04(self, sample_pathways):
        """测试节点4的前置节点"""
        pathways = sample_pathways
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        node4 = cp001.get_node("CP001-N04")

        assert "CP001-N03" in node4.prerequisites

    def test_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(PathwayLoadError):
            load_pathways("nonexistent.yaml")

    def test_multiple_pathways(self):
        """测试加载多条路径"""
        pathways, warnings = load_pathways(str(Path(__file__).parent.parent / "data" / "sample_pathways.yaml"))
        assert len(pathways) >= 2


class TestLoadExecutions:
    """测试执行记录加载"""

    def test_load_sample_executions(self, temp_csv_file):
        """测试加载示例执行记录"""
        executions, warnings = load_executions(str(temp_csv_file))
        assert len(executions) == 4
        assert len(warnings) == 0

    def test_execution_structure(self, sample_executions):
        """测试执行记录结构"""
        exec1 = sample_executions[0]

        assert exec1.patient_id == "P001"
        assert exec1.pathway_id == "CP-001"
        assert exec1.node_id == "CP001-N01"
        assert exec1.execution_result == "completed"
        assert exec1.executor == "张三"

    def test_execution_time_parsing(self, sample_executions):
        """测试时间解析"""
        exec1 = next(e for e in sample_executions if e.patient_id == "P001" and e.node_id == "CP001-N01")

        assert exec1.execution_time is not None
        assert exec1.execution_time.year == 2024
        assert exec1.execution_time.month == 3
        assert exec1.execution_time.day == 1

    def test_not_started_execution(self, sample_executions):
        """测试未开始执行记录"""
        # 创建一个未开始的执行记录
        from data.execution_schema import NodeExecution
        exec_not_started = NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N03",
            execution_time=None,
            execution_result="not_started"
        )

        assert exec_not_started.execution_time is None
        assert exec_not_started.execution_result == "not_started"

    def test_deviation_execution(self, sample_executions):
        """测试偏离执行记录"""
        exec_deviation = next(
            e for e in sample_executions if e.execution_result == "deviation_late"
        )

        assert exec_deviation is not None
        assert exec_deviation.deviation_reason is not None


class TestPathwayLoader:
    """测试综合加载器"""

    def test_load_all(self, pathway_loader):
        """测试加载所有数据"""
        loader, pathways, executions = pathway_loader

        assert len(pathways) >= 2
        assert len(executions) > 0

    def test_get_pathway(self, pathway_loader):
        """测试获取指定路径"""
        loader, pathways, executions = pathway_loader

        cp001 = loader.get_pathway("CP-001")
        assert cp001 is not None
        assert cp001.pathway_id == "CP-001"

    def test_get_nonexistent_pathway(self, pathway_loader):
        """测试获取不存在的路径"""
        loader, pathways, executions = pathway_loader

        result = loader.get_pathway("NONEXISTENT")
        assert result is None

    def test_get_executions_by_patient(self, pathway_loader):
        """测试按患者筛选"""
        loader, pathways, executions = pathway_loader

        p001_executions = loader.get_executions_by_patient("P001")
        assert len(p001_executions) > 0
        assert all(e.patient_id == "P001" for e in p001_executions)

    def test_get_executions_by_pathway(self, pathway_loader):
        """测试按路径筛选"""
        loader, pathways, executions = pathway_loader

        cp001_executions = loader.get_executions_by_pathway("CP-001")
        assert len(cp001_executions) > 0
        assert all(e.pathway_id == "CP-001" for e in cp001_executions)

    def test_get_executions_by_node(self, pathway_loader):
        """测试按节点筛选"""
        loader, pathways, executions = pathway_loader

        n01_executions = loader.get_executions_by_node("CP-001", "CP001-N01")
        assert len(n01_executions) > 0
        assert all(e.node_id == "CP001-N01" for e in n01_executions)

    def test_get_executions_by_executor(self, pathway_loader):
        """测试按执行人筛选"""
        loader, pathways, executions = pathway_loader

        zhang_executions = loader.get_executions_by_executor("张三")
        assert len(zhang_executions) > 0
        assert all(e.executor == "张三" for e in zhang_executions)

    def test_warnings_collected(self, pathway_loader):
        """测试警告信息收集"""
        loader, pathways, executions = pathway_loader
        # 如果有验证错误或警告，会被收集到 warnings 中
        assert isinstance(loader.warnings, list)


class TestValidatePathway:
    """测试路径验证"""

    def test_valid_pathway(self, sample_pathways):
        """测试有效路径"""
        pathway = sample_pathways[0]
        errors = validate_pathway(pathway)
        assert errors == []

    def test_missing_pathway_id(self):
        """测试缺失路径ID"""
        pathway = Pathway(
            pathway_id="",
            name="Test",
            disease="Test"
        )
        errors = validate_pathway(pathway)
        assert len(errors) > 0

    def test_missing_name(self):
        """测试缺失名称"""
        pathway = Pathway(
            pathway_id="TEST-001",
            name="",
            disease="Test"
        )
        errors = validate_pathway(pathway)
        assert len(errors) > 0

    def test_empty_nodes(self):
        """测试空节点列表"""
        pathway = Pathway(
            pathway_id="TEST-001",
            name="Test",
            disease="Test",
            nodes=[]
        )
        errors = validate_pathway(pathway)
        assert len(errors) > 0

    def test_invalid_prerequisite(self, sample_pathways):
        """测试无效前置节点"""
        pathways = sample_pathways
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        cp001.nodes[0].prerequisites = ["NONEXISTENT"]

        errors = validate_pathway(cp001)
        assert any("不存在" in e for e in errors)

    def test_invalid_time_window(self, sample_pathways):
        """测试无效时间窗口"""
        pathways = sample_pathways
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        # earliest > latest
        cp001.nodes[0].time_window.earliest_offset = 5
        cp001.nodes[0].time_window.latest_offset = 1

        errors = validate_pathway(cp001)
        assert any("earliest > latest" in e or "时间窗口" in e for e in errors)


class TestValidateExecution:
    """测试执行记录验证"""

    def test_valid_execution(self, sample_pathways, sample_executions):
        """测试有效执行记录"""
        pathway = sample_pathways[0]
        execution = sample_executions[0]
        errors = validate_execution(execution, [pathway])
        assert errors == []

    def test_invalid_pathway_id(self, sample_pathways, sample_executions):
        """测试无效路径ID"""
        pathway = sample_pathways[0]
        execution = sample_executions[0]
        execution.pathway_id = "NONEXISTENT"
        errors = validate_execution(execution, [pathway])
        assert len(errors) > 0

    def test_invalid_node_id(self, sample_pathways, sample_executions):
        """测试无效节点ID"""
        pathway = sample_pathways[0]
        execution = sample_executions[0]
        execution.node_id = "NONEXISTENT"
        errors = validate_execution(execution, [pathway])
        assert len(errors) > 0

    def test_invalid_execution_result(self, sample_pathways, sample_executions):
        """测试无效执行结果"""
        pathway = sample_pathways[0]
        execution = sample_executions[0]
        execution.execution_result = "invalid_status"
        errors = validate_execution(execution, [pathway])
        assert len(errors) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])