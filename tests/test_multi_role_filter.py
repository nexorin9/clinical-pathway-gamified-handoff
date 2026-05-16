"""
多角色过滤层单元测试
"""
import pytest
from datetime import datetime

from engine.multi_role_filter import (
    MultiRoleFilter, RoleType, RolePermission, FilterCriteria,
    create_filter_for_role
)
from data.pathway_schema import Pathway, PathwayNode, NodeTimeWindow, DeviationRule
from data.execution_schema import NodeExecution
from engine.node_status_engine import NodeStatusResult


@pytest.fixture
def sample_pathways():
    """创建样本路径数据"""
    nodes = [
        PathwayNode(
            node_id="node1",
            name="入院检查",
            node_type="diagnosis",
            department="内科",
            responsible_doctor="张医生",
            time_window=NodeTimeWindow(earliest_offset=0, latest_offset=1, target_offset=0),
            deviation_rule=DeviationRule()
        ),
        PathwayNode(
            node_id="node2",
            name="用药治疗",
            node_type="treatment",
            department="内科",
            responsible_doctor="张医生",
            time_window=NodeTimeWindow(earliest_offset=2, latest_offset=4, target_offset=3),
            deviation_rule=DeviationRule()
        ),
        PathwayNode(
            node_id="node3",
            name="手术",
            node_type="surgery",
            department="外科",
            responsible_doctor="李医生",
            time_window=NodeTimeWindow(earliest_offset=5, latest_offset=7, target_offset=6),
            deviation_rule=DeviationRule()
        ),
    ]
    pathway = Pathway(
        pathway_id="pathway1",
        name="阑尾炎临床路径",
        disease="阑尾炎",
        disease_code="K35",
        nodes=nodes
    )
    return [pathway]


@pytest.fixture
def sample_status_results():
    """创建样本状态结果"""
    return [
        NodeStatusResult(
            patient_id="P001",
            pathway_id="pathway1",
            node_id="node1",
            status="on_time",
            executed_day=0,
            expected_day=0,
            window_start=0,
            window_end=1,
            penalty=0
        ),
        NodeStatusResult(
            patient_id="P001",
            pathway_id="pathway1",
            node_id="node2",
            status="late_deviation",
            executed_day=5,
            expected_day=3,
            window_start=2,
            window_end=4,
            penalty=-10
        ),
        NodeStatusResult(
            patient_id="P002",
            pathway_id="pathway1",
            node_id="node3",
            status="on_time",
            executed_day=6,
            expected_day=6,
            window_start=5,
            window_end=7,
            penalty=0
        ),
    ]


@pytest.fixture
def sample_executions():
    """创建样本执行记录"""
    return [
        NodeExecution(
            patient_id="P001",
            pathway_id="pathway1",
            node_id="node1",
            execution_time=datetime(2024, 1, 1, 9, 0, 0),
            execution_result="completed",
            executor="张医生"
        ),
        NodeExecution(
            patient_id="P001",
            pathway_id="pathway1",
            node_id="node2",
            execution_time=datetime(2024, 1, 6, 9, 0, 0),
            execution_result="completed",
            executor="张医生"
        ),
        NodeExecution(
            patient_id="P002",
            pathway_id="pathway1",
            node_id="node3",
            execution_time=datetime(2024, 1, 8, 9, 0, 0),
            execution_result="completed",
            executor="李医生"
        ),
    ]


class TestRoleType:
    """角色类型枚举测试"""

    def test_role_types_exist(self):
        assert RoleType.QC.value == "qc"
        assert RoleType.DEPARTMENT_DIRECTOR.value == "director"
        assert RoleType.DOCTOR.value == "doctor"


class TestRolePermission:
    """角色权限测试"""

    def test_qc_can_view_all(self):
        permission = RolePermission(
            role_type=RoleType.QC,
            role_name="质控办",
            can_view_all=True
        )
        assert permission.can_view_all is True
        assert permission.can_access_department("内科") is True
        assert permission.can_access_doctor("张医生") is True

    def test_department_restricted(self):
        permission = RolePermission(
            role_type=RoleType.DEPARTMENT_DIRECTOR,
            role_name="科室主任",
            can_view_all=False,
            allowed_departments={"内科"}
        )
        assert permission.can_view_all is False
        assert permission.can_access_department("内科") is True
        assert permission.can_access_department("外科") is False

    def test_doctor_restricted(self):
        permission = RolePermission(
            role_type=RoleType.DOCTOR,
            role_name="主管医生",
            can_view_all=False,
            allowed_doctors={"张医生"}
        )
        assert permission.can_view_all is False
        assert permission.can_access_doctor("张医生") is True
        assert permission.can_access_doctor("李医生") is False


