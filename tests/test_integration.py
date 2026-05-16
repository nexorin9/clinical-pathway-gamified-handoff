"""
集成测试：端到端测试数据加载→规则引擎→打卡引擎→CLI输出的完整流程
"""
import pytest
from pathlib import Path
from datetime import datetime, timedelta
import sys
import os
import json

# 确保项目根目录在 Python 路径中
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from data.pathway_loader import PathwayLoader, load_pathways, load_executions
from data.pathway_schema import Pathway, PathwayNode, NodeTimeWindow, DeviationRule
from data.execution_schema import NodeExecution, ExecutionStatus
from engine.node_status_engine import NodeStatusEngine, compute_execution_stats
from engine.checkpoint_engine import CheckpointEngine, calculate_checkpoint_score, aggregate_team_score
from engine.multi_role_filter import MultiRoleFilter, RoleType


# 测试数据路径
TEST_DATA_DIR = project_root / "data"
TEST_DATASET_DIR = TEST_DATA_DIR / "test_dataset"


class TestEndToEndFlow:
    """端到端流程测试"""

    def test_load_pathways_yaml(self):
        """测试路径加载"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        pathways, warnings = load_pathways(str(yaml_path))

        assert len(pathways) >= 2, "应至少加载2条路径"
        assert any(p.pathway_id == "CP-001" for p in pathways), "应包含 CAP 路径"
        assert any(p.pathway_id == "CP-002" for p in pathways), "应包含阑尾炎路径"

        # 验证路径节点
        cap_path = next(p for p in pathways if p.pathway_id == "CP-001")
        assert len(cap_path.nodes) >= 5, "CAP 路径应至少包含5个节点"
        node_ids = {n.node_id for n in cap_path.nodes}
        assert "CP001-N01" in node_ids, "应包含入院评估节点"

    def test_load_executions_csv(self):
        """测试执行记录加载"""
        csv_path = TEST_DATA_DIR / "sample_executions.csv"
        executions, warnings = load_executions(str(csv_path))

        assert len(executions) > 0, "应加载执行记录"
        # 验证执行记录字段
        first = executions[0]
        assert hasattr(first, 'patient_id')
        assert hasattr(first, 'pathway_id')
        assert hasattr(first, 'node_id')
        assert hasattr(first, 'execution_time')
        assert hasattr(first, 'execution_result')

    def test_pathway_loader_class(self):
        """测试 PathwayLoader 类"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        assert len(pathways) >= 2
        assert len(executions) > 0
        assert len(loader.warnings) >= 0  # 可能没有警告

        # 测试查询方法
        cap_path = loader.get_pathway("CP-001")
        assert cap_path is not None
        assert cap_path.pathway_id == "CP-001"

        p001_executions = loader.get_executions_by_patient("P001")
        assert len(p001_executions) > 0

    def test_node_status_engine(self):
        """测试节点状态规则引擎"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)

        # 测试评估单个节点 - 按时完成
        patient_id = "P001"
        pathway_id = "CP-001"
        node_id = "CP001-N01"

        # 找到执行记录
        exec_record = next(
            (e for e in executions
             if e.patient_id == patient_id and e.pathway_id == pathway_id and e.node_id == node_id),
            None
        )
        admission_date = next(
            (e.execution_time for e in executions if e.patient_id == patient_id),
            None
        )

        result = engine.evaluate_node_status(
            patient_id, pathway_id, node_id, exec_record, admission_date
        )

        assert result.patient_id == patient_id
        assert result.pathway_id == pathway_id
        assert result.node_id == node_id
        assert result.status in ["on_time", "early_deviation", "late_deviation", "not_started", "missed"]

    def test_evaluate_patient_pathway(self):
        """测试评估患者路径所有节点"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)

        results = engine.evaluate_patient_pathway("P001", "CP-001", executions)

        assert len(results) >= 5, "P001 在 CP-001 路径上应至少有5个节点的状态"
        status_counts = {"on_time": 0, "early_deviation": 0, "late_deviation": 0, "not_started": 0, "missed": 0}
        for r in results:
            if r.status in status_counts:
                status_counts[r.status] += 1

        # P001 应该是全部完成状态
        assert status_counts["on_time"] >= 4, "P001 应该有多个按时完成节点"

    def test_evaluate_all_executions(self):
        """测试评估所有执行记录"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)
        all_results = engine.evaluate_all_executions(executions)

        assert len(all_results) > 0, "应有评估结果"
        # 验证结果结构
        for result in all_results[:5]:
            assert hasattr(result, 'patient_id')
            assert hasattr(result, 'pathway_id')
            assert hasattr(result, 'node_id')
            assert hasattr(result, 'status')

    def test_checkpoint_engine(self):
        """测试打卡引擎"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = CheckpointEngine(pathways, executions)

        # 测试获取关卡结果
        checkpoint_results = engine.get_checkpoint_results()
        assert len(checkpoint_results) > 0

        # 测试计算完成率
        completion_rate = engine.get_completion_rate()
        assert 0 <= completion_rate <= 100

        # 测试计算偏离率
        deviation_rate = engine.get_deviation_rate()
        assert 0 <= deviation_rate <= 100

    def test_compute_team_scores(self):
        """测试战队得分计算"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = CheckpointEngine(pathways, executions)

        # 计算战队得分
        team_scores = engine.compute_team_scores()
        assert len(team_scores) > 0

        # 验证战队得分结构
        for team_score in team_scores:
            assert hasattr(team_score, 'team_id')
            assert hasattr(team_score, 'team_type')
            assert hasattr(team_score, 'total_score')
            assert hasattr(team_score, 'completion_rate')

    def test_multi_role_filter(self):
        """测试多角色数据过滤"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)
        all_results = engine.evaluate_all_executions(executions)

        # 创建过滤器并设置路径
        qc_filter = MultiRoleFilter()
        qc_filter.set_pathways(pathways)

        # 测试质控办角色 - 可看全部
        # filter_status_results 需要传入 role_type 作为参数
        qc_results = qc_filter.filter_status_results(all_results, RoleType.QC)
        assert len(qc_results) == len(all_results), "质控办应看到全部结果"

        # 测试科室主任角色
        dept_filter = MultiRoleFilter()
        dept_filter.set_pathways(pathways)
        dept_filter.configure_role(
            RoleType.DEPARTMENT_DIRECTOR,
            department="呼吸内科"
        )
        dept_results = dept_filter.filter_status_results(all_results, RoleType.DEPARTMENT_DIRECTOR)
        # 应该只看到呼吸内科的数据（可能少于全部）
        assert len(dept_results) <= len(all_results)

    def test_aggregate_team_score(self):
        """测试战队得分汇总排序"""
        from engine.checkpoint_engine import TeamScore

        team_scores = [
            TeamScore(team_id="dept_呼吸内科", team_name="呼吸内科", team_type="department", total_score=85,
                     completion_rate=0.8, deviation_rate=0.1, on_time_count=40,
                     early_deviation_count=5, late_deviation_count=3, not_started_count=2,
                     missed_count=0),
            TeamScore(team_id="dept_普外科", team_name="普外科", team_type="department", total_score=92,
                     completion_rate=0.9, deviation_rate=0.05, on_time_count=45,
                     early_deviation_count=2, late_deviation_count=2, not_started_count=1,
                     missed_count=0),
            TeamScore(team_id="dept_心内科", team_name="心内科", team_type="department", total_score=78,
                     completion_rate=0.75, deviation_rate=0.15, on_time_count=35,
                     early_deviation_count=5, late_deviation_count=5, not_started_count=3,
                     missed_count=2),
        ]

        result = aggregate_team_score(team_scores)
        sorted_list = result["rankings"]
        assert len(sorted_list) == 3
        assert sorted_list[0]["team_id"] == "dept_普外科", "最高分应该在第一位"
        assert sorted_list[1]["team_id"] == "dept_呼吸内科"
        assert sorted_list[2]["team_id"] == "dept_心内科"

    def test_calculate_checkpoint_score(self):
        """测试单个关卡得分计算"""
        from engine.node_status_engine import NodeStatusResult

        # 测试各种状态的得分计算
        on_time_result = NodeStatusResult("P001", "CP-001", "N01", "on_time", penalty=0)
        on_time_score = calculate_checkpoint_score(on_time_result)
        assert on_time_score == 100

        early_deviation_result = NodeStatusResult("P001", "CP-001", "N02", "early_deviation", penalty=-5)
        early_deviation_score = calculate_checkpoint_score(early_deviation_result)
        assert early_deviation_score == 95  # 100 + (-5) = 95

        late_deviation_result = NodeStatusResult("P001", "CP-001", "N03", "late_deviation", penalty=-10)
        late_deviation_score = calculate_checkpoint_score(late_deviation_result)
        assert late_deviation_score == 90  # 100 + (-10) = 90

        not_started_result = NodeStatusResult("P001", "CP-001", "N04", "not_started", penalty=-20)
        not_started_score = calculate_checkpoint_score(not_started_result)
        assert not_started_score == 0  # not_started returns 0

        missed_result = NodeStatusResult("P001", "CP-001", "N05", "missed", penalty=-20)
        missed_score = calculate_checkpoint_score(missed_result)
        assert missed_score == 0  # missed returns 0

    def test_compute_execution_stats(self):
        """测试统计计算"""
        from engine.node_status_engine import NodeStatusResult

        status_results = [
            NodeStatusResult("P001", "CP-001", "N01", "on_time", executed_day=0, penalty=0),
            NodeStatusResult("P001", "CP-001", "N02", "on_time", executed_day=1, penalty=0),
            NodeStatusResult("P001", "CP-001", "N03", "late_deviation", executed_day=5, penalty=-10),
            NodeStatusResult("P001", "CP-001", "N04", "on_time", executed_day=4, penalty=0),
            NodeStatusResult("P001", "CP-001", "N05", "not_started", penalty=-20),
        ]

        stats = compute_execution_stats(status_results)

        assert stats["total"] == 5
        assert stats["on_time"] == 3
        assert stats["late_deviation"] == 1
        assert stats["not_started"] == 1
        assert stats["completion_rate"] == 80.0  # 4/5 完成
        assert stats["deviation_rate"] == 20.0  # 1/5 偏离
        assert stats["total_penalty"] == -30  # -10 + -20


