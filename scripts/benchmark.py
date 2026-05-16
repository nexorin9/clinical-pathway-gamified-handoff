#!/usr/bin/env python3
"""
性能基准测试脚本
对核心模块（loader、engine）进行性能基准测试
确保大数据量（10000+记录）下响应时间可接受（<5秒）
"""

import argparse
import time
import sys
import random
import csv
import tracemalloc
from pathlib import Path
from datetime import datetime, timedelta

# 确保项目根目录在 sys.path 中
_project_root = Path(__file__).parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# 数据文件路径（相对于项目根目录）
_data_dir = _project_root / "data"

from data.pathway_loader import PathwayLoader, load_pathways, load_executions
from engine.node_status_engine import NodeStatusEngine, compute_execution_stats
from engine.checkpoint_engine import CheckpointEngine
from engine.multi_role_filter import MultiRoleFilter, RoleType
from scripts.generate_demo_data import generate_execution_records


def measure_time(func, *args, **kwargs):
    """测量函数执行时间"""
    start = time.perf_counter()
    result = func(*args, **kwargs)
    elapsed = time.perf_counter() - start
    return result, elapsed


def measure_memory(func, *args, **kwargs):
    """测量函数内存使用"""
    tracemalloc.start()
    start_mem = tracemalloc.get_traced_memory()[0]
    result = func(*args, **kwargs)
    current_mem = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return result, current_mem - start_mem


def benchmark_load_pathways(yaml_path, iterations=5):
    """测试路径加载性能"""
    print("\n=== 路径加载性能测试 (PathwayLoader) ===")

    # 转换为绝对路径（如果传入的是相对路径）
    yaml_path = str(Path(yaml_path).resolve() if not Path(yaml_path).is_absolute() else yaml_path)
    csv_path = str(_data_dir / "sample_executions.csv")

    times = []
    for i in range(iterations):
        loader = PathwayLoader(yaml_path, csv_path)
        _, elapsed = measure_time(loader.load)
        times.append(elapsed)
        print(f"  迭代 {i+1}: {elapsed*1000:.2f}ms")

    avg_time = sum(times) / len(times)
    print(f"  平均时间: {avg_time*1000:.2f}ms")
    print(f"  最小时间: {min(times)*1000:.2f}ms")
    print(f"  最大时间: {max(times)*1000:.2f}ms")
    return avg_time


def benchmark_load_executions(csv_path, iterations=5):
    """测试执行记录加载性能"""
    print("\n=== 执行记录加载性能测试 ===")

    times = []
    for i in range(iterations):
        _, elapsed = measure_time(load_executions, csv_path)
        times.append(elapsed)
        print(f"  迭代 {i+1}: {elapsed*1000:.2f}ms")

    avg_time = sum(times) / len(times)
    print(f"  平均时间: {avg_time*1000:.2f}ms")
    print(f"  最小时间: {min(times)*1000:.2f}ms")
    print(f"  最大时间: {max(times)*1000:.2f}ms")
    return avg_time


def benchmark_node_status_engine(pathways, executions, iterations=5):
    """测试节点状态引擎性能"""
    print("\n=== 节点状态引擎性能测试 ===")

    engine = NodeStatusEngine(pathways)
    times = []

    for i in range(iterations):
        _, elapsed = measure_time(engine.evaluate_all_executions, executions)
        times.append(elapsed)
        print(f"  迭代 {i+1}: {elapsed*1000:.2f}ms")

    avg_time = sum(times) / len(times)
    print(f"  平均时间: {avg_time*1000:.2f}ms")
    print(f"  最小时间: {min(times)*1000:.2f}ms")
    print(f"  最大时间: {max(times)*1000:.2f}ms")
    return avg_time


def benchmark_checkpoint_engine(pathways, executions, iterations=5):
    """测试打卡引擎性能"""
    print("\n=== 打卡引擎性能测试 ===")

    engine = CheckpointEngine(pathways, executions)
    times = []

    for i in range(iterations):
        _, elapsed = measure_time(engine.get_checkpoint_results)
        times.append(elapsed)
        print(f"  迭代 {i+1}: {elapsed*1000:.2f}ms")

    avg_time = sum(times) / len(times)
    print(f"  平均时间: {avg_time*1000:.2f}ms")
    print(f"  最小时间: {min(times)*1000:.2f}ms")
    print(f"  最大时间: {max(times)*1000:.2f}ms")
    return avg_time


def benchmark_multi_role_filter(pathways, executions, iterations=5):
    """测试多角色过滤器性能"""
    print("\n=== 多角色过滤器性能测试 ===")

    engine = CheckpointEngine(pathways, executions)
    status_results = engine.get_checkpoint_results()

    filter_qc = MultiRoleFilter()
    filter_qc.configure_role(RoleType.QC, can_view_all=True)

    times = []

    for i in range(iterations):
        _, elapsed = measure_time(filter_qc.filter_status_results, status_results, RoleType.QC)
        times.append(elapsed)
        print(f"  迭代 {i+1}: {elapsed*1000:.2f}ms")

    avg_time = sum(times) / len(times)
    print(f"  平均时间: {avg_time*1000:.2f}ms")
    print(f"  最小时间: {min(times)*1000:.2f}ms")
    print(f"  最大时间: {max(times)*1000:.2f}ms")
    return avg_time


