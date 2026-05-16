# 临床路径执行协同打卡系统 - 用户指南

## 概述

临床路径执行协同打卡系统（Clinical Pathway Gamified Handoff）将临床路径执行偏离做成关卡打卡游戏，主管医生/科室主任/质控办三方各自看到自己节点的完成率，像战队打卡。

## 安装

### 环境要求

- Python 3.9+
- pip

### 安装步骤

```bash
# 进入项目目录
cd clinical-pathway-gamified-handoff

# 安装依赖
pip install -r requirements.txt

# 验证安装
python -m cli.cli --version
```

## 快速开始

```bash
# 查看打卡进度（默认质控办角色）
python -m cli.cli view-progress

# 查看打卡进度（科室主任角色）
python -m cli.cli view-progress --role director --department 内科

# 查看偏离清单
python -m cli.cli view-deviations

# 查看战队排行
python -m cli.cli view-rankings

# 生成报告
python -m cli.cli generate-report --format json
```

## 命令详解

### view-progress - 查看打卡进度

显示各临床路径的打卡进度，包括完成率、偏离率等统计信息。

```bash
python -m cli.cli view-progress [选项]
```

**选项：**

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `--yaml` | 临床路径YAML文件路径 | sample_pathways.yaml |
| `--csv` | 执行记录CSV文件路径 | sample_executions.csv |
| `--role` | 角色类型 | qc |
| `--department` | 按科室过滤 | 全部 |
| `--disease-type` | 按病种过滤 | 全部 |
| `--doctor` | 按医生过滤 | 全部 |
| `--format` | 输出格式（table/json） | table |

**角色类型：**

- `qc`：质控办（可查看全部数据）
- `director`：科室主任（只可查看本科室数据）
- `doctor`：主管医生（只可查看本人数据）

**示例：**

```bash
# 质控办查看所有数据
python -m cli.cli view-progress

# 科室主任查看本科室数据
python -m cli.cli view-progress --role director --department 内科

# 按病种过滤，输出JSON格式
python -m cli.cli view-progress --disease-type 社区获得性肺炎 --format json

# 按医生过滤
python -m cli.cli view-progress --role doctor --doctor 张医生
```

### view-deviations - 查看偏离清单

显示所有执行偏离的节点清单，支持按严重程度和时间范围过滤。

```bash
python -m cli.cli view-deviations [选项]
```

**选项：**

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `--yaml` | 临床路径YAML文件路径 | sample_pathways.yaml |
| `--csv` | 执行记录CSV文件路径 | sample_executions.csv |
| `--role` | 角色类型 | qc |
| `--department` | 按科室过滤 | 全部 |
| `--from-date` | 开始日期 (YYYY-MM-DD) | 全部 |
| `--to-date` | 结束日期 (YYYY-MM-DD) | 全部 |
| `--severity` | 偏离严重程度（early/late/all） | all |
| `--format` | 输出格式（table/json） | table |

**严重程度：**

- `early`：提前偏离（比计划时间提前执行）
- `late`：超时偏离（比计划时间延后执行）
- `all`：所有偏离

**示例：**

```bash
# 查看所有偏离
python -m cli.cli view-deviations

# 只看超时偏离
python -m cli.cli view-deviations --severity late

# 查看特定科室的偏离
python -m cli.cli view-deviations --department 内科 --severity all

# 输出JSON格式
python -m cli.cli view-deviations --format json
```

### view-rankings - 查看战队排行

显示各战队（科室/医生/质控办）的打卡得分排行。

```bash
python -m cli.cli view-rankings [选项]
```

**选项：**

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `--yaml` | 临床路径YAML文件路径 | sample_pathways.yaml |
| `--csv` | 执行记录CSV文件路径 | sample_executions.csv |
| `--period` | 时间周期（week/month/quarter/all） | all |
| `--team-type` | 战队类型（all/department/doctor/qc） | all |
| `--format` | 输出格式（table/json） | table |

**时间周期：**

- `week`：本周
- `month`：本月
- `quarter`：本季度
- `all`：全部时间

**战队类型：**

