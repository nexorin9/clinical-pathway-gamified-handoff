"""
字段映射工具
将不同HIS厂商的字段名映射到标准数据模型
"""

import re
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime


class FieldMappingError(Exception):
    """字段映射异常"""

    pass


class DateFormatError(Exception):
    """日期格式解析异常"""

    pass


class FieldMapper:
    """字段映射器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化字段映射器

        Args:
            config_path: 配置文件路径，默认使用 config/field_mapping.yaml
        """
        if config_path is None:
            self.config_path = Path(__file__).parent.parent / "config" / "field_mapping.yaml"
        else:
            self.config_path = Path(config_path) if isinstance(config_path, str) else config_path
        self._config: Optional[Dict[str, Any]] = None
        self._current_his_type: Optional[str] = None
        self._field_map_cache: Dict[str, Dict[str, str]] = {}

    def load_config(self) -> Dict[str, Any]:
        """加载字段映射配置"""
        if not self.config_path.exists():
            raise FieldMappingError(f"配置文件不存在: {self.config_path}")

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise FieldMappingError(f"YAML解析错误: {e}")

        return self._config

    @property
    def config(self) -> Dict[str, Any]:
        """获取配置（懒加载）"""
        if self._config is None:
            self.load_config()
        assert self._config is not None
        return self._config

    def set_his_type(self, his_type: str) -> None:
        """
        设置HIS类型

        Args:
            his_type: HIS厂商标识（如 'neusoft', 'donghua', 'jiahe', 'default'）
        """
        self._current_his_type = his_type
        self._field_map_cache[his_type] = self._build_field_map(his_type)

    def _build_field_map(self, his_type: str) -> Dict[str, str]:
        """构建字段映射表"""
        mappings = self.config.get("his_mappings", {})
        his_map = mappings.get(his_type, mappings.get("default", {}))

        field_map = {}
        for standard_field, his_fields in his_map.items():
            if isinstance(his_fields, list):
                for his_field in his_fields:
                    field_map[his_field.lower()] = standard_field

        return field_map

    def get_field_map(self, his_type: Optional[str] = None) -> Dict[str, str]:
        """获取指定HIS类型的字段映射表"""
        target_type = his_type or self._current_his_type or "default"

        if target_type not in self._field_map_cache:
            self._field_map_cache[target_type] = self._build_field_map(target_type)

        return self._field_map_cache[target_type]

    def map_field(self, raw_field_name: str, his_type: Optional[str] = None) -> str:
        """
        将原始字段名映射为标准字段名

        Args:
            raw_field_name: 原始字段名（来自HIS数据）
            his_type: HIS类型

        Returns:
            标准字段名
        """
        field_map = self.get_field_map(his_type)
        normalized = raw_field_name.lower().strip()

        return field_map.get(normalized, raw_field_name)

    def map_row(
        self, row: Dict[str, Any], his_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        将一行数据的所有字段名映射为标准字段名

        Args:
            row: 原始行数据（字段名为HIS原始名）
            his_type: HIS类型

        Returns:
            标准化后的行数据
        """
        field_map = self.get_field_map(his_type)
        mapped_row = {}

        for raw_field, value in row.items():
            standard_field = field_map.get(raw_field.lower().strip(), raw_field)
            mapped_row[standard_field] = value

        return mapped_row

    def parse_date(
        self, date_str: str, his_type: Optional[str] = None
    ) -> Optional[datetime]:
        """
        解析日期字符串

        Args:
            date_str: 日期字符串
            his_type: HIS类型（用于获取特定日期格式）

        Returns:
            解析后的datetime对象，解析失败返回None
        """
        if not date_str:
            return None

        formats = self._get_date_formats(his_type)

        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue

        return None

    def _get_date_formats(self, his_type: Optional[str] = None) -> List[str]:
        """获取日期格式列表"""
        date_config = self.config.get("date_formats", {})

        formats = []
        formats.extend(date_config.get("standard", []))

        if his_type:
            his_config = self.config.get("his_mappings", {}).get(his_type, {})
            if "date_format" in his_config:
                formats.insert(0, his_config["date_format"])

        formats.extend(date_config.get("chinese", []))
        formats.extend(date_config.get("his", []))

        return formats

    def validate_field(self, field_name: str, value: Any) -> Tuple[bool, List[str]]:
        """
        验证字段值

        Args:
            field_name: 标准字段名
            value: 字段值

        Returns:
            (is_valid, error_messages)
        """
        errors = []
        rules = self.config.get("validation_rules", {}).get(field_name, {})

        if not rules:
            return True, []

        if rules.get("required") and not value:
            errors.append(f"{field_name} 是必填字段")

        max_length = rules.get("max_length")
        if max_length and value and len(str(value)) > max_length:
            errors.append(f"{field_name} 超出最大长度 {max_length}")

        pattern = rules.get("pattern")
        if pattern and value:
            if not re.match(pattern, str(value)):
                errors.append(f"{field_name} 格式不正确（应匹配 {pattern}）")

        allowed = rules.get("allowed_values")
        if allowed and value and value not in allowed:
            errors.append(f"{field_name} 必须是以下值之一: {allowed}")

        return len(errors) == 0, errors

    def get_standard_fields(self) -> List[str]:
        """获取所有标准字段名"""
        return list(self.config.get("standard_fields", {}).keys())

    def get_available_his_types(self) -> List[str]:
        """获取所有可用的HIS类型"""
        return list(self.config.get("his_mappings", {}).keys())


def create_mapper(
    his_type: str = "default", config_path: Optional[str] = None
) -> FieldMapper:
    """
    创建字段映射器的便捷函数

    Args:
        his_type: HIS类型
        config_path: 配置文件路径

    Returns:
        配置好的FieldMapper实例
    """
    mapper = FieldMapper(config_path)
    if his_type:
        mapper.set_his_type(his_type)
    return mapper


def auto_detect_his_type(sample_row: Dict[str, Any]) -> Tuple[Optional[str], float]:
    """
    自动检测HIS类型

    Args:
        sample_row: 示例行数据

    Returns:
        (检测到的HIS类型, 置信度)
    """
    mapper = FieldMapper()

    best_type = None
    best_score = 0.0

    for his_type in mapper.get_available_his_types():
        if his_type == "default":
            continue

        field_map = mapper.get_field_map(his_type)
        matched = 0

        for raw_field in sample_row.keys():
            normalized = raw_field.lower().strip()
            if normalized in field_map:
                matched += 1

        if matched > 0:
            score = matched / len(sample_row)
            if score > best_score:
                best_score = score
                best_type = his_type

    return best_type, best_score


def quick_map_row(row: Dict[str, Any], his_type: str = "default") -> Dict[str, Any]:
    """
    快速映射一行数据

    Args:
        row: 原始行数据
        his_type: HIS类型

    Returns:
        标准化后的行数据
    """
    mapper = create_mapper(his_type)
    return mapper.map_row(row)


def quick_parse_date(date_str: str, his_type: str = "default") -> Optional[datetime]:
    """
    快速解析日期

    Args:
        date_str: 日期字符串
        his_type: HIS类型

    Returns:
        解析后的datetime对象
    """
    mapper = create_mapper(his_type)
    return mapper.parse_date(date_str, his_type)