class TestExceptionHandling:
    """异常输入处理测试"""

    def test_invalid_pathway_id(self):
        """测试无效的路径ID"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)

        # 测试不存在的路径
        with pytest.raises(ValueError, match="路径 XXX-999 不存在"):
            engine.evaluate_node_status(
                "P001", "XXX-999", "N01", None, datetime.now()
            )

    def test_invalid_node_id(self):
        """测试无效的节点ID"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)

        # 测试不存在的节点
        with pytest.raises(ValueError, match="节点 XXX-N99 不存在于路径"):
            engine.evaluate_node_status(
                "P001", "CP-001", "XXX-N99", None, datetime.now()
            )

    def test_empty_executions(self):
        """测试空执行记录列表"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"

        pathways, _ = load_pathways(str(yaml_path))
        engine = NodeStatusEngine(pathways)

        results = engine.evaluate_all_executions([])
        assert len(results) == 0, "空执行记录应返回空结果"

    def test_missing_yaml_file(self):
        """测试缺失的YAML文件"""
        with pytest.raises(Exception):  # PathwayLoadError
            load_pathways("/nonexistent/path.yaml")

    def test_missing_csv_file(self):
        """测试缺失的CSV文件"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        # load_pathways 不会抛错，但 PathwayLoader.load() 会
        loader = PathwayLoader(str(yaml_path), "/nonexistent/executions.csv")

        with pytest.raises(Exception):  # ExecutionLoadError
            loader.load()


