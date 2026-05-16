"""
测试节点状态规则引擎
使用 conftest.py 中的 fixtures
"""
import pytest
from datetime import datetime, timedelta

from engine.node_status_engine import (
    NodeStatusEngine,
    NodeStatusResult,
    compute_execution_stats
)
from data.execution_schema import NodeExecution


class TestNodeStatusEngine:
    """节点状态引擎测试"""

    def test_engine_init(self, sample_pathways):
        """测试引擎初始化"""
        engine = NodeStatusEngine(sample_pathways)
        assert len(engine.pathways) == 2
        assert "CP-001" in engine.pathways
        assert "CP-002" in engine.pathways

    def test_on_time_status(self, node_status_engine):
        """测试按时完成状态"""
        admission = datetime(2024, 1, 1)
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N01",
            execution_time=datetime(2024, 1, 1),
            execution_result="completed"
        )

        result = node_status_engine.evaluate_node_status(
            "P001", "CP-001", "CP001-N01", execution, admission
        )

        assert result.status == "on_time"
        assert result.executed_day == 0
        assert result.penalty == 0

    def test_early_on_time_status(self, node_status_engine):
        """测试在时间窗口内的提前完成（仍算按时）"""
        admission = datetime(2024, 1, 1)
        # CP001-N02 时间窗口: earliest=0, latest=2
        # 在 earliest_offset - early_tolerance_days 之内，仍然算按时
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N02",
            execution_time=datetime(2024, 1, 1),  # earliest_offset=0 - early_tolerance=1 之内
            execution_result="completed"
        )

        result = node_status_engine.evaluate_node_status(
            "P001", "CP-001", "CP001-N02", execution, admission
        )

        assert result.status == "on_time"
        assert result.penalty == 0

    def test_early_deviation_status(self, node_status_engine):
        """测试提前偏离状态（超出容差）"""
        admission = datetime(2024, 1, 1)
        # CP001-N02 时间窗口: earliest=0, latest=2, early_tolerance=1
        # 入院前1天执行，超出容差范围
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N02",
            execution_time=datetime(2023, 12, 30),  # 入院前2天
            execution_result="deviation_early"
        )

        result = node_status_engine.evaluate_node_status(
            "P001", "CP-001", "CP001-N02", execution, admission
        )

        assert result.status == "early_deviation"
        assert result.penalty == -5
        assert "提前" in result.deviation_reason

    def test_late_deviation_status(self, node_status_engine):
        """测试超时偏离状态"""
        admission = datetime(2024, 1, 1)
        # CP001-N02 时间窗口: latest=2
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N02",
            execution_time=datetime(2024, 1, 5),  # 超时
            execution_result="deviation_late"
        )

        result = node_status_engine.evaluate_node_status(
            "P001", "CP-001", "CP001-N02", execution, admission
        )

        assert result.status == "late_deviation"
        assert result.executed_day == 4
        assert result.penalty == -10
        assert "超时" in result.deviation_reason

    def test_not_started_status(self, node_status_engine):
        """测试未开始状态"""
        admission = datetime(2024, 1, 1)

        result = node_status_engine.evaluate_node_status(
            "P001", "CP-001", "CP001-N03", None, admission
        )

        assert result.status == "not_started"
        assert result.penalty == -20
        assert result.deviation_reason == "节点未执行"

    def test_missed_status(self, node_status_engine):
        """测试遗漏状态"""
        # 创建没有任何执行记录的节点
        # CP001-N05 有前置节点 CP001-N04
        # 如果 CP001-N04 未执行，CP001-N05 可能被视为遗漏
        # 这里测试一个没有执行记录的节点
        result = node_status_engine.evaluate_node_status(
            "P999", "CP-001", "CP001-N05", None, datetime(2024, 1, 1)
        )

        assert result.status in ["not_started", "missed"]

    def test_evaluate_patient_pathway(self, node_status_engine, sample_executions):
        """测试评估患者路径所有节点"""
        admission = datetime(2024, 3, 1)
        p001_executions = [e for e in sample_executions if e.patient_id == "P001"]

        results = node_status_engine.evaluate_patient_pathway(
            "P001", "CP-001", p001_executions, admission
        )

        assert len(results) == 5  # CP-001 有5个节点
        status_map = {r.node_id: r.status for r in results}
        assert status_map["CP001-N01"] == "on_time"
        assert status_map["CP001-N02"] == "on_time"
        assert status_map["CP001-N03"] == "on_time"
        assert status_map["CP001-N04"] == "on_time"
        assert status_map["CP001-N05"] == "on_time"

    def test_evaluate_patient_pathway_with_deviation(self, node_status_engine, sample_executions):
        """测试有偏离的患者路径评估"""
        admission = datetime(2024, 3, 1)
        p002_executions = [e for e in sample_executions if e.patient_id == "P002"]

        results = node_status_engine.evaluate_patient_pathway(
            "P002", "CP-001", p002_executions, admission
        )

        status_map = {r.node_id: r.status for r in results}
        # CP001-N02 超时执行，应该是 late_deviation
        assert status_map["CP001-N02"] == "late_deviation"

    def test_evaluate_all_executions(self, node_status_engine, sample_executions):
        """测试评估所有执行记录"""
        results = node_status_engine.evaluate_all_executions(sample_executions)

        assert len(results) > 0
        # 检查结果包含必要字段
        for result in results:
            assert result.patient_id is not None
            assert result.pathway_id is not None
            assert result.node_id is not None
            assert result.status is not None

    def test_nonexistent_pathway(self, node_status_engine):
        """测试不存在的路径"""
        admission = datetime(2024, 1, 1)

        with pytest.raises(ValueError, match="不存在"):
            node_status_engine.evaluate_node_status(
                "P001", "NONEXISTENT", "N01", None, admission
            )

    def test_nonexistent_node(self, node_status_engine):
        """测试不存在的节点"""
        admission = datetime(2024, 1, 1)

        with pytest.raises(ValueError, match="不存在"):
            node_status_engine.evaluate_node_status(
                "P001", "CP-001", "NONEXISTENT", None, admission
            )


