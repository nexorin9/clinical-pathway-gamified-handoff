"""
打卡引擎与评分系统测试
"""
import pytest
from datetime import datetime, timedelta

from data.pathway_schema import Pathway, PathwayNode, NodeTimeWindow, DeviationRule
from data.execution_schema import NodeExecution
from engine.checkpoint_engine import (
    CheckpointEngine, TeamScore, CheckpointResult,
    aggregate_team_score, calculate_checkpoint_score
)


@pytest.fixture
def sample_pathways():
    """创建样本临床路径"""
    pathways = [
        Pathway(
            pathway_id="P001",
            name="社区获得性肺炎临床路径",
            disease="社区获得性肺炎",
            disease_code="J18.9",
            version="1.0",
            nodes=[
                PathwayNode(
                    node_id="N001",
                    name="入院",
                    node_type="admission",
                    department="呼吸内科",
                    responsible_doctor="张医生",
                    time_window=NodeTimeWindow(earliest_offset=0, latest_offset=0, target_offset=0),
                    deviation_rule=DeviationRule()
                ),
                PathwayNode(
                    node_id="N002",
                    name="常规检查",
                    node_type="diagnosis",
                    department="呼吸内科",
                    responsible_doctor="张医生",
                    time_window=NodeTimeWindow(earliest_offset=1, latest_offset=2, target_offset=1),
                    deviation_rule=DeviationRule()
                ),
                PathwayNode(
                    node_id="N003",
                    name="抗感染治疗",
                    node_type="treatment",
                    department="呼吸内科",
                    responsible_doctor="张医生",
                    time_window=NodeTimeWindow(earliest_offset=2, latest_offset=4, target_offset=3),
                    deviation_rule=DeviationRule()
                ),
            ]
        )
    ]
    return pathways


@pytest.fixture
def sample_executions():
    """创建样本执行记录"""
    base_time = datetime(2026, 5, 1)
    executions = [
        # 患者1：按时完成
        NodeExecution(
            patient_id="P1001",
            pathway_id="P001",
            node_id="N001",
            execution_time=base_time,
            execution_result="completed",
            executor="张医生"
        ),
        NodeExecution(
            patient_id="P1001",
            pathway_id="P001",
            node_id="N002",
            execution_time=base_time + timedelta(days=1),
            execution_result="completed",
            executor="张医生"
        ),
        NodeExecution(
            patient_id="P1001",
            pathway_id="P001",
            node_id="N003",
            execution_time=base_time + timedelta(days=3),
            execution_result="completed",
            executor="张医生"
        ),
        # 患者2：超时偏离
        NodeExecution(
            patient_id="P1002",
            pathway_id="P001",
            node_id="N001",
            execution_time=base_time,
            execution_result="completed",
            executor="张医生"
        ),
        NodeExecution(
            patient_id="P1002",
            pathway_id="P001",
            node_id="N002",
            execution_time=base_time + timedelta(days=3),  # 应该第1-2天完成
            execution_result="deviation_late",
            executor="张医生"
        ),
    ]
    return executions


class TestCheckpointEngine:
    """测试打卡引擎"""

    def test_init(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        assert engine is not None
        assert len(engine.pathways) == 1
        assert len(engine.executions) == 5

    def test_get_checkpoint_results(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        results = engine.get_checkpoint_results()
        # 2个患者 × 3个节点 = 6个关卡结果
        assert len(results) == 6

    def test_get_completion_rate(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        rate = engine.get_completion_rate()
        # 2个患者 × 3个节点 = 6总节点
        # P1001: 3个节点都完成 (3 on_time)
        # P1002: N001(on_time), N002(late_deviation), N003(not_started) - 5/6完成
        assert rate == 5.0 / 6.0

    def test_get_deviation_rate(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        rate = engine.get_deviation_rate()
        # 6个节点中1个late_deviation
        assert rate == 1.0 / 6.0

    def test_compute_team_scores(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        teams = engine.compute_team_scores()
        # 应该有：呼吸内科战队、张医生战队、质控办战队
        assert len(teams) >= 3

        # 找呼吸内科战队
        dept_team = next((t for t in teams if t.team_type == "department" and t.team_name == "呼吸内科"), None)
        assert dept_team is not None

        # 找医生战队
        doctor_team = next((t for t in teams if t.team_type == "doctor"), None)
        assert doctor_team is not None

        # 找质控办战队
        qc_team = next((t for t in teams if t.team_type == "qc"), None)
        assert qc_team is not None

    def test_pathway_checkpoint_summary(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        summary = engine.get_pathway_checkpoint_summary("P001")
        assert summary["pathway_id"] == "P001"
        assert "stats" in summary

    def test_department_checkpoint_summary(self, sample_pathways, sample_executions):
        engine = CheckpointEngine(sample_pathways, sample_executions)
        summary = engine.get_department_checkpoint_summary("呼吸内科")
        assert summary["department"] == "呼吸内科"
        assert "stats" in summary


class TestCalculateCheckpointScore:
    """测试关卡得分计算"""

    def test_on_time_score(self):
        from engine.node_status_engine import NodeStatusResult
        result = NodeStatusResult(
            patient_id="P001",
            pathway_id="P001",
            node_id="N001",
            status="on_time",
            penalty=0
        )
        score = calculate_checkpoint_score(result)
        assert score == 100

    def test_early_deviation_score(self):
        from engine.node_status_engine import NodeStatusResult
        result = NodeStatusResult(
            patient_id="P001",
            pathway_id="P001",
            node_id="N001",
            status="early_deviation",
            penalty=-5
        )
        score = calculate_checkpoint_score(result)
        assert score == 95

    def test_late_deviation_score(self):
        from engine.node_status_engine import NodeStatusResult
        result = NodeStatusResult(
            patient_id="P001",
            pathway_id="P001",
            node_id="N001",
            status="late_deviation",
            penalty=-10
        )
        score = calculate_checkpoint_score(result)
        assert score == 90

    def test_not_started_score(self):
        from engine.node_status_engine import NodeStatusResult
        result = NodeStatusResult(
            patient_id="P001",
            pathway_id="P001",
            node_id="N001",
            status="not_started",
            penalty=-20
        )
        score = calculate_checkpoint_score(result)
        assert score == 0


class TestAggregateTeamScore:
    """测试战队得分汇总"""

    def test_aggregate_team_score(self):
        teams = [
            TeamScore(team_id="dept_1", team_name="科室A", team_type="department", total_score=80),
            TeamScore(team_id="dept_2", team_name="科室B", team_type="department", total_score=95),
            TeamScore(team_id="dept_3", team_name="科室C", team_type="department", total_score=70),
        ]
        result = aggregate_team_score(teams)
        assert result["total_teams"] == 3
        assert len(result["rankings"]) == 3
        # 按总分降序排列
        assert result["rankings"][0]["team_name"] == "科室B"
        assert result["rankings"][0]["total_score"] == 95
        assert result["top_team"]["team_name"] == "科室B"