#!/usr/bin/env python3
"""
演示数据生成脚本
根据配置的临床路径自动生成大规模模拟数据（1000+条执行记录）
用于压力测试和演示
"""

import argparse
import random
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 确保项目根目录在 sys.path 中
_project_root = Path(__file__).parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from data.pathway_loader import load_pathways


def generate_random_date(base_date, offset_days, variance=0.5):
    """生成带随机偏移的日期"""
    offset = int(offset_days + random.gauss(0, variance))
    return base_date + timedelta(days=offset)


def generate_execution_records(pathways, num_patients=100, output_path=None):
    """
    生成模拟执行记录

    Args:
        pathways: 临床路径列表
        num_patients: 每个路径生成的模拟患者数量
        output_path: 输出CSV路径（可选）

    Returns:
        list: 执行记录列表
    """
    records = []

    # 基础日期（用于生成时间序列）
    base_date = datetime.now() - timedelta(days=90)  # 90天内的数据

    status_weights = {
        'completed': 0.65,       # 按时完成 65%
        'deviation_late': 0.12,  # 超时偏离 12%
        'deviation_early': 0.08, # 提前偏离 8%
        'not_started': 0.10,     # 未开始 10%
        'missed': 0.05           # 遗漏 5%
    }
    status_choices = list(status_weights.keys())
    status_weights_list = [status_weights[s] for s in status_choices]

    doctors = [
        '张伟', '李娜', '王芳', '刘洋', '陈静',
        '赵强', '周敏', '吴昊', '郑鹏', '孙丽',
        '黄建国', '林秀英', '马超', '胡平', '高峰'
    ]

    departments = ['呼吸内科', '普外科', '产科', '感染科', '急诊科']

    for pathway in pathways:
        pathway_id = pathway.pathway_id
        nodes = pathway.nodes  # nodes 是 PathwayNode 对象列表

        # 为每个路径生成 num_patients 个患者
        for patient_idx in range(num_patients):
            patient_id = f"P{pathway_id.replace('CP-', '')}-{patient_idx + 1:04d}"

            # 入院日期有一定跨度
            admission_days = random.randint(0, 60)
            admission_date = base_date + timedelta(days=admission_days)

            for node in nodes:
                node_id = node.node_id
                time_window = node.time_window
                earliest = time_window.earliest_offset if time_window else 0
                latest = time_window.latest_offset if time_window else 7

                # 根据时间窗口和权重决定执行状态
                status = random.choices(status_choices, weights=status_weights_list)[0]

                # 根据状态生成执行时间
                if status == 'completed':
                    # 按时完成：在[earliest, latest]区间内
                    executed_day = random.randint(earliest, latest) if earliest <= latest else earliest
                elif status == 'deviation_late':
                    # 超时完成：晚于latest
                    executed_day = latest + random.randint(1, 3)
                elif status == 'deviation_early':
                    # 提前完成：早于earliest
                    executed_day = max(0, earliest - random.randint(1, 2))
                elif status == 'not_started':
                    # 未开始：时间窗口尚未到达（当前还未到执行时间）
                    # 基于最新时间窗口往后延伸
                    executed_day = latest + random.randint(1, 5)
                else:  # missed
                    # 遗漏：完全错过
                    executed_day = latest + random.randint(3, 7)

                execution_time = admission_date + timedelta(days=executed_day)

                # 选择执行医生（来自该科室的医生）
                department = node.department if node.department else random.choice(departments)
                executor = random.choice(doctors)

                # 偏离原因（仅偏离状态有）
                deviation_reason = ""
                if status in ('deviation_late', 'deviation_early'):
                    if status == 'deviation_late':
                        deviation_reason = random.choice([
                            "患者合并其他疾病需先处理",
                            "检查设备故障延迟",
                            "患者家属要求延迟",
                            "药品缺货等待调配",
                            "手术室资源紧张"
                        ])
                    else:
                        deviation_reason = random.choice([
                            "患者主动要求提前",
                            "病情进展迅速提前干预",
                            "医生判断提前执行",
                            "床位紧张提前出院",
                            "患者自行离院"
                        ])

                records.append({
                    'patient_id': patient_id,
                    'pathway_id': pathway_id,
                    'node_id': node_id,
                    'execution_time': execution_time.strftime('%Y-%m-%d %H:%M:%S'),
                    'execution_result': status,
                    'executor': executor,
                    'department': department,
                    'deviation_reason': deviation_reason
                })

    # 打乱顺序模拟真实数据
    random.shuffle(records)

    # 输出到CSV（如果指定）
    if output_path:
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'patient_id', 'pathway_id', 'node_id', 'execution_time',
                'execution_result', 'executor', 'department', 'deviation_reason'
            ])
            writer.writeheader()
            writer.writerows(records)

        print(f"已生成 {len(records)} 条执行记录到: {output_file}")

    return records


def main():
    parser = argparse.ArgumentParser(description='生成演示数据')
    parser.add_argument('--pathways', type=str,
                        default='data/sample_pathways.yaml',
                        help='临床路径YAML文件路径')
    parser.add_argument('--output', '-o', type=str,
                        default='data/demo_executions.csv',
                        help='输出CSV文件路径')
    parser.add_argument('--patients', '-n', type=int, default=50,
                        help='每个路径生成的模拟患者数量（默认50，总共约150+患者）')
    parser.add_argument('--seed', '-s', type=int, default=42,
                        help='随机种子（用于复现）')

    args = parser.parse_args()

    # 设置随机种子
    random.seed(args.seed)
    print(f"随机种子: {args.seed}")

    # 加载临床路径
    pathways_data, _ = load_pathways(args.pathways)
    # 保持为 Pathway 对象列表
    print(f"已加载 {len(pathways_data)} 条临床路径")

    # 生成数据
    records = generate_execution_records(
        pathways_data,
        num_patients=args.patients,
        output_path=args.output
    )

    # 统计信息
    total = len(records)
    status_counts = {}
    for r in records:
        status_counts[r['execution_result']] = status_counts.get(r['execution_result'], 0) + 1

    print(f"\n数据统计:")
    print(f"  总记录数: {total}")
    print(f"  预计患者数: {total // 5}")  # 约5个节点/人
    for status, count in sorted(status_counts.items()):
        pct = count / total * 100
        print(f"  {status}: {count} ({pct:.1f}%)")


if __name__ == '__main__':
    main()