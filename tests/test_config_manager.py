"""
配置管理模块测试
"""
import pytest
import os
import tempfile
import yaml
from pathlib import Path

# 导入被测模块
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from config.config_manager import (
    ConfigManager, PathwayConfig, ScoringRule,
    RolePermissionConfig, create_config_manager
)


class TestScoringRule:
    """评分规则测试"""

    def test_default_values(self):
        """测试默认评分规则值"""
        rule = ScoringRule()
        assert rule.on_time_score == 100
        assert rule.early_deviation_penalty == -20
        assert rule.late_deviation_penalty == -30
        assert rule.not_started_penalty == -50
        assert rule.missed_penalty == -100

    def test_custom_values(self):
        """测试自定义评分规则值"""
        rule = ScoringRule(
            on_time_score=80,
            early_deviation_penalty=-15,
            late_deviation_penalty=-25,
            not_started_penalty=-40,
            missed_penalty=-80
        )
        assert rule.on_time_score == 80
        assert rule.early_deviation_penalty == -15


class TestRolePermissionConfig:
    """角色权限配置测试"""

    def test_default_values(self):
        """测试默认角色权限值"""
        config = RolePermissionConfig(role='qc')
        assert config.role == 'qc'
        assert config.can_view_all is False
        assert config.can_export is False
        assert config.can_view_deviations is True

    def test_custom_values(self):
        """测试自定义角色权限值"""
        config = RolePermissionConfig(
            role='doctor',
            can_view_all=False,
            allowed_doctors=['D001', 'D002'],
            can_export=True
        )
        assert config.can_view_all is False
        assert config.allowed_doctors == ['D001', 'D002']
        assert config.can_export is True


