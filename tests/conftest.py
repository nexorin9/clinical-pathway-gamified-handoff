"""
pytest 配置文件和共享 fixtures
"""
import pytest
from pathlib import Path
from datetime import datetime, timedelta
import sys
import os

# 确保项目根目录在 Python 路径中
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from data.pathway_schema import Pathway, PathwayNode, NodeTimeWindow, DeviationRule
from data.execution_schema import NodeExecution, ExecutionStatus
from engine.node_status_engine import NodeStatusEngine
from engine.checkpoint_engine import CheckpointEngine
from engine.multi_role_filter import MultiRoleFilter, RoleType
from data.pathway_loader import PathwayLoader


# 测试数据路径
TEST_DATA_DIR = Path(__file__).parent.parent / "data"
SAMPLE_PATHWAYS = TEST_DATA_DIR / "sample_pathways.yaml"
SAMPLE_EXECUTIONS = TEST_DATA_DIR / "sample_executions.csv"


@pytest.fixture
def sample_pathways():
    """样本临床路径数据"""
    return [
        Pathway(
            pathway_id="CP-001",
            name="社区获得性肺炎（CAP）临床路径",
            disease="社区获得性肺炎",
            disease_code="J18.901",
            version="1.0",
            nodes=[
                PathwayNode(
                    node_id="CP001-N01",
                    name="入院评估",
                    node_type="admission",
                    department="呼吸内科",
                    responsible_doctor="张三",
                    time_window=NodeTimeWindow(earliest_offset=0, latest_offset=1, target_offset=0),
                    deviation_rule=DeviationRule(
                        early_deviation_penalty=-5,
                        late_deviation_penalty=-10,
                        missed_penalty=-20,
                        early_tolerance_days=1
                    ),
                    prerequisites=[],
                    key_indicators=["生命体征", "血常规", "胸片"],
                    description="完成入院评估，明确诊断"
                ),
                PathwayNode(
                    node_id="CP001-N02",
                    name="病原学检查",
                    node_type="diagnosis",
                    department="呼吸内科",
                    responsible_doctor="张三",
                    time_window=NodeTimeWindow(earliest_offset=0, latest_offset=2, target_offset=1),
                    deviation_rule=DeviationRule(),
                    prerequisites=["CP001-N01"],
                    key_indicators=["痰培养", "血培养"],
                    description="完成病原学检查"
                ),
                PathwayNode(
                    node_id="CP001-N03",
                    name="抗感染治疗",
                    node_type="treatment",
                    department="呼吸内科",
                    responsible_doctor="李四",
                    time_window=NodeTimeWindow(earliest_offset=1, latest_offset=3, target_offset=1),
                    deviation_rule=DeviationRule(),
                    prerequisites=["CP001-N01"],
                    key_indicators=["抗生素方案", "体温"],
                    description="根据指南启动抗感染治疗"
                ),
                PathwayNode(
                    node_id="CP001-N04",
                    name="实验室复查",
                    node_type="monitoring",
                    department="呼吸内科",
                    responsible_doctor="李四",
                    time_window=NodeTimeWindow(earliest_offset=3, latest_offset=5, target_offset=4),
                    deviation_rule=DeviationRule(),
                    prerequisites=["CP001-N03"],
                    key_indicators=["血常规", "C反应蛋白"],
                    description="评估治疗效果"
                ),
                PathwayNode(
                    node_id="CP001-N05",
                    name="出院评估",
                    node_type="discharge",
                    department="呼吸内科",
                    responsible_doctor="张三",
                    time_window=NodeTimeWindow(earliest_offset=5, latest_offset=8, target_offset=6),
                    deviation_rule=DeviationRule(),
                    prerequisites=["CP001-N04"],
                    key_indicators=["症状改善", "体温正常"],
                    description="评估出院标准"
                ),
            ],
            description="社区获得性肺炎标准临床路径",
            applicable_departments=["呼吸内科", "感染科"],
            average_length_of_stay=7
        ),
        Pathway(
            pathway_id="CP-002",
            name="急性阑尾炎临床路径",
            disease="急性阑尾炎",
            disease_code="K35.900",
            version="1.0",
            nodes=[
                PathwayNode(
                    node_id="CP002-N01",
                    name="入院评估",
                    node_type="admission",
                    department="普外科",
                    responsible_doctor="王五",
                    time_window=NodeTimeWindow(earliest_offset=0, latest_offset=1, target_offset=0),
                    deviation_rule=DeviationRule(),
                    prerequisites=[],
                    key_indicators=["体格检查", "血常规"],
                    description="完成术前评估"
                ),
                PathwayNode(
                    node_id="CP002-N02",
                    name="手术",
                    node_type="treatment",
                    department="普外科",
                    responsible_doctor="王五",
                    time_window=NodeTimeWindow(earliest_offset=1, latest_offset=2, target_offset=1),
                    deviation_rule=DeviationRule(),
                    prerequisites=["CP002-N01"],
                    key_indicators=["手术完成"],
                    description="腹腔镜阑尾切除术"
                ),
                PathwayNode(
                    node_id="CP002-N03",
                    name="术后监测",
                    node_type="monitoring",
                    department="普外科",
                    responsible_doctor="赵六",
                    time_window=NodeTimeWindow(earliest_offset=1, latest_offset=3, target_offset=2),
                    deviation_rule=DeviationRule(),
                    prerequisites=["CP002-N02"],
                    key_indicators=["生命体征", "腹部体征"],
                    description="术后密切监测"
                ),
            ],
            description="急性阑尾炎腹腔镜手术临床路径",
            applicable_departments=["普外科"],
            average_length_of_stay=4
        ),
    ]


