# 临床路径执行协同打卡系统

把临床路径执行偏离做成关卡打卡游戏，主管医生/科室主任/质控办三方各自看到自己节点的完成率，像战队打卡。

## 项目简介

Clinical-Pathway-Gamified-Handoff 是一个将临床路径执行监督游戏化的工具。通过关卡打卡机制，让医疗团队以战队形式协同完成路径任务，提升执行率和合规性。

## 核心功能

- **关卡打卡引擎**：将临床路径节点转化为可打卡的关卡，支持按时/超时/偏离状态判定
- **战队评分系统**：主管医生、科室主任、质控办三角色各自积分汇聚成战队总分
- **多角色仪表盘**：Streamlit 可视化界面，支持角色切换和数据过滤
- **CLI 工具**：命令行查看进度、偏离清单、战队排行、生成报告

## 技术架构

- **规则引擎**：Python（字段映射 + 状态判断 + 评分计算）
- **前端**：React（棋盘界面）+ Streamlit（仪表盘）
- **CLI**：Click 框架
- **数据**：YAML 路径定义 + CSV 执行记录

### 系统架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLI 工具层                                 │
│  view-progress | view-deviations | view-rankings | generate-report│
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Streamlit 仪表盘                            │
│   角色切换 │ 甘特图 │ 战队排行 │ 偏离清单                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       引擎层                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐      │
│  │ NodeStatus   │  │ Checkpoint   │  │ MultiRoleFilter   │      │
│  │ Engine       │  │ Engine       │  │                  │      │
│  └──────────────┘  └──────────────┘  └──────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       数据层                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐      │
│  │ PathwayLoader│  │ FieldMapper  │  │ ConfigManager    │      │
│  └──────────────┘  └──────────────┘  └──────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   YAML/CSV 数据文件                              │
│  pathway_definitions │ execution_records │ config               │
└─────────────────────────────────────────────────────────────────┘
```

### 核心模块说明

| 模块 | 文件 | 功能 |
|------|------|------|
| 数据模型 | `data/pathway_schema.py` | 临床路径数据结构定义 |
| 执行记录 | `data/execution_schema.py` | 节点执行记录数据模型 |
| 数据加载 | `data/pathway_loader.py` | YAML/CSV 数据加载与验证 |
| 节点状态引擎 | `engine/node_status_engine.py` | 时间窗口判断与状态计算 |
| 打卡引擎 | `engine/checkpoint_engine.py` | 关卡完成率与战队评分 |
| 多角色过滤 | `engine/multi_role_filter.py` | 角色权限与数据过滤 |
| 字段映射 | `utils/field_mapper.py` | HIS 字段名标准化 |
| 配置管理 | `config/config_manager.py` | YAML 配置加载与热更新 |
| 日志 | `utils/logger.py` | 统一日志管理 |
| 数据导出 | `utils/exporter.py` | CSV/JSON/Excel 导出 |

### API 参考

#### PathwayLoader

```python
from data.pathway_loader import PathwayLoader

loader = PathwayLoader(pathways_yaml, executions_csv)
pathways = loader.load_pathways()      # 加载路径定义
executions = loader.load_executions()  # 加载执行记录
```

#### NodeStatusEngine

```python
from engine.node_status_engine import NodeStatusEngine

engine = NodeStatusEngine(pathways, executions)
results = engine.evaluate_all_executions()
stats = engine.compute_execution_stats(results)
```

#### CheckpointEngine

```python
from engine.checkpoint_engine import CheckpointEngine

engine = CheckpointEngine(results)
scores = engine.compute_team_scores()  # 计算战队得分
rankings = engine.aggregate_team_score(scores)
```

#### MultiRoleFilter

```python
from engine.multi_role_filter import MultiRoleFilter, RoleType, create_filter_for_role

filter_qc = create_filter_for_role(RoleType.QC)
filtered = filter_qc.filter_status_results(results)
```

### CLI 命令

```bash
# 查看打卡进度
python -m cli.cli view-progress --role qc --format json

# 查看偏离清单
python -m cli.cli view-deviations --role qc --format json

# 查看战队排行
python -m cli.cli view-rankings --period month --format table

# 生成报告
python -m cli.cli generate-report --format html --output report.html
```

### 角色权限说明

| 角色 | 可见范围 | 说明 |
|------|----------|------|
| 质控办 (QC) | 全部数据 | 可查看全院所有路径、科室、医生的执行情况 |
| 科室主任 | 本科室数据 | 可查看本科室成员的执行数据和战队得分 |
| 主管医生 | 本人数据 | 仅可查看本人负责患者的路径执行进度 |

## 使用场景

- 质控办：监控全院临床路径执行情况，发现偏离及时干预
- 科室主任：查看本科室战队得分排名，督促下属按时完成节点
- 主管医生：追踪本人负责患者的路径执行进度

## 数据格式

### 临床路径 YAML 格式

```yaml
pathways:
  - id: pathway_001
    name: 社区获得性肺炎
    disease_code: J18
    nodes:
      - id: node_001
        name: 入院评估
        type: assessment
        department: respiratory
        time_window:
          earliest_offset: 0
          latest_offset: 1
```

### 执行记录 CSV 格式

```csv
patient_id,pathway_id,node_id,execution_time,execution_result,executor
P001,pathway_001,node_001,2024-01-01 10:00,completed,Dr.Wang
```

## 贡献指南

欢迎提交 Pull Request 或 Issue！

### 开发环境设置

```bash
# 克隆仓库
git clone <repo-url>
cd clinical-pathway-gamified-handoff

# 安装依赖
pip install -r requirements.txt

# 运行测试
pytest tests/ -v

# 代码格式化
black .

# 类型检查
mypy .
```

### 代码规范

- 遵循 PEP 8 规范
- 使用 type hints
- 所有新功能需要添加单元测试
- 更新本文档（如有必要）

### 分支策略

- `main`: 主分支，保持稳定
- `develop`: 开发分支
- Feature branches: `feature/xxx`
- Bugfix branches: `bugfix/xxx`

## 许可证

本项目采用 MIT 许可证。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |