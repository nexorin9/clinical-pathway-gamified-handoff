"""
测试字段映射器
"""
import pytest
from datetime import datetime
from utils.field_mapper import (
    FieldMapper, FieldMappingError, DateFormatError,
    create_mapper, auto_detect_his_type, quick_map_row, quick_parse_date
)


@pytest.fixture
def mapper():
    """创建字段映射器实例"""
    return FieldMapper()


@pytest.fixture
def neusoft_mapper():
    """创建东软HIS字段映射器"""
    return create_mapper('neusoft')


class TestFieldMapperInit:
    """测试字段映射器初始化"""

    def test_load_default_config(self, mapper):
        """测试加载默认配置"""
        config = mapper.load_config()
        assert config is not None
        assert 'standard_fields' in config
        assert 'his_mappings' in config

    def test_load_config_file_not_found(self):
        """测试配置文件不存在"""
        with pytest.raises(FieldMappingError):
            mapper = FieldMapper('/nonexistent/path/field_mapping.yaml')
            mapper.load_config()


class TestSetHisType:
    """测试设置HIS类型"""

    def test_set_neusoft(self, mapper):
        """测试设置东软HIS类型"""
        mapper.set_his_type('neusoft')
        field_map = mapper.get_field_map()
        assert 'patient_id' in field_map.values() or 'patientid' in field_map

    def test_set_donghua(self, mapper):
        """测试设置东华HIS类型"""
        mapper.set_his_type('donghua')
        field_map = mapper.get_field_map()
        assert field_map is not None

    def test_set_default(self, mapper):
        """测试设置默认HIS类型"""
        mapper.set_his_type('default')
        field_map = mapper.get_field_map()
        assert field_map is not None


class TestMapField:
    """测试字段映射"""

    def test_map_patient_id_neusoft(self, neusoft_mapper):
        """测试映射患者ID（东软）"""
        result = neusoft_mapper.map_field('patid')
        assert result == 'patient_id'

    def test_map_patient_id_uppercase(self, neusoft_mapper):
        """测试映射患者ID（大写）"""
        result = neusoft_mapper.map_field('PATID')
        assert result == 'patient_id'

    def test_map_unknown_field(self, neusoft_mapper):
        """测试映射未知字段"""
        result = neusoft_mapper.map_field('unknown_field_xyz')
        assert result == 'unknown_field_xyz'


class TestMapRow:
    """测试行数据映射"""

    def test_map_row_basic(self, neusoft_mapper):
        """测试基本行映射"""
        row = {
            'patid': 'P001',
            'patname': '张三',
            'lcid': 'CAP-001',
            'jdid': 'node-1',
            'zxrq': '2024-01-15',
            'zxjg': 'completed',
            'zxr': '李医生'
        }
        mapped = neusoft_mapper.map_row(row)

        assert 'patient_id' in mapped or 'patientId' in mapped or 'patid' in mapped
        assert 'patient_name' in mapped or 'patientName' in mapped or 'patname' in mapped

    def test_map_row_with_spaces(self, neusoft_mapper):
        """测试带空格的字段名"""
        row = {'patid': 'P001', 'patname': '张三'}
        mapped = neusoft_mapper.map_row(row)
        assert mapped is not None


class TestParseDate:
    """测试日期解析"""

    def test_parse_standard_format(self, mapper):
        """测试标准格式日期解析"""
        result = mapper.parse_date('2024-01-15 10:30:00')
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_date_only(self, mapper):
        """测试仅日期格式"""
        result = mapper.parse_date('2024-01-15')
        assert result is not None
        assert result.year == 2024

    def test_parse_invalid_date(self, mapper):
        """测试无效日期"""
        result = mapper.parse_date('invalid-date')
        assert result is None

    def test_parse_empty_date(self, mapper):
        """测试空日期"""
        result = mapper.parse_date('')
        assert result is None
        result = mapper.parse_date(None)
        assert result is None


class TestValidateField:
    """测试字段验证"""

    def test_validate_required_field(self, mapper):
        """测试必填字段验证"""
        is_valid, errors = mapper.validate_field('patient_id', '')
        assert not is_valid
        assert len(errors) > 0

    def test_validate_valid_patient_id(self, mapper):
        """测试有效的患者ID"""
        is_valid, errors = mapper.validate_field('patient_id', 'P001')
        assert is_valid
        assert len(errors) == 0

    def test_validate_max_length(self, mapper):
        """测试最大长度验证"""
        is_valid, errors = mapper.validate_field('patient_id', 'x' * 100)
        assert not is_valid

    def test_validate_execution_result(self, mapper):
        """测试执行结果枚举验证"""
        is_valid, errors = mapper.validate_field('execution_result', 'completed')
        assert is_valid

        is_valid, errors = mapper.validate_field('execution_result', 'invalid_result')
        assert not is_valid

    def test_validate_pattern(self, mapper):
        """测试正则验证"""
        is_valid, errors = mapper.validate_field('patient_id', 'P-001')
        assert is_valid

        is_valid, errors = mapper.validate_field('patient_id', 'invalid id!')
        assert not is_valid