- `all`：所有战队
- `department`：按科室统计
- `doctor`：按医生统计
- `qc`：质控办统计

**示例：**

```bash
# 查看所有战队排行
python -m cli.cli view-rankings

# 只看科室战队
python -m cli.cli view-rankings --team-type department

# 查看本季度排行
python -m cli.cli view-rankings --period quarter

# 输出JSON格式
python -m cli.cli view-rankings --format json
```

### generate-report - 生成报告

生成打卡报告，支持多种格式输出。

```bash
python -m cli.cli generate-report [选项]
```

**选项：**

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `--yaml` | 临床路径YAML文件路径 | sample_pathways.yaml |
| `--csv` | 执行记录CSV文件路径 | sample_executions.csv |
| `--role` | 角色类型 | qc |
| `--format` | 报告格式（html/json/csv） | json |
| `--output` | 输出文件路径（默认stdout） | - |

**报告格式：**

- `json`：JSON格式，适合程序处理
- `csv`：CSV格式，适合Excel分析
- `html`：HTML格式，适合浏览器查看

**示例：**

```bash
# 生成JSON报告到文件
python -m cli.cli generate-report --format json --output report.json

# 生成HTML报告
python -m cli.cli generate-report --format html --output report.html

# 生成CSV报告
python -m cli.cli generate-report --format csv --output report.csv

# 输出到stdout
python -m cli.cli generate-report --format json
```

## 数据格式

### 临床路径YAML格式

```yaml
pathway_id: "CAP-001"
name: "社区获得性肺炎"
disease_code: "J18"
nodes:
  - node_id: "CAP-1"
    name: "入院评估"
    type: "assessment"
    department: "呼吸内科"
    earliest_offset: 0
    latest_offset: 0
    penalty: 0
```

### 执行记录CSV格式

```csv
patient_id,pathway_id,node_id,execution_time,execution_result,executor
P001,CAP-001,CAP-1,2024-01-01,completed,张三
P001,CAP-001,CAP-2,2024-01-01,completed,张三
P001,CAP-001,CAP-3,2024-01-03,late_deviation,张三
```

**执行结果枚举：**

- `completed`：按时完成
- `early_deviation`：提前偏离
- `late_deviation`：超时偏离
- `not_started`：未开始
- `missed`：遗漏

## 故障排查

### 常见问题

**Q: 运行CLI命令时提示 `ModuleNotFoundError`**

```bash
# 确保在项目根目录运行
cd clinical-pathway-gamified-handoff
python -m cli.cli --help
```

**Q: 数据加载失败**

检查 YAML 和 CSV 文件路径是否正确，以及文件格式是否符合规范。

**Q: 角色过滤后没有数据**

科室主任和主管医生角色默认没有数据访问权限（需要额外配置 allowed 列表）。建议先用质控办角色测试：

```bash
python -m cli.cli view-progress --role qc
```

### 日志级别调整

如需调试，可设置环境变量 `LOG_LEVEL`：

```bash
export LOG_LEVEL=DEBUG  # Linux/Mac
set LOG_LEVEL=DEBUG     # Windows
python -m cli.cli view-progress
```

## 技术架构

```
clinical-pathway-gamified-handoff/
├── cli/                    # CLI工具
│   └── cli.py              # 主入口
├── data/                   # 数据层
│   ├── pathway_loader.py   # 数据加载器
│   ├── pathway_schema.py   # 路径数据模型
│   └── execution_schema.py # 执行记录模型
├── engine/                 # 引擎层
│   ├── node_status_engine.py      # 节点状态引擎
│   ├── checkpoint_engine.py      # 打卡引擎
│   └── multi_role_filter.py      # 多角色过滤
├── config/                 # 配置层
│   ├── field_mapping.yaml  # 字段映射
│   └── config_manager.py  # 配置管理
├── utils/                  # 工具层
│   ├── field_mapper.py    # 字段映射器
│   ├── logger.py          # 日志管理
│   └── exporter.py        # 数据导出
└── tests/                  # 测试
```

## 联系方式

如有问题或建议，请通过项目 Issues 页面反馈。