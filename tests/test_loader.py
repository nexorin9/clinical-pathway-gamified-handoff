"""
测试数据加载模块
"""
import pytest
from pathlib import Path
from datetime import datetime

from data.pathway_loader import (
    PathwayLoader,
    load_pathways,
    load_executions,
    validate_pathway,
    validate_execution
)
from data.pathway_schema import Pathway
from data.execution_schema import NodeExecution


# 测试数据路径
TEST_DATA_DIR = Path(__file__).parent.parent / "data"
SAMPLE_PATHWAYS = TEST_DATA_DIR / "sample_pathways.yaml"
SAMPLE_EXECUTIONS = TEST_DATA_DIR / "sample_executions.csv"


class TestLoadPathways:
    """测试路径加载"""

    def test_load_sample_pathways(self):
        """测试加载示例路径文件"""
        pathways, warnings = load_pathways(str(SAMPLE_PATHWAYS))
        assert len(pathways) == 3
        assert warnings == []

    def test_pathway_structure(self):
        """测试路径结构"""
        pathways, _ = load_pathways(str(SAMPLE_PATHWAYS))
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")

        assert cp001.name == "社区获得性肺炎（CAP）临床路径"
        assert cp001.disease == "社区获得性肺炎"
        assert len(cp001.nodes) == 5

    def test_node_structure(self):
        """测试节点结构"""
        pathways, _ = load_pathways(str(SAMPLE_PATHWAYS))
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        node1 = cp001.get_node("CP001-N01")

        assert node1 is not None
        assert node1.name == "入院评估"
        assert node1.time_window is not None
        assert node1.time_window.earliest_offset == 0
        assert node1.time_window.latest_offset == 1

    def test_prerequisites(self):
        """测试前置节点"""
        pathways, _ = load_pathways(str(SAMPLE_PATHWAYS))
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        node3 = cp001.get_node("CP001-N03")

        assert "CP001-N01" in node3.prerequisites

    def test_prerequisites_cp001_n04(self):
        """测试节点4的前置节点"""
        pathways, _ = load_pathways(str(SAMPLE_PATHWAYS))
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        node4 = cp001.get_node("CP001-N04")

        assert "CP001-N03" in node4.prerequisites

    def test_nonexistent_file(self):
        """测试加载不存在的文件"""
        from data.pathway_loader import PathwayLoadError
        with pytest.raises(PathwayLoadError):
            load_pathways("nonexistent.yaml")


class TestLoadExecutions:
    """测试执行记录加载"""

    def test_load_sample_executions(self):
        """测试加载示例执行记录"""
        executions, warnings = load_executions(str(SAMPLE_EXECUTIONS))
        assert len(executions) > 0
        assert len(warnings) == 0

    def test_execution_structure(self):
        """测试执行记录结构"""
        executions, _ = load_executions(str(SAMPLE_EXECUTIONS))
        exec1 = executions[0]

        assert exec1.patient_id == "P001"
        assert exec1.pathway_id == "CP-001"
        assert exec1.node_id == "CP001-N01"
        assert exec1.execution_result == "completed"
        assert exec1.executor == "张三"

    def test_execution_time_parsing(self):
        """测试时间解析"""
        executions, _ = load_executions(str(SAMPLE_EXECUTIONS))
        exec1 = next(e for e in executions if e.patient_id == "P001" and e.node_id == "CP001-N01")

        assert exec1.execution_time is not None
        assert exec1.execution_time.year == 2024
        assert exec1.execution_time.month == 3
        assert exec1.execution_time.day == 1

    def test_not_started_execution(self):
        """测试未开始执行记录"""
        executions, _ = load_executions(str(SAMPLE_EXECUTIONS))
        exec_not_started = next(
            (e for e in executions if e.execution_result == "not_started"),
            None
        )

        assert exec_not_started is not None
        assert exec_not_started.execution_time is None

    def test_deviation_execution(self):
        """测试偏离执行记录"""
        executions, _ = load_executions(str(SAMPLE_EXECUTIONS))
        exec_deviation = next(
            (e for e in executions if e.execution_result == "deviation_late"),
            None
        )

        assert exec_deviation is not None
        assert exec_deviation.deviation_reason is not None


class TestPathwayLoader:
    """测试综合加载器"""

    def test_load_all(self):
        """测试加载所有数据"""
        loader = PathwayLoader(str(SAMPLE_PATHWAYS), str(SAMPLE_EXECUTIONS))
        pathways, executions = loader.load()

        assert len(pathways) == 3
        assert len(executions) > 0

    def test_get_pathway(self):
        """测试获取指定路径"""
        loader = PathwayLoader(str(SAMPLE_PATHWAYS), str(SAMPLE_EXECUTIONS))
        loader.load()

        cp001 = loader.get_pathway("CP-001")
        assert cp001 is not None
        assert cp001.pathway_id == "CP-001"

    def test_get_executions_by_patient(self):
        """测试按患者筛选"""
        loader = PathwayLoader(str(SAMPLE_PATHWAYS), str(SAMPLE_EXECUTIONS))
        loader.load()

        p001_executions = loader.get_executions_by_patient("P001")
        assert len(p001_executions) > 0
        assert all(e.patient_id == "P001" for e in p001_executions)

    def test_get_executions_by_executor(self):
        """测试按执行人筛选"""
        loader = PathwayLoader(str(SAMPLE_PATHWAYS), str(SAMPLE_EXECUTIONS))
        loader.load()

        zhang_executions = loader.get_executions_by_executor("张三")
        assert len(zhang_executions) > 0
        assert all(e.executor == "张三" for e in zhang_executions)


class TestValidatePathway:
    """测试路径验证"""

    def test_valid_pathway(self):
        """测试有效路径"""
        pathways, _ = load_pathways(str(SAMPLE_PATHWAYS))
        errors = validate_pathway(pathways[0])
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

    def test_invalid_prerequisite(self):
        """测试无效前置节点"""
        pathways, _ = load_pathways(str(SAMPLE_PATHWAYS))
        cp001 = next(p for p in pathways if p.pathway_id == "CP-001")
        cp001.nodes[0].prerequisites = ["NONEXISTENT"]

        errors = validate_pathway(cp001)
        assert any("不存在" in e for e in errors)