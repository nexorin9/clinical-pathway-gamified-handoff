"""
临床路径执行协同打卡系统 - CLI工具
提供查看打卡进度、查看偏离清单、查看战队排行、生成报告等命令
"""

import click
import json
import sys
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from data.pathway_loader import PathwayLoader
from data.pathway_schema import Pathway, PathwayNode
from data.execution_schema import NodeExecution
from engine.node_status_engine import NodeStatusEngine, compute_execution_stats
from engine.checkpoint_engine import CheckpointEngine, aggregate_team_score
from engine.multi_role_filter import MultiRoleFilter, RoleType, FilterCriteria


def resolve_data_path(default_yaml: str, default_csv: str) -> tuple:
    """解析数据文件路径，优先使用命令行指定的路径"""
    # 查找默认数据目录
    data_dir = Path(__file__).parent.parent / "data"
    yaml_path = data_dir / default_yaml
    csv_path = data_dir / default_csv
    return str(yaml_path), str(csv_path)


def load_data(yaml_path: str, csv_path: str) -> tuple:
    """加载临床路径和执行记录数据"""
    try:
        loader = PathwayLoader(yaml_path, csv_path)
        pathways, executions = loader.load()
        if loader.warnings:
            click.echo("数据加载警告:", err=True)
            for w in loader.warnings[:5]:
                click.echo(f"  - {w}", err=True)
        return pathways, executions
    except Exception as e:
        click.echo(f"数据加载失败: {e}", err=True)
        sys.exit(1)


def create_checkpoint_engine(
    pathways: List[Pathway], executions: List[NodeExecution]
) -> CheckpointEngine:
    """创建打卡引擎"""
    return CheckpointEngine(pathways, executions)


def create_role_filter(pathways: List[Pathway], role: str) -> tuple:
    """创建角色过滤器和配置角色权限"""
    role_filter = MultiRoleFilter()
    role_filter.set_pathways(pathways)

    role_type = RoleType.QC
    if role == "doctor":
        role_type = RoleType.DOCTOR
    elif role == "director":
        role_type = RoleType.DEPARTMENT_DIRECTOR

    return role_filter, role_type


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """临床路径执行协同打卡系统 - CLI工具"""
    pass