class TestConfigManager:
    """配置管理器测试"""

    def test_init_default_config(self):
        """测试初始化默认配置"""
        cm = ConfigManager()
        assert cm._config is not None
        assert 'scoring_rules' in cm._config

    def test_load_config_from_file(self):
        """测试从文件加载配置"""
        config_data = {
            'scoring_rules': {
                'default': {
                    'on_time_score': 100,
                    'early_deviation_penalty': -20,
                    'late_deviation_penalty': -30,
                    'not_started_penalty': -50,
                    'missed_penalty': -100
                }
            },
            'role_permissions': {
                'qc': {
                    'can_view_all': True,
                    'can_export': True
                }
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            cm = ConfigManager(temp_path)
            assert cm._config is not None
            assert 'scoring_rules' in cm._config
        finally:
            os.unlink(temp_path)

    def test_get_scoring_rule(self):
        """测试获取评分规则"""
        cm = ConfigManager()
        rule = cm.get_scoring_rule('default')
        assert isinstance(rule, ScoringRule)
        assert rule.on_time_score == 100

    def test_get_scoring_rule_nonexistent(self):
        """测试获取不存在的评分规则"""
        cm = ConfigManager()
        rule = cm.get_scoring_rule('nonexistent')
        assert isinstance(rule, ScoringRule)
        assert rule.on_time_score == 100  # 返回默认规则

    def test_get_role_permission(self):
        """测试获取角色权限"""
        cm = ConfigManager()
        perm = cm.get_role_permission('qc')
        assert isinstance(perm, RolePermissionConfig)
        assert perm.can_view_all is True

    def test_get_role_permission_nonexistent(self):
        """测试获取不存在的角色权限"""
        cm = ConfigManager()
        perm = cm.get_role_permission('nonexistent_role')
        assert isinstance(perm, RolePermissionConfig)
        assert perm.role == 'nonexistent_role'

    def test_get_display_settings(self):
        """测试获取显示设置"""
        cm = ConfigManager()
        settings = cm.get_display_settings()
        assert isinstance(settings, dict)
        assert 'show_gantt_chart' in settings
        assert 'show_team_rankings' in settings

    def test_get_pathway_default(self):
        """测试获取路径默认配置"""
        cm = ConfigManager()
        defaults = cm.get_pathway_default()
        assert isinstance(defaults, dict)

    def test_update_config(self):
        """测试更新配置"""
        config_data = {
            'scoring_rules': {
                'default': {
                    'on_time_score': 100,
                    'early_deviation_penalty': -20,
                    'late_deviation_penalty': -30,
                    'not_started_penalty': -50,
                    'missed_penalty': -100
                }
            },
            'role_permissions': {
                'qc': {
                    'can_view_all': True,
                    'can_export': True
                }
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            cm = ConfigManager(temp_path)

            # 更新配置
            cm.update_config({
                'scoring_rules': {
                    'default': {
                        'on_time_score': 120
                    }
                }
            }, save=False)

            rule = cm.get_scoring_rule('default')
            assert rule.on_time_score == 120

        finally:
            os.unlink(temp_path)

    def test_reload(self):
        """测试重新加载配置"""
        config_data = {
            'scoring_rules': {
                'default': {
                    'on_time_score': 100,
                    'early_deviation_penalty': -20,
                    'late_deviation_penalty': -30,
                    'not_started_penalty': -50,
                    'missed_penalty': -100
                }
            },
            'role_permissions': {}
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            cm = ConfigManager(temp_path)
            original_score = cm.get_scoring_rule('default').on_time_score

            # 修改文件
            config_data['scoring_rules']['default']['on_time_score'] = 150
            with open(temp_path, 'w', encoding='utf-8') as f:
                yaml.dump(config_data, f)

            # 重新加载
            cm.reload()
            assert cm.get_scoring_rule('default').on_time_score == 150

        finally:
            os.unlink(temp_path)

    def test_export_config(self):
        """测试导出配置"""
        cm = ConfigManager()

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            cm.export_config(temp_path)
            assert os.path.exists(temp_path)

            # 验证导出内容
            with open(temp_path, 'r', encoding='utf-8') as f:
                exported = yaml.safe_load(f)
            assert exported is not None
            assert 'scoring_rules' in exported

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_get_raw_config(self):
        """测试获取原始配置"""
        cm = ConfigManager()
        config = cm.get_raw_config()
        assert isinstance(config, dict)
        assert 'scoring_rules' in config

    def test_validate_pathway_config_valid(self):
        """测试验证有效的路径配置"""
        cm = ConfigManager()
        pathway_config = {
            'pathway_id': 'P001',
            'name': '测试路径',
            'nodes': [
                {'node_id': 'N001', 'name': '节点1'},
                {'node_id': 'N002', 'name': '节点2'}
            ]
        }
        errors = cm.validate_pathway_config(pathway_config)
        assert len(errors) == 0

    def test_validate_pathway_config_missing_required(self):
        """测试验证缺少必需字段的路径配置"""
        cm = ConfigManager()
        pathway_config = {
            'pathway_id': 'P001',
            'name': '测试路径'
            # 缺少 nodes
        }
        errors = cm.validate_pathway_config(pathway_config)
        assert len(errors) > 0
        assert any('nodes' in e for e in errors)

    def test_validate_pathway_config_invalid_node(self):
        """测试验证节点配置错误"""
        cm = ConfigManager()
        pathway_config = {
            'pathway_id': 'P001',
            'name': '测试路径',
            'nodes': [
                {'name': '缺少node_id'}  # 缺少node_id
            ]
        }
        errors = cm.validate_pathway_config(pathway_config)
        assert len(errors) > 0
        assert any('node_id' in e for e in errors)

    def test_create_default_config(self):
        """测试创建默认配置文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            # 先删除临时文件（create_default_config会创建）
            if os.path.exists(temp_path):
                os.unlink(temp_path)

            cm = ConfigManager()
            cm.create_default_config(temp_path)

            assert os.path.exists(temp_path)

            # 验证默认配置内容
            with open(temp_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            assert config['version'] == '1.0'
            assert 'scoring_rules' in config
            assert 'role_permissions' in config

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_register_change_callback(self):
        """测试注册配置变更回调"""
        cm = ConfigManager()
        callback_called = {'called': False}

        def callback(event_type, data):
            callback_called['called'] = True

        cm.register_change_callback(callback)
        cm.update_config({'test': 'value'}, save=False)

        assert callback_called['called'] is True


class TestCreateConfigManager:
    """配置管理器工厂函数测试"""

    def test_create_config_manager_default(self):
        """测试创建默认配置管理器"""
        cm = create_config_manager()
        assert isinstance(cm, ConfigManager)

    def test_create_config_manager_with_path(self):
        """测试使用指定路径创建配置管理器"""
        config_data = {
            'scoring_rules': {
                'default': {
                    'on_time_score': 100,
                    'early_deviation_penalty': -20,
                    'late_deviation_penalty': -30,
                    'not_started_penalty': -50,
                    'missed_penalty': -100
                }
            },
            'role_permissions': {}
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            cm = create_config_manager(temp_path)
            assert isinstance(cm, ConfigManager)
            assert cm.get_scoring_rule('default').on_time_score == 100
        finally:
            os.unlink(temp_path)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])