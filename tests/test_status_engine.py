"""
节点状态规则引擎测试
"""
import pytest
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.node_status_engine import NodeStatusEngine, NodeStatusResult, compute_execution_stats
from data.pathway_schema import Pathway, PathwayNode, NodeTimeWindow, DeviationRule
from data.execution_schema import NodeExecution


def create_test_pathway() -> Pathway:
    """创建测试用临床路径"""
    nodes = [
        PathwayNode(
            node_id="N01",
            name="入院评估",
            node_type="admission",
            department="呼吸内科",
            time_window=NodeTimeWindow(earliest_offset=0, latest_offset=1, target_offset=0),
            deviation_rule=DeviationRule()
        ),
        PathwayNode(
            node_id="N02",
            name="病原学检查",
            node_type="diagnosis",
            department="呼吸内科",
            time_window=NodeTimeWindow(earliest_offset=0, latest_offset=2, target_offset=1),
            deviation_rule=DeviationRule(early_deviation_penalty=-5, late_deviation_penalty=-10, missed_penalty=-20)
        ),
        PathwayNode(
            node_id="N03",
            name="抗感染治疗",
            node_type="treatment",
            department="呼吸内科",
            time_window=NodeTimeWindow(earliest_offset=1, latest_offset=3, target_offset=1),
            deviation_rule=DeviationRule()
        ),
    ]
    return Pathway(
        pathway_id="CP-TEST",
        name="测试路径",
        disease="测试病种",
        nodes=nodes
    )


class TestNodeStatusEngine:
    """节点状态引擎测试"""

    def test_on_time_status(self):
        """测试按时完成状态"""
        pathway = create_test_pathway()
        engine = NodeStatusEngine([pathway])

        admission = datetime(2024, 1, 1)
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-TEST",
            node_id="N01",
            execution_time=datetime(2024, 1, 1),
            execution_result="completed"
        )

        result = engine.evaluate_node_status("P001", "CP-TEST", "N01", execution, admission)

        assert result.status == "on_time"
        assert result.executed_day == 0
        assert result.penalty == 0

    def test_late_deviation_status(self):
        """测试超时偏离状态"""
        pathway = create_test_pathway()
        engine = NodeStatusEngine([pathway])

        admission = datetime(2024, 1, 1)
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-TEST",
            node_id="N02",
            execution_time=datetime(2024, 1, 5),
            execution_result="deviation_late"
        )

        result = engine.evaluate_node_status("P001", "CP-TEST", "N02", execution, admission)

        assert result.status == "late_deviation"
        assert result.executed_day == 4
        assert result.penalty == -10
        assert "超时" in result.deviation_reason

    def test_early_deviation_status(self):
        """测试提前偏离状态"""
        pathway = create_test_pathway()
        engine = NodeStatusEngine([pathway])

        admission = datetime(2024, 1, 1)
        execution = NodeExecution(
            patient_id="P001",
            pathway_id="CP-TEST",
            node_id="N02",
            execution_time=datetime(2024, 1, 1),
            execution_result="deviation_early"
        )

        result = engine.evaluate_node_status("P001", "CP-TEST", "N02", execution, admission)

        assert result.status == "on_time"

        execution_early = NodeExecution(
            patient_id="P001",
            pathway_id="CP-TEST",
            node_id="N02",
            execution_time=datetime(2023, 12, 30),
            execution_result="deviation_early"
        )
        result2 = engine.evaluate_node_status("P001", "CP-TEST", "N02", execution_early, admission)
        assert result2.status == "early_deviation"

    def test_not_started_status(self):
        """测试未开始状态"""
        pathway = create_test_pathway()
        engine = NodeStatusEngine([pathway])

        admission = datetime(2024, 1, 1)

        result = engine.evaluate_node_status("P001", "CP-TEST", "N03", None, admission)

        assert result.status == "not_started"
        assert result.penalty == -20

    def test_evaluate_patient_pathway(self):
        """测试评估患者路径所有节点"""
        pathway = create_test_pathway()
        engine = NodeStatusEngine([pathway])

        admission = datetime(2024, 1, 1)
        executions = [
            NodeExecution(patient_id="P001", pathway_id="CP-TEST", node_id="N01",
                         execution_time=datetime(2024, 1, 1), execution_result="completed"),
            NodeExecution(patient_id="P001", pathway_id="CP-TEST", node_id="N02",
                         execution_time=datetime(2024, 1, 3), execution_result="completed"),
        ]

        results = engine.evaluate_patient_pathway("P001", "CP-TEST", executions, admission)

        assert len(results) == 3
        status_map = {r.node_id: r.status for r in results}
        assert status_map["N01"] == "on_time"
        assert status_map["N02"] == "on_time"
        assert status_map["N03"] == "not_started"


class TestComputeStats:
    """统计计算测试"""

    def test_compute_execution_stats(self):
        """测试统计计算"""
        results = [
            NodeStatusResult("P001", "CP-TEST", "N01", "on_time", 0, 0, 0, 1, 0),
            NodeStatusResult("P001", "CP-TEST", "N02", "on_time", 1, 1, 0, 2, 0),
            NodeStatusResult("P001", "CP-TEST", "N03", "late_deviation", 4, 1, 1, 3, -10),
            NodeStatusResult("P001", "CP-TEST", "N04", "not_started", None, None, None, None, 0),
        ]

        stats = compute_execution_stats(results)

        assert stats["total"] == 4
        assert stats["on_time"] == 2
        assert stats["late_deviation"] == 1
        assert stats["not_started"] == 1
        assert stats["completion_rate"] == 75.0
        assert stats["deviation_rate"] == 25.0
        assert stats["total_penalty"] == -10

    def test_empty_results(self):
        """测试空结果"""
        stats = compute_execution_stats([])
        assert stats["total"] == 0
        assert stats["completion_rate"] == 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])