@pytest.fixture
def sample_executions():
    """样本执行记录数据"""
    base_date = datetime(2024, 3, 1)
    return [
        # P001 - 按时完成
        NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N01",
            execution_time=base_date,
            execution_result="completed",
            executor="张三",
            notes="正常完成"
        ),
        NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N02",
            execution_time=base_date + timedelta(days=1),
            execution_result="completed",
            executor="张三",
            notes="正常完成"
        ),
        NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N03",
            execution_time=base_date + timedelta(days=2),
            execution_result="completed",
            executor="李四",
            notes="正常完成"
        ),
        NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N04",
            execution_time=base_date + timedelta(days=4),
            execution_result="completed",
            executor="李四",
            notes="正常完成"
        ),
        NodeExecution(
            patient_id="P001",
            pathway_id="CP-001",
            node_id="CP001-N05",
            execution_time=base_date + timedelta(days=6),
            execution_result="completed",
            executor="张三",
            notes="正常完成"
        ),
        # P002 - 有偏离
        NodeExecution(
            patient_id="P002",
            pathway_id="CP-001",
            node_id="CP001-N01",
            execution_time=base_date + timedelta(days=1),
            execution_result="completed",
            executor="张三"
        ),
        NodeExecution(
            patient_id="P002",
            pathway_id="CP-001",
            node_id="CP001-N02",
            execution_time=base_date + timedelta(days=3),  # 超时
            execution_result="deviation_late",
            executor="张三",
            deviation_reason="超时2天"
        ),
        NodeExecution(
            patient_id="P002",
            pathway_id="CP-001",
            node_id="CP001-N03",
            execution_time=base_date + timedelta(days=4),
            execution_result="completed",
            executor="李四"
        ),
        # P003 - 部分未完成
        NodeExecution(
            patient_id="P003",
            pathway_id="CP-001",
            node_id="CP001-N01",
            execution_time=base_date,
            execution_result="completed",
            executor="张三"
        ),
        NodeExecution(
            patient_id="P003",
            pathway_id="CP-001",
            node_id="CP001-N02",
            execution_time=base_date + timedelta(days=1),
            execution_result="completed",
            executor="张三"
        ),
        # P004 - 普外科患者
        NodeExecution(
            patient_id="P004",
            pathway_id="CP-002",
            node_id="CP002-N01",
            execution_time=base_date,
            execution_result="completed",
            executor="王五"
        ),
        NodeExecution(
            patient_id="P004",
            pathway_id="CP-002",
            node_id="CP002-N02",
            execution_time=base_date + timedelta(days=1),
            execution_result="completed",
            executor="王五"
        ),
    ]


@pytest.fixture
def pathway_loader():
    """路径数据加载器 fixture"""
    loader = PathwayLoader(str(SAMPLE_PATHWAYS), str(SAMPLE_EXECUTIONS))
    pathways, executions = loader.load()
    return loader, pathways, executions


@pytest.fixture
def node_status_engine(sample_pathways):
    """节点状态引擎 fixture"""
    return NodeStatusEngine(sample_pathways)


@pytest.fixture
def checkpoint_engine(sample_pathways, sample_executions):
    """打卡引擎 fixture"""
    return CheckpointEngine(sample_pathways, sample_executions)


@pytest.fixture
def multi_role_filter():
    """多角色过滤器 fixture"""
    return MultiRoleFilter()


@pytest.fixture
def qc_role_filter():
    """质控办角色过滤器"""
    filter_obj = MultiRoleFilter()
    filter_obj.configure_role(RoleType.QC)
    return filter_obj


@pytest.fixture
def department_director_filter():
    """科室主任角色过滤器"""
    filter_obj = MultiRoleFilter()
    filter_obj.configure_role(
        RoleType.DEPARTMENT_DIRECTOR,
        allowed_departments=["呼吸内科", "普外科"]
    )
    return filter_obj


@pytest.fixture
def doctor_filter():
    """主管医生角色过滤器"""
    filter_obj = MultiRoleFilter()
    filter_obj.configure_role(
        RoleType.DOCTOR,
        allowed_doctors=["张三", "李四"]
    )
    return filter_obj


@pytest.fixture
def temp_csv_file(tmp_path):
    """临时 CSV 文件 fixture"""
    csv_file = tmp_path / "test_executions.csv"
    csv_content = """patient_id,pathway_id,node_id,execution_time,execution_result,executor,notes
P001,CP-001,CP001-N01,2024-03-01 00:00:00,completed,张三,正常完成
P001,CP-001,CP001-N02,2024-03-02 00:00:00,completed,张三,正常完成
P002,CP-001,CP001-N01,2024-03-01 00:00:00,completed,张三,正常完成
P002,CP-001,CP001-N02,2024-03-05 00:00:00,deviation_late,张三,超时
"""
    csv_file.write_text(csv_content, encoding="utf-8")
    return csv_file


@pytest.fixture
def temp_yaml_file(tmp_path):
    """临时 YAML 文件 fixture"""
    yaml_file = tmp_path / "test_pathways.yaml"
    yaml_content = """
pathways:
  - pathway_id: "TEST-001"
    name: "测试路径"
    disease: "测试病种"
    nodes:
      - node_id: "T-N01"
        name: "测试节点1"
        node_type: "treatment"
        department: "测试科室"
        time_window:
          earliest_offset: 0
          latest_offset: 2
          target_offset: 1
        deviation_rule:
          early_deviation_penalty: -5
          late_deviation_penalty: -10
          missed_penalty: -20
          early_tolerance_days: 1
"""
    yaml_file.write_text(yaml_content, encoding="utf-8")
    return yaml_file