@cli.command()
@click.option("--yaml", default="sample_pathways.yaml", help="临床路径YAML文件路径")
@click.option("--csv", default="sample_executions.csv", help="执行记录CSV文件路径")
@click.option(
    "--role",
    type=click.Choice(["qc", "doctor", "director"]),
    default="qc",
    help="角色类型",
)
@click.option("--department", help="按科室过滤")
@click.option("--disease-type", help="按病种过滤")
@click.option("--doctor", help="按医生过滤")
@click.option(
    "--format", type=click.Choice(["table", "json"]), default="table", help="输出格式"
)
def view_progress(yaml, csv, role, department, disease_type, doctor, format):
    """查看当前打卡进度（完成率/偏离率/未开始）"""
    yaml_path, csv_path = resolve_data_path(yaml, csv)
    pathways, executions = load_data(yaml_path, csv_path)

    engine = create_checkpoint_engine(pathways, executions)
    role_filter, role_type = create_role_filter(pathways, role)

    # 获取所有状态结果
    status_results = engine._status_results

    # 应用角色过滤
    criteria = FilterCriteria(department=department, doctor=doctor)
    filtered_results = role_filter.filter_status_results(
        status_results, role_type, criteria
    )

    # 按路径分组统计
    pathway_stats = {}
    for result in filtered_results:
        p_id = result.pathway_id
        if p_id not in pathway_stats:
            pathway_stats[p_id] = {
                "total": 0,
                "on_time": 0,
                "early_deviation": 0,
                "late_deviation": 0,
                "not_started": 0,
                "missed": 0,
            }
        pathway_stats[p_id]["total"] += 1
        if result.status in pathway_stats[p_id]:
            pathway_stats[p_id][result.status] += 1

    # 获取路径名称
    pathway_names = {p.pathway_id: p.name for p in pathways}

    if format == "json":
        output = []
        for p_id, stats in pathway_stats.items():
            total = stats["total"]
            completed = (
                stats["on_time"] + stats["early_deviation"] + stats["late_deviation"]
            )
            output.append(
                {
                    "pathway_id": p_id,
                    "pathway_name": pathway_names.get(p_id, p_id),
                    "total": total,
                    "completed": completed,
                    "completion_rate": (
                        round(completed / total * 100, 2) if total > 0 else 0
                    ),
                    "deviation_rate": (
                        round(
                            (stats["early_deviation"] + stats["late_deviation"])
                            / total
                            * 100,
                            2,
                        )
                        if total > 0
                        else 0
                    ),
                    "stats": stats,
                }
            )
        click.echo(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        click.echo("\n===== 打卡进度 =====")
        click.echo(
            f"角色: {role} | 科室: {department or '全部'} | 医生: {doctor or '全部'}"
        )
        click.echo("-" * 60)

        for p_id, stats in pathway_stats.items():
            total = stats["total"]
            completed = (
                stats["on_time"] + stats["early_deviation"] + stats["late_deviation"]
            )
            completion_rate = completed / total * 100 if total > 0 else 0
            deviation_rate = (
                (stats["early_deviation"] + stats["late_deviation"]) / total * 100
                if total > 0
                else 0
            )

            pathway_name = pathway_names.get(p_id, p_id)
            click.echo(f"\n路径: {pathway_name} ({p_id})")
            click.echo(f"  总节点: {total}")
            click.echo(f"  完成数: {completed} ({completion_rate:.1f}%)")
            click.echo(
                f"  偏离数: {stats['early_deviation'] + stats['late_deviation']} ({deviation_rate:.1f}%)"
            )
            click.echo(f"  未开始: {stats['not_started']}")
            click.echo(
                f"  按时: {stats['on_time']} | 提前偏离: {stats['early_deviation']} | 超时偏离: {stats['late_deviation']}"
            )

        click.echo("\n" + "=" * 60)


@cli.command()
@click.option("--yaml", default="sample_pathways.yaml", help="临床路径YAML文件路径")
@click.option("--csv", default="sample_executions.csv", help="执行记录CSV文件路径")
@click.option(
    "--role",
    type=click.Choice(["qc", "doctor", "director"]),
    default="qc",
    help="角色类型",
)
@click.option("--department", help="按科室过滤")
@click.option("--from-date", help="开始日期 (YYYY-MM-DD)")
@click.option("--to-date", help="结束日期 (YYYY-MM-DD)")
@click.option(
    "--severity",
    type=click.Choice(["early", "late", "all"]),
    default="all",
    help="偏离严重程度",
)
@click.option(
    "--format", type=click.Choice(["table", "json"]), default="table", help="输出格式"
)
def view_deviations(yaml, csv, role, department, from_date, to_date, severity, format):
    """显示所有偏离节点清单"""
    yaml_path, csv_path = resolve_data_path(yaml, csv)
    pathways, executions = load_data(yaml_path, csv_path)

    engine = create_checkpoint_engine(pathways, executions)
    role_filter, role_type = create_role_filter(pathways, role)

    # 获取所有状态结果
    status_results = engine._status_results

    # 过滤偏离节点
    deviation_statuses = ["early_deviation", "late_deviation"]
    if severity == "early":
        deviation_statuses = ["early_deviation"]
    elif severity == "late":
        deviation_statuses = ["late_deviation"]

    deviations = [r for r in status_results if r.status in deviation_statuses]

    # 应用角色过滤
    criteria = FilterCriteria(department=department)
    filtered_deviations = role_filter.filter_status_results(
        deviations, role_type, criteria
    )

    # 获取路径和节点名称
    pathway_names = {p.pathway_id: p.name for p in pathways}
    node_info = {}
    for p in pathways:
        for n in p.nodes:
            node_info[(p.pathway_id, n.node_id)] = {
                "name": n.name,
                "department": n.department,
            }

    if format == "json":
        output = []
        for d in filtered_deviations:
            p_name = pathway_names.get(d.pathway_id, d.pathway_id)
            n_info = node_info.get((d.pathway_id, d.node_id), {})
            output.append(
                {
                    "patient_id": d.patient_id,
                    "pathway_id": d.pathway_id,
                    "pathway_name": p_name,
                    "node_id": d.node_id,
                    "node_name": n_info.get("name", d.node_id),
                    "department": n_info.get("department", ""),
                    "status": d.status,
                    "executed_day": d.executed_day,
                    "expected_day": d.expected_day,
                    "penalty": d.penalty,
                    "deviation_reason": d.deviation_reason,
                }
            )
        click.echo(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        click.echo("\n===== 偏离节点清单 =====")
        click.echo(
            f"角色: {role} | 科室: {department or '全部'} | 严重程度: {severity}"
        )
        click.echo("-" * 80)

        if not filtered_deviations:
            click.echo("\n没有发现偏离节点")
        else:
            click.echo(f"\n共发现 {len(filtered_deviations)} 个偏离节点:\n")
            click.echo(
                f"{'患者ID':<12} {'路径':<20} {'节点':<15} {'科室':<10} {'状态':<12} {'执行天':<8} {'应执行天':<8} {'扣分':<6}"
            )
            click.echo("-" * 80)

            for d in filtered_deviations:
                p_name = pathway_names.get(d.pathway_id, d.pathway_id)
                n_info = node_info.get((d.pathway_id, d.node_id), {})
                status_display = (
                    "提前偏离" if d.status == "early_deviation" else "超时偏离"
                )
                click.echo(
                    f"{d.patient_id:<12} {p_name[:18]:<20} {n_info.get('name', d.node_id)[:13]:<15} "
                    f"{n_info.get('department', ''):<10} {status_display:<12} "
                    f"{str(d.executed_day):<8} {str(d.expected_day or '-'):<8} {d.penalty:<6}"
                )

                if d.deviation_reason:
                    click.echo(f"  原因: {d.deviation_reason}")
                click.echo("-" * 80)

        click.echo("\n" + "=" * 80)


@cli.command()
@click.option("--yaml", default="sample_pathways.yaml", help="临床路径YAML文件路径")
@click.option("--csv", default="sample_executions.csv", help="执行记录CSV文件路径")
@click.option(
    "--period",
    type=click.Choice(["week", "month", "quarter", "all"]),
    default="all",
    help="时间周期",
)
@click.option(
    "--team-type",
    type=click.Choice(["all", "department", "doctor", "qc"]),
    default="all",
    help="战队类型",
)
@click.option(
    "--format", type=click.Choice(["table", "json"]), default="table", help="输出格式"
)
def view_rankings(yaml, csv, period, team_type, format):
    """显示各战队（科室）打卡得分排行"""
    yaml_path, csv_path = resolve_data_path(yaml, csv)
    pathways, executions = load_data(yaml_path, csv_path)

    engine = create_checkpoint_engine(pathways, executions)
    team_scores = engine.compute_team_scores()

    # 按战队类型过滤
    if team_type != "all":
        filtered_teams = [t for t in team_scores if t.team_type == team_type]
    else:
        filtered_teams = team_scores

    # 按总分排序
    sorted_teams = sorted(filtered_teams, key=lambda t: t.total_score, reverse=True)

    if format == "json":
        output = {
            "period": period,
            "total_teams": len(sorted_teams),
            "rankings": [t.to_dict() for t in sorted_teams],
        }
        click.echo(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        click.echo("\n===== 战队排行 =====")
        click.echo(f"周期: {period} | 战队类型: {team_type}")
        click.echo("-" * 80)

        if not sorted_teams:
            click.echo("\n没有战队数据")
        else:
            click.echo(
                f"\n{'排名':<6} {'战队':<20} {'类型':<12} {'总分':<10} {'完成率':<10} {'偏离率':<10}"
            )
            click.echo("-" * 80)

            for idx, team in enumerate(sorted_teams, 1):
                team_type_display = {
                    "department": "科室",
                    "doctor": "医生",
                    "qc": "质控办",
                }.get(team.team_type, team.team_type)
                click.echo(
                    f"{idx:<6} {team.team_name[:18]:<20} {team_type_display:<12} "
                    f"{team.total_score:<10} {team.completion_rate:.1f}%{'':<6} {team.deviation_rate:.1f}%"
                )

            click.echo("\n" + "-" * 80)
            click.echo(f"共 {len(sorted_teams)} 个战队")
            if sorted_teams:
                top = sorted_teams[0]
                top_type = {"department": "科室", "doctor": "医生", "qc": "质控办"}.get(
                    top.team_type, top.team_type
                )
                click.echo(
                    f"当前领先: {top.team_name} ({top_type}) - 总分 {top.total_score}"
                )

        click.echo("\n" + "=" * 80)


@cli.command()
@click.option("--yaml", default="sample_pathways.yaml", help="临床路径YAML文件路径")
@click.option("--csv", default="sample_executions.csv", help="执行记录CSV文件路径")
@click.option(
    "--role",
    type=click.Choice(["qc", "doctor", "director"]),
    default="qc",
    help="角色类型",
)
@click.option(
    "--format",
    type=click.Choice(["html", "json", "csv"]),
    default="json",
    help="报告格式",
)
@click.option("--output", "-o", help="输出文件路径（默认stdout）")
def generate_report(yaml, csv, role, format, output):
    """生成打卡报告（HTML/JSON/CSV格式）"""
    yaml_path, csv_path = resolve_data_path(yaml, csv)
    pathways, executions = load_data(yaml_path, csv_path)

    engine = create_checkpoint_engine(pathways, executions)
    role_filter, role_type = create_role_filter(pathways, role)

    # 获取所有状态结果
    status_results = engine._status_results

    # 应用角色过滤
    filtered_results = role_filter.filter_status_results(
        status_results, role_type, None
    )

    # 获取战队得分
    team_scores = engine.compute_team_scores()

    # 计算统计数据
    stats = compute_execution_stats(filtered_results)

    # 获取路径名称
    pathway_names = {p.pathway_id: p.name for p in pathways}

    if format == "json":
        report = {
            "generated_at": datetime.now().isoformat(),
            "role": role,
            "summary": stats,
            "pathways": [
                {
                    "pathway_id": pid,
                    "pathway_name": pathway_names.get(pid, pid),
                    "stats": compute_execution_stats(
                        [r for r in filtered_results if r.pathway_id == pid]
                    ),
                }
                for pid in set(r.pathway_id for r in filtered_results)
            ],
            "team_rankings": [
                t.to_dict()
                for t in sorted(team_scores, key=lambda x: x.total_score, reverse=True)
            ],
            "total_patients": len(set(r.patient_id for r in filtered_results)),
        }
        report_json = json.dumps(report, indent=2, ensure_ascii=False)

        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(report_json)
            click.echo(f"报告已生成: {output}")
        else:
            click.echo(report_json)

    elif format == "csv":
        import csv as csv_module
        import io

        output_stream = io.StringIO()
        writer = csv_module.writer(output_stream)

        # 写入表头
        writer.writerow(
            [
                "患者ID",
                "路径ID",
                "路径名称",
                "节点ID",
                "节点名称",
                "科室",
                "状态",
                "执行天数",
                "应执行天数",
                "扣分",
                "偏离原因",
            ]
        )

        for r in filtered_results:
            p_name = pathway_names.get(r.pathway_id, r.pathway_id)
            # 获取节点信息
            node_name = r.node_id
            department = ""
            pathway = next((p for p in pathways if p.pathway_id == r.pathway_id), None)
            if pathway:
                node = pathway.get_node(r.node_id)
                if node:
                    node_name = node.name
                    department = node.department

            writer.writerow(
                [
                    r.patient_id,
                    r.pathway_id,
                    p_name,
                    r.node_id,
                    node_name,
                    department,
                    r.status,
                    r.executed_day,
                    r.expected_day,
                    r.penalty,
                    r.deviation_reason or "",
                ]
            )

        csv_content = output_stream.getvalue()

        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(csv_content)
            click.echo(f"报告已生成: {output}")
        else:
            click.echo(csv_content)

    elif format == "html":
        # 生成HTML报告
        html_template = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>临床路径打卡报告</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        h1 { color: #333; }
        table { border-collapse: collapse; width: 100%; margin: 20px 0; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        th { background-color: #4CAF50; color: white; }
        .summary { background-color: #f9f9f9; padding: 15px; margin: 20px 0; }
        .rankings { margin: 20px 0; }
    </style>
</head>
<body>
    <h1>临床路径执行协同打卡报告</h1>
    <p>生成时间: {generated_at}</p>
    <p>角色: {role}</p>

    <div class="summary">
        <h2>汇总统计</h2>
        <p>总节点数: {total}</p>
        <p>完成数: {completed} ({completion_rate}%)</p>
        <p>偏离数: {deviation} ({deviation_rate}%)</p>
        <p>未开始: {not_started}</p>
        <p>总患者数: {total_patients}</p>
    </div>

    <div class="rankings">
        <h2>战队排行</h2>
        <table>
            <tr>
                <th>排名</th>
                <th>战队</th>
                <th>类型</th>
                <th>总分</th>
                <th>完成率</th>
                <th>偏离率</th>
            </tr>
            {rankings_rows}
        </table>
    </div>
</body>
</html>"""

        # 生成战队排行表格行
        rankings_rows = ""
        sorted_teams = sorted(team_scores, key=lambda t: t.total_score, reverse=True)
        for idx, team in enumerate(sorted_teams[:10], 1):
            rankings_rows += f"""<tr>
                <td>{idx}</td>
                <td>{team.team_name}</td>
                <td>{team.team_type}</td>
                <td>{team.total_score}</td>
                <td>{team.completion_rate:.1f}%</td>
                <td>{team.deviation_rate:.1f}%</td>
            </tr>"""

        html_content = html_template.format(
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            role=role,
            total=stats["total"],
            completed=stats["on_time"]
            + stats["early_deviation"]
            + stats["late_deviation"],
            completion_rate=stats["completion_rate"],
            deviation=stats["early_deviation"] + stats["late_deviation"],
            deviation_rate=stats["deviation_rate"],
            not_started=stats["not_started"],
            total_patients=len(set(r.patient_id for r in filtered_results)),
            rankings_rows=rankings_rows,
        )

        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(html_content)
            click.echo(f"报告已生成: {output}")
        else:
            click.echo(html_content)


if __name__ == "__main__":
    cli()
