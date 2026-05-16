"""
多角色数据过滤层
根据角色（主管医生/科室主任/质控办）过滤数据范围
质控办可看全部，科室主任只看本科室，医生只看本人
"""

from typing import List, Dict, Optional, Any, Set
from dataclasses import dataclass, field
from enum import Enum
from copy import deepcopy

from data.pathway_schema import Pathway, PathwayNode
from data.execution_schema import NodeExecution
from engine.node_status_engine import NodeStatusResult


class RoleType(Enum):
    """角色类型枚举"""

    QC = "qc"  # 质控办 - 可看全部
    DEPARTMENT_DIRECTOR = "director"  # 科室主任 - 只看本科室
    DOCTOR = "doctor"  # 主管医生 - 只看本人


@dataclass
class RolePermission:
    """角色权限定义"""

    role_type: RoleType
    role_name: str
    can_view_all: bool = False  # 是否可以查看所有数据
    allowed_departments: Set[str] = field(default_factory=set)  # 允许访问的科室
    allowed_doctors: Set[str] = field(default_factory=set)  # 允许访问的医生

    def can_access_department(self, department: str) -> bool:
        """检查是否可以访问某科室的数据"""
        if self.can_view_all:
            return True
        return department in self.allowed_departments

    def can_access_doctor(self, doctor: str) -> bool:
        """检查是否可以访问某医生的数据"""
        if self.can_view_all:
            return True
        return doctor in self.allowed_doctors


@dataclass
class FilterCriteria:
    """过滤条件"""

    department: Optional[str] = None  # 按科室过滤
    doctor: Optional[str] = None  # 按医生过滤
    pathway_id: Optional[str] = None  # 按路径ID过滤
    patient_id: Optional[str] = None  # 按患者ID过滤
    status: Optional[str] = None  # 按状态过滤