def benchmark_large_dataset(yaml_path, large_csv_path, num_patients=200):
    """测试大数据集性能"""
    print(f"\n=== 大数据集性能测试 ({num_patients} 患者) ===")

    # 生成大数据集
    print(f"  生成 {num_patients} 患者数据...")
    pathways, _ = load_pathways(yaml_path)
    records = generate_execution_records(pathways, num_patients=num_patients)

    # 写入临时CSV
    temp_csv = _data_dir / "temp_benchmark.csv"
    with open(temp_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'patient_id', 'pathway_id', 'node_id', 'execution_time',
            'execution_result', 'executor', 'department', 'deviation_reason'
        ])
        writer.writeheader()
        writer.writerows(records)

    print(f"  生成 {len(records)} 条记录")

    # 加载大数据集
    print("  测试加载性能...")
    loader = PathwayLoader(yaml_path, str(temp_csv))
    _, load_time = measure_time(loader.load)
    print(f"  加载时间: {load_time*1000:.2f}ms ({len(records)} 条记录)")

    pathways, executions = loader.load()

    # 节点状态引擎
    print("  测试节点状态引擎...")
    engine = NodeStatusEngine(pathways)
    _, status_time = measure_time(engine.evaluate_all_executions, executions)
    print(f"  状态评估时间: {status_time*1000:.2f}ms ({len(executions)} 条记录)")

    # 打卡引擎
    print("  测试打卡引擎...")
    checkpoint_engine = CheckpointEngine(pathways, executions)
    _, checkpoint_time = measure_time(checkpoint_engine.get_checkpoint_results)
    print(f"  打卡引擎时间: {checkpoint_time*1000:.2f}ms")

    # 战队得分计算
    print("  测试战队得分计算...")
    _, team_time = measure_time(checkpoint_engine.compute_team_scores)
    print(f"  战队得分时间: {team_time*1000:.2f}ms")

    # 清理临时文件
    if temp_csv.exists():
        temp_csv.unlink()

    return {
        "load_time": load_time,
        "status_time": status_time,
        "checkpoint_time": checkpoint_time,
        "team_time": team_time
    }


def print_summary(results):
    """打印性能测试结果汇总"""
    print("\n" + "="*60)
    print("性能基准测试结果汇总")
    print("="*60)

    thresholds = {
        "load_pathways": 1.0,      # 1秒
        "load_executions": 2.0,    # 2秒
        "node_status_engine": 5.0, # 5秒
        "checkpoint_engine": 5.0,  # 5秒
        "multi_role_filter": 2.0,  # 2秒
    }

    for name, time_val in results.items():
        threshold = thresholds.get(name, 5.0)
        status = "✓ 通过" if time_val < threshold else "✗ 超过阈值"
        print(f"  {name}: {time_val*1000:.2f}ms (阈值: {threshold*1000:.0f}ms) {status}")

    print("="*60)


def main():
    parser = argparse.ArgumentParser(description='性能基准测试')
    parser.add_argument('--pathways', type=str,
                        default='data/sample_pathways.yaml',
                        help='临床路径YAML文件路径')
    parser.add_argument('--executions', type=str,
                        default='data/sample_executions.csv',
                        help='执行记录CSV文件路径')
    parser.add_argument('--large-test', action='store_true',
                        help='运行大数据集测试')
    parser.add_argument('--patients', type=int, default=200,
                        help='大数据集测试的患者数量')
    parser.add_argument('--iterations', type=int, default=5,
                        help='每个测试的迭代次数')

    args = parser.parse_args()

    print("="*60)
    print("临床路径关卡打卡系统 - 性能基准测试")
    print("="*60)
    print(f"路径文件: {args.pathways}")
    print(f"执行记录: {args.executions}")
    print(f"迭代次数: {args.iterations}")

    results = {}

    try:
        # 转换为绝对路径
        yaml_path = str(Path(args.pathways).resolve())
        csv_path = str(_data_dir / "sample_executions.csv")

        # 基础性能测试
        results["load_pathways"] = benchmark_load_pathways(yaml_path, args.iterations)

        if Path(csv_path).exists():
            results["load_executions"] = benchmark_load_executions(csv_path, args.iterations)
        else:
            print(f"\n警告: 执行记录文件 {csv_path} 不存在，跳过该测试")

        # 加载数据用于引擎测试
        loader = PathwayLoader(yaml_path, csv_path)
        if Path(csv_path).exists():
            pathways, executions = loader.load()

            results["node_status_engine"] = benchmark_node_status_engine(pathways, executions, args.iterations)
            results["checkpoint_engine"] = benchmark_checkpoint_engine(pathways, executions, args.iterations)
            results["multi_role_filter"] = benchmark_multi_role_filter(pathways, executions, args.iterations)

        # 大数据集测试
        if args.large_test:
            large_results = benchmark_large_dataset(yaml_path, csv_path, args.patients)
            results.update(large_results)

        print_summary(results)

        # 输出结论
        all_passed = True
        for name, time_val in results.items():
            threshold_map = {
                "load_pathways": 1.0, "load_executions": 2.0,
                "node_status_engine": 5.0, "checkpoint_engine": 5.0,
                "multi_role_filter": 2.0,
                "load_time": 5.0, "status_time": 10.0,
                "checkpoint_time": 10.0, "team_time": 10.0
            }
            threshold = threshold_map.get(name, 5.0)
            if time_val >= threshold:
                all_passed = False

        if all_passed:
            print("\n结论: 所有性能测试通过 ✓")
            return 0
        else:
            print("\n结论: 部分性能测试未通过，建议优化")
            return 1

    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())