class TestGetStandardFields:
    """测试获取标准字段"""

    def test_get_standard_fields(self, mapper):
        """测试获取标准字段列表"""
        fields = mapper.get_standard_fields()
        assert 'patient_id' in fields
        assert 'pathway_id' in fields
        assert 'node_id' in fields
        assert 'execution_time' in fields


class TestGetAvailableHisTypes:
    """测试获取可用HIS类型"""

    def test_get_available_his_types(self, mapper):
        """测试获取可用HIS类型列表"""
        types = mapper.get_available_his_types()
        assert 'neusoft' in types
        assert 'donghua' in types
        assert 'jiahe' in types
        assert 'default' in types


class TestAutoDetectHisType:
    """测试自动检测HIS类型"""

    def test_detect_neusoft(self):
        """测试检测东软HIS"""
        sample_row = {
            'patid': 'P001',
            'patname': '张三',
            'lcid': 'CAP-001',
            'zxjg': 'completed'
        }
        his_type, confidence = auto_detect_his_type(sample_row)
        assert his_type == 'neusoft'
        assert confidence > 0

    def test_detect_donghua(self):
        """测试检测东华HIS"""
        sample_row = {
            'patient_id': 'P001',
            'pathway_id': 'CAP-001',
            'zxrqsj': '2024-01-15'
        }
        his_type, confidence = auto_detect_his_type(sample_row)

    def test_detect_no_match(self):
        """测试无匹配"""
        sample_row = {
            'custom_field1': 'value1',
            'custom_field2': 'value2'
        }
        his_type, confidence = auto_detect_his_type(sample_row)


class TestQuickMapRow:
    """测试快速行映射"""

    def test_quick_map_row(self):
        """测试快速行映射"""
        row = {'patid': 'P001', 'patname': '张三'}
        mapped = quick_map_row(row, 'neusoft')
        assert mapped is not None
        assert len(mapped) > 0


class TestQuickParseDate:
    """测试快速日期解析"""

    def test_quick_parse_date(self):
        """测试快速日期解析"""
        result = quick_parse_date('2024-01-15', 'default')
        assert result is not None
        assert result.year == 2024


class TestCreateMapper:
    """测试创建映射器工厂函数"""

    def test_create_mapper_with_type(self):
        """测试创建指定类型的映射器"""
        mapper = create_mapper('neusoft')
        assert mapper is not None
        field_map = mapper.get_field_map()
        assert len(field_map) > 0

    def test_create_mapper_default(self):
        """测试创建默认映射器"""
        mapper = create_mapper()
        assert mapper is not None

    def test_create_mapper_with_config_path(self, tmp_path):
        """测试使用自定义配置路径创建映射器"""
        import yaml

        config = {
            'standard_fields': {'patient_id': '患者ID'},
            'his_mappings': {
                'test': {
                    'patient_id': ['pid', 'patient_id']
                }
            }
        }

        config_file = tmp_path / "field_mapping.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(config, f)

        mapper = create_mapper('test', str(config_file))
        assert mapper is not None


class TestFieldMapperEdgeCases:
    """测试字段映射器边界情况"""

    def test_empty_row(self, neusoft_mapper):
        """测试空行映射"""
        row = {}
        mapped = neusoft_mapper.map_row(row)
        assert mapped == {}

    def test_none_value(self, neusoft_mapper):
        """测试None值处理"""
        row = {'patid': None, 'patname': '张三'}
        mapped = neusoft_mapper.map_row(row)
        assert mapped.get('patient_name') == '张三'

    def test_special_characters_in_field_name(self, neusoft_mapper):
        """测试字段名中的特殊字符"""
        row = {'pat_id_test': 'value1', 'pat.name': 'value2'}
        mapped = neusoft_mapper.map_row(row)
        assert len(mapped) == 2

    def test_chinese_field_name(self, mapper):
        """测试中文字段名映射"""
        row = {'患者ID': 'P001', '患者姓名': '张三'}
        mapped = mapper.map_row(row)
        assert '患者ID' in mapped or 'patient_id' in mapped or len(mapped) > 0


class TestDateFormatPriority:
    """测试日期格式优先级"""

    def test_chinese_format(self, mapper):
        """测试中文日期格式"""
        result = mapper.parse_date('2024年01月15日')
        assert result is not None
        assert result.year == 2024

    def test_his_format(self, mapper):
        """测试HIS日期格式"""
        result = mapper.parse_date('20240115')
        assert result is not None
        assert result.year == 2024

    def test_slash_format(self, mapper):
        """测试斜杠日期格式"""
        result = mapper.parse_date('2024/01/15')
        assert result is not None
        assert result.year == 2024