class TestComputeStats:
    """统计计算测试"""

    def test_compute_execution_stats(self, node_status_engine, sample_executions):
        """测试统计计算"""
        admission = datetime(2024, 3, 1)
        p001_executions = [e for e in sample_executions if e.patient_id == "P001"]
        results = node_status_engine.evaluate_patient_pathway(
            "P001", "CP-001", p001_executions, admission
        )

        stats = compute_execution_stats(results)

        assert stats["total"] == 5
        assert stats["on_time"] == 5
        assert stats["completion_rate"] == 100.0
        assert stats["deviation_rate"] == 0.0

    def test_compute_stats_with_deviation(self, node_status_engine, sample_executions):
        """测试有偏离的统计计算"""
        admission = datetime(2024, 3, 1)
        p002_executions = [e for e in sample_executions if e.patient_id == "P002"]
        results = node_status_engine.evaluate_patient_pathway(
            "P002", "CP-001", p002_executions, admission
        )

        stats = compute_execution_stats(results)

        assert stats["total"] == 5
        assert stats["late_deviation"] >= 1
        assert stats["deviation_rate"] > 0

    def test_compute_stats_mixed(self, node_status_engine, sample_executions):
        """测试混合状态的统计计算"""
        admission = datetime(2024, 3, 1)
        all_results = []
        for patient_id in ["P001", "P002", "P003"]:
            patient_executions = [e for e in sample_executions if e.patient_id == patient_id]
            if patient_executions:
                results = node_status_engine.evaluate_patient_pathway(
                    patient_id, "CP-001", patient_executions, admission
                )
                all_results.extend(results)

        stats = compute_execution_stats(all_results)

        assert stats["total"] > 0
        assert "on_time" in stats
        assert "late_deviation" in stats
        assert "early_deviation" in stats
        assert "not_started" in stats
        assert "missed" in stats

    def test_empty_results(self):
        """测试空结果"""
        stats = compute_execution_stats([])

        assert stats["total"] == 0
        assert stats["on_time"] == 0
        assert stats["early_deviation"] == 0
        assert stats["late_deviation"] == 0
        assert stats["not_started"] == 0
        assert stats["missed"] == 0
        assert stats["completion_rate"] == 0.0
        assert stats["deviation_rate"] == 0.0

    def test_all_on_time(self):
        """测试全部按时的情况"""
        results = [
            NodeStatusResult("P001", "CP-001", "N01", "on_time", 0, 0, 0, 1, 0),
            NodeStatusResult("P001", "CP-001", "N02", "on_time", 1, 1, 0, 2, 0),
        ]

        stats = compute_execution_stats(results)

        assert stats["total"] == 2
        assert stats["on_time"] == 2
        assert stats["completion_rate"] == 100.0
        assert stats["deviation_rate"] == 0.0

    def test_all_deviation(self):
        """测试全部偏离的情况"""
        results = [
            NodeStatusResult("P001", "CP-001", "N01", "early_deviation", -1, 0, -1, 1, -5),
            NodeStatusResult("P001", "CP-001", "N02", "late_deviation", 5, 1, 1, 3, -10),
        ]

        stats = compute_execution_stats(results)

        assert stats["total"] == 2
        assert stats["early_deviation"] == 1
        assert stats["late_deviation"] == 1
        assert stats["completion_rate"] == 100.0
        assert stats["deviation_rate"] == 100.0


class TestNodeStatusResult:
    """节点状态结果测试"""

    def test_to_dict(self):
        """测试转换为字典"""
        result = NodeStatusResult(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N01",
            status="on_time",
            executed_day=0,
            expected_day=0,
            window_start=0,
            window_end=1,
            penalty=0,
            deviation_reason=None
        )

        d = result.to_dict()

        assert d["patient_id"] == "P001"
        assert d["pathway_id"] == "CP-001"
        assert d["node_id"] == "CP001-N01"
        assert d["status"] == "on_time"
        assert d["executed_day"] == 0
        assert d["penalty"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])