class MultiRoleFilter:
    """多角色数据过滤器"""

    # 默认角色权限配置
    DEFAULT_PERMISSIONS = {
        RoleType.QC: RolePermission(
            role_type=RoleType.QC, role_name="质控办", can_view_all=True
        ),
        RoleType.DEPARTMENT_DIRECTOR: RolePermission(
            role_type=RoleType.DEPARTMENT_DIRECTOR,
            role_name="科室主任",
            can_view_all=False,
            allowed_departments=set(),  # 运行时通过configure设置
        ),
        RoleType.DOCTOR: RolePermission(
            role_type=RoleType.DOCTOR,
            role_name="主管医生",
            can_view_all=False,
            allowed_doctors=set(),  # 运行时通过configure设置
        ),
    }

    def __init__(self):
        self._role_permissions: Dict[RoleType, RolePermission] = {}
        self._pathways: Dict[str, Pathway] = {}
        self._initialize_default_permissions()

    def _initialize_default_permissions(self):
        """初始化默认权限"""
        for role_type, permission in self.DEFAULT_PERMISSIONS.items():
            self._role_permissions[role_type] = deepcopy(permission)

    def configure_role(self, role_type: RoleType, **kwargs):
        """
        配置角色权限

        Args:
            role_type: 角色类型
            department: 科室主任需要设置的科室
            doctor: 主管医生需要设置的医生ID
        """
        if role_type == RoleType.DEPARTMENT_DIRECTOR:
            dept = kwargs.get("department")
            if dept:
                self._role_permissions[role_type].allowed_departments.add(dept)

        elif role_type == RoleType.DOCTOR:
            doctor = kwargs.get("doctor")
            if doctor:
                self._role_permissions[role_type].allowed_doctors.add(doctor)

    def set_pathways(self, pathways: List[Pathway]):
        """设置路径数据用于查找节点信息"""
        self._pathways = {p.pathway_id: p for p in pathways}

    def get_permission(self, role_type: RoleType) -> RolePermission:
        """获取角色权限"""
        permission = self._role_permissions.get(role_type)
        if permission is None:
            permission = self.DEFAULT_PERMISSIONS.get(role_type)
        if permission is None:
            permission = RolePermission(role_type=role_type, role_name=str(role_type.value))
        return permission

    def filter_status_results(
        self,
        status_results: List[NodeStatusResult],
        role_type: RoleType,
        criteria: Optional[FilterCriteria] = None,
    ) -> List[NodeStatusResult]:
        """
        根据角色过滤节点状态结果

        Args:
            status_results: 原始状态结果列表
            role_type: 角色类型
            criteria: 额外过滤条件

        Returns:
            过滤后的状态结果列表
        """
        permission = self.get_permission(role_type)

        # 如果有额外过滤条件，先应用
        results = status_results
        if criteria:
            results = self._apply_criteria(results, criteria)

        # 根据角色权限过滤
        filtered = []
        for result in results:
            if self._can_access_result(result, permission):
                filtered.append(result)

        return filtered

    def _can_access_result(
        self, result: NodeStatusResult, permission: RolePermission
    ) -> bool:
        """检查角色是否有权访问某条结果"""
        # 获取节点信息以检查科室和医生
        pathway = self._pathways.get(result.pathway_id)
        if pathway is None:
            # 如果找不到路径，只能根据QC角色判断
            return permission.can_view_all

        node = pathway.get_node(result.node_id)
        if node is None:
            return permission.can_view_all

        # 质控办可以看全部
        if permission.can_view_all:
            return True

        # 科室主任只能看指定科室
        if permission.role_type == RoleType.DEPARTMENT_DIRECTOR:
            return node.department in permission.allowed_departments

        # 主管医生只能看本人
        if permission.role_type == RoleType.DOCTOR:
            return node.responsible_doctor in permission.allowed_doctors

        return False

    def filter_executions(
        self,
        executions: List[NodeExecution],
        role_type: RoleType,
        criteria: Optional[FilterCriteria] = None,
    ) -> List[NodeExecution]:
        """
        根据角色过滤执行记录

        Args:
            executions: 原始执行记录列表
            role_type: 角色类型
            criteria: 额外过滤条件

        Returns:
            过滤后的执行记录列表
        """
        permission = self.get_permission(role_type)

        # 应用额外过滤条件
        results = executions
        if criteria:
            results = self._apply_execution_criteria(results, criteria)

        # 根据角色权限过滤
        filtered = []
        for exec_record in results:
            if self._can_access_execution(exec_record, permission):
                filtered.append(exec_record)

        return filtered

    def _can_access_execution(
        self, execution: NodeExecution, permission: RolePermission
    ) -> bool:
        """检查角色是否有权访问某条执行记录"""
        # 获取节点信息
        pathway = self._pathways.get(execution.pathway_id)
        if pathway is None:
            return permission.can_view_all

        node = pathway.get_node(execution.node_id)
        if node is None:
            return permission.can_view_all

        # 质控办可以看全部
        if permission.can_view_all:
            return True

        # 科室主任只能看指定科室
        if permission.role_type == RoleType.DEPARTMENT_DIRECTOR:
            return node.department in permission.allowed_departments

        # 主管医生只能看本人或本人执行的记录
        if permission.role_type == RoleType.DOCTOR:
            return (
                node.responsible_doctor in permission.allowed_doctors
                or execution.executor in permission.allowed_doctors
            )

        return False

    def _apply_criteria(
        self, results: List[NodeStatusResult], criteria: FilterCriteria
    ) -> List[NodeStatusResult]:
        """应用额外过滤条件到状态结果"""
        filtered = results

        if criteria.department:
            filtered = [
                r
                for r in filtered
                if self._result_has_department(r, criteria.department)
            ]

        if criteria.pathway_id:
            filtered = [r for r in filtered if r.pathway_id == criteria.pathway_id]

        if criteria.patient_id:
            filtered = [r for r in filtered if r.patient_id == criteria.patient_id]

        if criteria.status:
            filtered = [r for r in filtered if r.status == criteria.status]

        return filtered

    def _apply_execution_criteria(
        self, executions: List[NodeExecution], criteria: FilterCriteria
    ) -> List[NodeExecution]:
        """应用额外过滤条件到执行记录"""
        filtered = executions

        if criteria.pathway_id:
            filtered = [e for e in filtered if e.pathway_id == criteria.pathway_id]

        if criteria.patient_id:
            filtered = [e for e in filtered if e.patient_id == criteria.patient_id]

        return filtered

    def _result_has_department(self, result: NodeStatusResult, department: str) -> bool:
        """检查状态结果是否属于指定科室"""
        pathway = self._pathways.get(result.pathway_id)
        if pathway is None:
            return False
        node = pathway.get_node(result.node_id)
        if node is None:
            return False
        return node.department == department

    def get_accessible_departments(self, role_type: RoleType) -> List[str]:
        """获取角色可访问的科室列表"""
        permission = self.get_permission(role_type)
        if permission.can_view_all:
            # 返回所有科室
            departments = set()
            for pathway in self._pathways.values():
                for node in pathway.nodes:
                    if node.department:
                        departments.add(node.department)
            return list(departments)
        # 非质控办角色，只返回被授权的科室
        return list(permission.allowed_departments)

    def get_accessible_doctors(self, role_type: RoleType) -> List[str]:
        """获取角色可访问的医生列表"""
        permission = self.get_permission(role_type)
        if permission.can_view_all:
            doctors = set()
            for pathway in self._pathways.values():
                for node in pathway.nodes:
                    if node.responsible_doctor:
                        doctors.add(node.responsible_doctor)
            return list(doctors)
        return list(permission.allowed_doctors)


def create_filter_for_role(
    role_type: RoleType, pathways: List[Pathway], **role_kwargs
) -> MultiRoleFilter:
    """
    工厂函数：为指定角色创建配置好的过滤器

    Args:
        role_type: 角色类型
        pathways: 路径数据
        **role_kwargs: 角色参数（如 department for director, doctor for doctor）

    Returns:
        配置好的 MultiRoleFilter 实例
    """
    filter_instance = MultiRoleFilter()
    filter_instance.set_pathways(pathways)
    filter_instance.configure_role(role_type, **role_kwargs)
    return filter_instance
