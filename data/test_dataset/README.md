# 测试数据集说明

本目录包含用于功能测试和演示的模拟数据。

## 文件说明

### test_pathways.yaml
临床路径定义文件，包含3条测试用临床路径：
- TEST-CAP-001: 社区获得性肺炎临床路径（5个节点）
- TEST-APP-002: 急性阑尾炎临床路径（5个节点）
- TEST-CS-003: 计划性剖宫产临床路径（6个节点）

### test_executions.csv
模拟执行记录文件，包含100条记录，覆盖各种节点状态：

**字段说明**：
- patient_id: 患者ID（格式：TEST-Pxxx）
- pathway_id: 路径ID
- node_id: 节点ID
- execution_time: 执行时间（格式：YYYY-MM-DD HH:MM:SS）
- execution_result: 执行结果
  - completed: 按时完成
  - deviation_early: 提前偏离
  - deviation_late: 超时偏离
  - not_started: 未开始
  - missed: 遗漏
- executor: 执行人
- deviation_reason: 偏离原因（仅 deviation_early/deviation_late 有值）

**数据分布**：
- 3个路径 × 16个节点 = 48个理论节点执行
- 实际生成100条记录，部分患者有多条执行
- 覆盖各种执行状态组合

**测试场景**：
- 按时完成：约占60%
- 超时偏离：约占15%
- 提前偏离：约占10%
- 未开始：约占10%
- 遗漏：约占5%

## 使用方法

在代码中加载测试数据：

```python
from data.pathway_loader import PathwayLoader

loader = PathwayLoader()
pathways = loader.load_pathways("data/test_dataset/test_pathways.yaml")
executions = loader.load_executions("data/test_dataset/test_executions.csv")
```