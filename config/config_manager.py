"""
配置管理模块
支持通过YAML配置文件管理临床路径定义、评分规则、角色权限
便于非技术人员调整
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
import threading

logger = logging.getLogger(__name__)


@dataclass
class PathwayConfig:
    """临床路径配置"""

    pathway_id: str
    name: str
    disease_type: str
    scoring: Dict[str, Any] = field(default_factory=dict)
    time_windows: Dict[str, Any] = field(default_factory=dict)
    deviation_rules: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoringRule:
    """评分规则"""

    on_time_score: int = 100
    early_deviation_penalty: int = -20
    late_deviation_penalty: int = -30
    not_started_penalty: int = -50
    missed_penalty: int = -100


@dataclass
class RolePermissionConfig:
    """角色权限配置"""

    role: str
    can_view_all: bool = False
    allowed_departments: List[str] = field(default_factory=list)
    allowed_doctors: List[str] = field(default_factory=list)
    can_export: bool = False
    can_view_deviations: bool = True


class ConfigManager:
    """配置管理器

    支持：
    - YAML配置加载
    - 配置验证
    - 配置热更新（文件监控）
    - 默认配置生成

    使用示例：
        cm = ConfigManager()
        cm.load_config('config/default_config.yaml')

        # 获取配置
        scoring = cm.get_scoring_rule('default')

        # 更新配置（热重载）
        cm.update_config({'scoring': {...}})
    """

    DEFAULT_CONFIG_PATH = "config/default_config.yaml"

    def __init__(self, config_path: Optional[str] = None):
        """初始化配置管理器

        Args:
            config_path: 配置文件路径，如果为None则使用默认路径
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Dict[str, Any] = {}
        self._original_config: Dict[str, Any] = {}
        self._pathways: Dict[str, PathwayConfig] = {}
        self._scoring_rules: Dict[str, ScoringRule] = {}
        self._role_permissions: Dict[str, RolePermissionConfig] = {}
        self._file_watchers: Dict[str, threading.Thread] = {}
        self._change_callbacks: List[Callable[[str, Any], None]] = []
        self._lock = threading.RLock()
        self._watch_enabled = False

        # 加载配置
        if os.path.exists(self.config_path):
            self.load_config(self.config_path)
        else:
            logger.warning(f"配置文件不存在: {self.config_path}，使用默认配置")
            self._init_default_config()

    def _init_default_config(self) -> None:
        """初始化默认配置"""
        self._config = {
            "version": "1.0",
            "scoring_rules": {
                "default": {
                    "on_time_score": 100,
                    "early_deviation_penalty": -20,
                    "late_deviation_penalty": -30,
                    "not_started_penalty": -50,
                    "missed_penalty": -100,
                }
            },
            "pathway_defaults": {
                "time_window": {"early_tolerance_days": 2, "late_tolerance_days": 0},
                "auto_alert": True,
                "alert_threshold": 0.7,
            },
            "role_permissions": {
                "qc": {
                    "can_view_all": True,
                    "can_export": True,
                    "can_view_deviations": True,
                },
                "department_director": {
                    "can_view_all": False,
                    "allowed_departments": [],
                    "can_export": True,
                    "can_view_deviations": True,
                },
                "doctor": {
                    "can_view_all": False,
                    "allowed_doctors": [],
                    "can_export": False,
                    "can_view_deviations": True,
                },
            },
            "display_settings": {
                "show_gantt_chart": True,
                "show_deviation_list": True,
                "show_team_rankings": True,
                "default_time_period": "month",
                "page_size": 20,
            },
        }
        self._parse_config()

    def load_config(self, config_path: str) -> None:
        """加载配置文件

        Args:
            config_path: YAML配置文件路径
        """
        with self._lock:
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    self._config = yaml.safe_load(f) or {}

                # 验证配置
                self._validate_config()

                # 保存原始配置副本
                self._original_config = self._deep_copy(self._config)

                # 解析配置
                self._parse_config()

                logger.info(f"配置加载成功: {config_path}")

            except FileNotFoundError:
                logger.error(f"配置文件不存在: {config_path}")
                raise
            except yaml.YAMLError as e:
                logger.error(f"YAML解析错误: {e}")
                raise ValueError(f"配置格式错误: {e}")

    def _validate_config(self) -> None:
        """验证配置完整性"""
        required_sections = ["scoring_rules", "role_permissions"]
        for section in required_sections:
            if section not in self._config:
                logger.warning(f"缺少必需配置项: {section}")

        # 验证评分规则
        if "scoring_rules" in self._config:
            for rule_name, rule_config in self._config["scoring_rules"].items():
                if not isinstance(rule_config, dict):
                    continue
                required_fields = [
                    "on_time_score",
                    "early_deviation_penalty",
                    "late_deviation_penalty",
                    "not_started_penalty",
                    "missed_penalty",
                ]
                for field_name in required_fields:
                    if field_name not in rule_config:
                        logger.warning(f"评分规则 {rule_name} 缺少字段: {field_name}")

    def _parse_config(self) -> None:
        """解析配置到内部结构"""
        # 解析评分规则
        self._scoring_rules = {}
        if "scoring_rules" in self._config:
            for rule_name, rule_config in self._config["scoring_rules"].items():
                self._scoring_rules[rule_name] = ScoringRule(
                    on_time_score=rule_config.get("on_time_score", 100),
                    early_deviation_penalty=rule_config.get(
                        "early_deviation_penalty", -20
                    ),
                    late_deviation_penalty=rule_config.get(
                        "late_deviation_penalty", -30
                    ),
                    not_started_penalty=rule_config.get("not_started_penalty", -50),
                    missed_penalty=rule_config.get("missed_penalty", -100),
                )

        # 如果没有默认评分规则，添加一个
        if "default" not in self._scoring_rules:
            self._scoring_rules["default"] = ScoringRule()

        # 解析角色权限
        self._role_permissions = {}
        if "role_permissions" in self._config:
            for role_name, role_config in self._config["role_permissions"].items():
                self._role_permissions[role_name] = RolePermissionConfig(
                    role=role_name,
                    can_view_all=role_config.get("can_view_all", False),
                    allowed_departments=role_config.get("allowed_departments", []),
                    allowed_doctors=role_config.get("allowed_doctors", []),
                    can_export=role_config.get("can_export", False),
                    can_view_deviations=role_config.get("can_view_deviations", True),
                )

    def get_scoring_rule(self, rule_name: str = "default") -> ScoringRule:
        """获取评分规则

        Args:
            rule_name: 规则名称，默认 'default'

        Returns:
            ScoringRule对象
        """
        return self._scoring_rules.get(
            rule_name, self._scoring_rules.get("default", ScoringRule())
        )

    def get_role_permission(self, role: str) -> RolePermissionConfig:
        """获取角色权限配置

        Args:
            role: 角色名称（qc/department_director/doctor）

        Returns:
            RolePermissionConfig对象
        """
        return self._role_permissions.get(role, RolePermissionConfig(role=role))

    def get_display_settings(self) -> Dict[str, Any]:
        """获取显示设置

        Returns:
            显示配置字典
        """
        return self._config.get(
            "display_settings",
            {
                "show_gantt_chart": True,
                "show_deviation_list": True,
                "show_team_rankings": True,
                "default_time_period": "month",
                "page_size": 20,
            },
        )

    def get_pathway_default(self) -> Dict[str, Any]:
        """获取路径默认配置

        Returns:
            路径默认配置字典
        """
        return self._config.get("pathway_defaults", {})

    def update_config(self, updates: Dict[str, Any], save: bool = True) -> None:
        """更新配置

        Args:
            updates: 配置更新内容
            save: 是否保存到文件
        """
        with self._lock:
            self._deep_merge(self._config, updates)

            if save:
                self._save_config()

            self._parse_config()

            # 触发变更回调
            for callback in self._change_callbacks:
                try:
                    callback("config_update", updates)
                except Exception as e:
                    logger.error(f"配置变更回调错误: {e}")

    def _save_config(self) -> None:
        """保存配置到文件"""
        try:
            config_dir = os.path.dirname(self.config_path)
            if config_dir and not os.path.exists(config_dir):
                os.makedirs(config_dir, exist_ok=True)

            with open(self.config_path, "w", encoding="utf-8") as f:
                yaml.dump(self._config, f, allow_unicode=True, default_flow_style=False)

            logger.info(f"配置已保存: {self.config_path}")

        except Exception as e:
            logger.error(f"保存配置失败: {e}")
            raise

    def reload(self) -> None:
        """重新加载配置"""
        if os.path.exists(self.config_path):
            self.load_config(self.config_path)

    def start_watch(self, on_change: Optional[Callable] = None) -> None:
        """启动配置文件监控（热重载）

        Args:
            on_change: 配置变更时的回调函数
        """
        if self._watch_enabled:
            logger.warning("文件监控已在运行")
            return

        if on_change:
            self._change_callbacks.append(on_change)

        self._watch_enabled = True
        watcher = threading.Thread(
            target=self._watch_config_file, args=(self.config_path,), daemon=True
        )
        watcher.start()
        self._file_watchers[self.config_path] = watcher
        logger.info(f"启动配置文件监控: {self.config_path}")

    def _watch_config_file(self, config_path: str) -> None:
        """监控配置文件变化"""
        last_mtime = os.path.getmtime(config_path) if os.path.exists(config_path) else 0

        while self._watch_enabled:
            try:
                if os.path.exists(config_path):
                    current_mtime = os.path.getmtime(config_path)
                    if current_mtime != last_mtime:
                        logger.info("检测到配置文件变化，重新加载...")
                        self.reload()
                        last_mtime = current_mtime

                        # 触发变更回调
                        for callback in self._change_callbacks:
                            try:
                                callback("file_change", {"path": config_path})
                            except Exception as e:
                                logger.error(f"配置变更回调错误: {e}")
            except Exception as e:
                logger.error(f"配置文件监控错误: {e}")

            # 每2秒检查一次
            threading.Event().wait(2)

    def stop_watch(self) -> None:
        """停止配置文件监控"""
        self._watch_enabled = False
        self._file_watchers.clear()
        logger.info("已停止配置文件监控")

    def register_change_callback(self, callback: Callable[[str, Any], None]) -> None:
        """注册配置变更回调

        Args:
            callback: 回调函数，接收 (event_type, data) 参数
        """
        self._change_callbacks.append(callback)

    def export_config(self, output_path: str) -> None:
        """导出配置到文件

        Args:
            output_path: 输出路径
        """
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(self._config, f, allow_unicode=True, default_flow_style=False)
        logger.info(f"配置已导出: {output_path}")

    def get_raw_config(self) -> Dict[str, Any]:
        """获取原始配置字典

        Returns:
            配置字典
        """
        return self._deep_copy(self._config)

    def validate_pathway_config(self, pathway_config: Dict[str, Any]) -> List[str]:
        """验证路径配置

        Args:
            pathway_config: 路径配置字典

        Returns:
            错误列表，空列表表示验证通过
        """
        errors = []

        required_fields = ["pathway_id", "name", "nodes"]
        for field_name in required_fields:
            if field_name not in pathway_config:
                errors.append(f"缺少必需字段: {field_name}")

        # 验证节点
        if "nodes" in pathway_config:
            if not isinstance(pathway_config["nodes"], list):
                errors.append("nodes 必须是列表")
            else:
                for i, node in enumerate(pathway_config["nodes"]):
                    node_errors = self._validate_node(node, i)
                    errors.extend(node_errors)

        return errors

    def _validate_node(self, node: Dict[str, Any], index: int) -> List[str]:
        """验证节点配置"""
        errors = []
        required_fields = ["node_id", "name"]

        for field_name in required_fields:
            if field_name not in node:
                errors.append(f"节点[{index}] 缺少字段: {field_name}")

        return errors

    @staticmethod
    def _deep_copy(obj: Any) -> Any:
        """深拷贝"""
        if isinstance(obj, dict):
            return {k: ConfigManager._deep_copy(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [ConfigManager._deep_copy(item) for item in obj]
        else:
            return obj

    @staticmethod
    def _deep_merge(target: Dict[str, Any], source: Dict[str, Any]) -> None:
        """深合并字典"""
        for key, value in source.items():
            if (
                key in target
                and isinstance(target[key], dict)
                and isinstance(value, dict)
            ):
                ConfigManager._deep_merge(target[key], value)
            else:
                target[key] = ConfigManager._deep_copy(value)

    def create_default_config(self, output_path: str) -> None:
        """创建默认配置文件

        Args:
            output_path: 输出路径
        """
        default_config = {
            "version": "1.0",
            "scoring_rules": {
                "default": {
                    "on_time_score": 100,
                    "early_deviation_penalty": -20,
                    "late_deviation_penalty": -30,
                    "not_started_penalty": -50,
                    "missed_penalty": -100,
                },
                "strict": {
                    "on_time_score": 100,
                    "early_deviation_penalty": -30,
                    "late_deviation_penalty": -50,
                    "not_started_penalty": -80,
                    "missed_penalty": -150,
                },
            },
            "pathway_defaults": {
                "time_window": {"early_tolerance_days": 2, "late_tolerance_days": 0},
                "auto_alert": True,
                "alert_threshold": 0.7,
            },
            "role_permissions": {
                "qc": {
                    "can_view_all": True,
                    "can_export": True,
                    "can_view_deviations": True,
                    "allowed_departments": [],
                    "allowed_doctors": [],
                },
                "department_director": {
                    "can_view_all": False,
                    "allowed_departments": [],
                    "can_export": True,
                    "can_view_deviations": True,
                    "allowed_doctors": [],
                },
                "doctor": {
                    "can_view_all": False,
                    "allowed_departments": [],
                    "can_export": False,
                    "can_view_deviations": True,
                    "allowed_doctors": [],
                },
            },
            "display_settings": {
                "show_gantt_chart": True,
                "show_deviation_list": True,
                "show_team_rankings": True,
                "default_time_period": "month",
                "page_size": 20,
            },
        }

        config_dir = os.path.dirname(output_path)
        if config_dir and not os.path.exists(config_dir):
            os.makedirs(config_dir, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(default_config, f, allow_unicode=True, default_flow_style=False)

        logger.info(f"默认配置已创建: {output_path}")


def create_config_manager(config_path: Optional[str] = None) -> ConfigManager:
    """配置管理器工厂函数

    Args:
        config_path: 配置文件路径

    Returns:
        ConfigManager实例
    """
    return ConfigManager(config_path)