class TestDataIntegrity:
    """数据完整性测试"""

    def test_pathway_node_prerequisites(self):
        """测试路径节点的前置依赖"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        for pathway in pathways:
            node_ids = {n.node_id for n in pathway.nodes}
            for node in pathway.nodes:
                for prereq in node.prerequisites:
                    assert prereq in node_ids, f"节点 {node.node_id} 的前置节点 {prereq} 不存在"

    def test_execution_result_enum(self):
        """测试执行结果枚举值"""
        valid_results = {"completed", "deviation_early", "deviation_late", "not_started", "missed"}

        csv_path = TEST_DATA_DIR / "sample_executions.csv"
        executions, _ = load_executions(str(csv_path))

        for exec in executions:
            assert exec.execution_result in valid_results, \
                f"执行结果 {exec.execution_result} 不是有效枚举值"

    def test_time_window_consistency(self):
        """测试时间窗口一致性"""
        yaml_path = TEST_DATA_DIR / "sample_pathways.yaml"
        csv_path = TEST_DATA_DIR / "sample_executions.csv"

        loader = PathwayLoader(str(yaml_path), str(csv_path))
        pathways, executions = loader.load()

        engine = NodeStatusEngine(pathways)
        all_results = engine.evaluate_all_executions(executions)

        for result in all_results:
            if result.window_start is not None and result.window_end is not None:
                assert result.window_start <= result.window_end, \
                    f"节点 {result.node_id} 时间窗口不一致: start={result.window_start} > end={result.window_end}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])