class TestMultiRoleFilter:
    """多角色过滤器测试"""

    def test_qc_filter_sees_all(self, sample_pathways, sample_status_results):
        """质控办可以看到所有数据"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)

        # 质控办不需要额外配置
        results = filter_instance.filter_status_results(
            sample_status_results,
            RoleType.QC
        )
        assert len(results) == 3

    def test_department_director_filter(self, sample_pathways, sample_status_results):
        """科室主任只能看到本科室数据"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)
        filter_instance.configure_role(RoleType.DEPARTMENT_DIRECTOR, department="内科")

        results = filter_instance.filter_status_results(
            sample_status_results,
            RoleType.DEPARTMENT_DIRECTOR
        )
        # node1和node2属于内科，node3属于外科
        assert len(results) == 2
        for r in results:
            pathway = sample_pathways[0]
            node = pathway.get_node(r.node_id)
            assert node.department == "内科"

    def test_doctor_filter(self, sample_pathways, sample_status_results):
        """主管医生只能看到本人数据"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)
        filter_instance.configure_role(RoleType.DOCTOR, doctor="张医生")

        results = filter_instance.filter_status_results(
            sample_status_results,
            RoleType.DOCTOR
        )
        # 张医生负责node1和node2
        assert len(results) == 2
        for r in results:
            pathway = sample_pathways[0]
            node = pathway.get_node(r.node_id)
            assert node.responsible_doctor == "张医生"

    def test_filter_with_criteria(self, sample_pathways, sample_status_results):
        """测试带额外过滤条件"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)

        criteria = FilterCriteria(patient_id="P001")
        results = filter_instance.filter_status_results(
            sample_status_results,
            RoleType.QC,
            criteria
        )
        assert len(results) == 2

    def test_filter_by_status(self, sample_pathways, sample_status_results):
        """测试按状态过滤"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)

        criteria = FilterCriteria(status="on_time")
        results = filter_instance.filter_status_results(
            sample_status_results,
            RoleType.QC,
            criteria
        )
        assert len(results) == 2
        for r in results:
            assert r.status == "on_time"

    def test_execution_filter_qc(self, sample_pathways, sample_executions):
        """质控办可以看所有执行记录"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)

        results = filter_instance.filter_executions(
            sample_executions,
            RoleType.QC
        )
        assert len(results) == 3

    def test_execution_filter_doctor(self, sample_pathways, sample_executions):
        """医生只能看自己的执行记录"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)
        filter_instance.configure_role(RoleType.DOCTOR, doctor="张医生")

        results = filter_instance.filter_executions(
            sample_executions,
            RoleType.DOCTOR
        )
        # 张医生执行的记录
        assert len(results) == 2

    def test_get_accessible_departments_qc(self, sample_pathways):
        """质控办可访问所有科室"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)

        depts = filter_instance.get_accessible_departments(RoleType.QC)
        assert "内科" in depts
        assert "外科" in depts

    def test_get_accessible_departments_director(self, sample_pathways):
        """科室主任只能访问指定科室"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)
        filter_instance.configure_role(RoleType.DEPARTMENT_DIRECTOR, department="外科")

        depts = filter_instance.get_accessible_departments(RoleType.DEPARTMENT_DIRECTOR)
        assert depts == ["外科"]

    def test_get_accessible_doctors(self, sample_pathways):
        """测试获取可访问的医生列表"""
        filter_instance = MultiRoleFilter()
        filter_instance.set_pathways(sample_pathways)

        # 质控办可以看到所有医生
        doctors = filter_instance.get_accessible_doctors(RoleType.QC)
        assert "张医生" in doctors
        assert "李医生" in doctors


class TestCreateFilterForRole:
    """工厂函数测试"""

    def test_create_qc_filter(self, sample_pathways):
        """创建质控办过滤器"""
        filter_instance = create_filter_for_role(
            RoleType.QC,
            sample_pathways
        )
        assert filter_instance is not None
        results = filter_instance.filter_status_results(
            [], RoleType.QC
        )
        assert results == []

    def test_create_director_filter(self, sample_pathways):
        """创建科室主任过滤器"""
        filter_instance = create_filter_for_role(
            RoleType.DEPARTMENT_DIRECTOR,
            sample_pathways,
            department="内科"
        )
        assert filter_instance is not None

    def test_create_doctor_filter(self, sample_pathways):
        """创建主管医生过滤器"""
        filter_instance = create_filter_for_role(
            RoleType.DOCTOR,
            sample_pathways,
            doctor="张医生"
        )
        assert filter_instance is not None