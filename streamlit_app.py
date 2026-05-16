"""
临床路径执行协同打卡系统 - Streamlit 多角色仪表盘
主管医生/科室主任/质控办三方各自看到自己节点的完成率，像战队打卡
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
from datetime import datetime
from typing import List, Dict, Any, Optional

from data.pathway_loader import PathwayLoader
from engine.node_status_engine import NodeStatusEngine, NodeStatusResult
from engine.checkpoint_engine import CheckpointEngine, TeamScore
from engine.multi_role_filter import MultiRoleFilter, RoleType, FilterCriteria


@st.cache_data
def load_data():
    """加载并缓存数据"""
    loader = PathwayLoader()
    pathways = loader.load_pathways("data/sample_pathways.yaml")
    executions = loader.load_executions("data/sample_executions.csv")
    return pathways, executions


def get_status_engine(pathways, executions):
    """获取状态引擎"""
    return NodeStatusEngine(pathways)


def get_checkpoint_engine(pathways, executions):
    """获取打卡引擎"""
    return CheckpointEngine(pathways, executions)


def get_filter(pathways):
    """获取多角色过滤器"""
    return MultiRoleFilter(pathways)


def render_sidebar(pathways, executions):
    """渲染侧边栏并返回选择的角色和过滤条件"""
    st.sidebar.title("🗂️ 临床路径打卡")

    # 角色选择
    role_options = {
        "质控办": RoleType.QC,
        "科室主任": RoleType.DEPARTMENT_DIRECTOR,
        "主管医生": RoleType.DOCTOR,
    }
    selected_role_name = st.sidebar.radio("👤 选择角色", list(role_options.keys()))

    role_type = role_options[selected_role_name]

    # 根据角色配置过滤器
    role_filter = MultiRoleFilter()
    role_filter.set_pathways(pathways)

    if role_type == RoleType.DEPARTMENT_DIRECTOR:
        departments = list(
            set(n.department for p in pathways for n in p.nodes if n.department)
        )
        selected_dept = st.sidebar.selectbox("🏥 选择科室", departments)
        role_filter.configure_role(role_type, department=selected_dept)
    elif role_type == RoleType.DOCTOR:
        doctors = list(
            set(
                n.responsible_doctor
                for p in pathways
                for n in p.nodes
                if n.responsible_doctor
            )
        )
        selected_doctor = st.sidebar.selectbox(
            "👨‍⚕️ 选择医生", doctors if doctors else ["未分配"]
        )
        role_filter.configure_role(
            role_type, doctor=selected_doctor if doctors else None
        )
    else:
        selected_dept = None
        selected_doctor = None

    # 筛选条件
    st.sidebar.markdown("---")
    st.sidebar.subheader("🔍 筛选条件")

    # 科室筛选
    all_departments = list(
        set(n.department for p in pathways for n in p.nodes if n.department)
    )
    filter_department = st.sidebar.multiselect(
        "科室", ["全部"] + all_departments, default="全部"
    )

    # 病种筛选
    all_diseases = list(set(p.disease for p in pathways))
    filter_disease = st.sidebar.multiselect(
        "病种", ["全部"] + all_diseases, default="全部"
    )

    # 时间范围
    date_range = st.sidebar.date_input(
        "日期范围", value=(datetime(2024, 3, 1), datetime(2024, 3, 31))
    )
    if len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date = end_date = date_range[0]

    # 构建过滤条件
    criteria = FilterCriteria()
    if "全部" not in filter_department and filter_department:
        criteria.department = filter_department[0]
    if "全部" not in filter_disease and filter_disease:
        criteria.disease = filter_disease[0]

    return role_type, role_filter, criteria, selected_dept, selected_doctor


def render_overview_stats(pathways, executions, role_filter, role_type, criteria):
    """渲染概览统计卡片"""
    st.header("📊 打卡概览")

    status_engine = get_status_engine(pathways, executions)
    checkpoint_engine = get_checkpoint_engine(pathways, executions)

    # 获取过滤后的状态结果
    all_status_results = status_engine.evaluate_all_executions(executions)
    filtered_results = role_filter.filter_status_results(
        all_status_results, role_type, criteria
    )

    if not filtered_results:
        st.info("当前筛选条件下没有数据")
        return

    # 计算统计
    total = len(filtered_results)
    on_time = sum(1 for r in filtered_results if r.status == "on_time")
    early_dev = sum(1 for r in filtered_results if r.status == "early_deviation")
    late_dev = sum(1 for r in filtered_results if r.status == "late_deviation")
    not_started = sum(1 for r in filtered_results if r.status == "not_started")
    missed = sum(1 for r in filtered_results if r.status == "missed")

    completed = on_time + early_dev + late_dev
    completion_rate = completed / total * 100 if total > 0 else 0
    deviation_rate = (early_dev + late_dev) / total * 100 if total > 0 else 0

    # 统计卡片
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("总节点数", total)
    col2.metric("✅ 按时完成", on_time, f"{on_time/total*100:.1f}%")
    col3.metric("⚠️ 提前偏离", early_dev, f"{early_dev/total*100:.1f}%")
    col4.metric("⚠️ 超时偏离", late_dev, f"{late_dev/total*100:.1f}%")
    col5.metric("⏳ 未开始", not_started, f"{not_started/total*100:.1f}%")

    st.markdown("---")

    col6, col7 = st.columns(2)
    col6.metric("📈 完成率", f"{completion_rate:.1f}%")
    col7.metric("📉 偏离率", f"{deviation_rate:.1f}%")


def render_gantt_chart(pathways, executions, role_filter, role_type, criteria):
    """渲染甘特图组件"""
    st.subheader("📅 关卡进度甘特图")

    status_engine = get_status_engine(pathways, executions)
    all_status_results = status_engine.evaluate_all_executions(executions)
    filtered_results = role_filter.filter_status_results(
        all_status_results, role_type, criteria
    )

    if not filtered_results:
        st.info("当前筛选条件下没有数据")
        return

    # 按路径分组展示
    pathway_groups: Dict[str, List[NodeStatusResult]] = {}
    for result in filtered_results:
        if result.pathway_id not in pathway_groups:
            pathway_groups[result.pathway_id] = []
        pathway_groups[result.pathway_id].append(result)

    # 选择路径查看
    selected_pathway = st.selectbox("选择路径", list(pathway_groups.keys()))

    if selected_pathway in pathway_groups:
        results = pathway_groups[selected_pathway]
        pathway = next((p for p in pathways if p.pathway_id == selected_pathway), None)

        if pathway:
            # 构建甘特图数据
            gantt_data = []
            for node in pathway.nodes:
                node_result = next(
                    (r for r in results if r.node_id == node.node_id), None
                )
                status = node_result.status if node_result else "not_started"
                executed_day = node_result.executed_day if node_result else None

                # 颜色映射
                color = {
                    "on_time": "#28a745",  # 绿色
                    "early_deviation": "#ffc107",  # 黄色
                    "late_deviation": "#dc3545",  # 红色
                    "not_started": "#6c757d",  # 灰色
                    "missed": "#dc3545",  # 红色
                }.get(status, "#6c757d")

                gantt_data.append(
                    {
                        "节点": node.name,
                        "状态": status,
                        "计划开始": node.time_window.earliest_offset,
                        "计划结束": node.time_window.latest_offset,
                        "实际执行日": executed_day,
                        "color": color,
                    }
                )

            df = pd.DataFrame(gantt_data)

            # 使用 matplotlib 绘制真正的甘特图
            fig, ax = plt.subplots(figsize=(12, max(4, len(gantt_data) * 0.6)))

            # 颜色映射
            color_map = {
                "on_time": "#28a745",
                "early_deviation": "#ffc107",
                "late_deviation": "#dc3545",
                "not_started": "#6c757d",
                "missed": "#dc3545",
            }

            y_positions = range(len(gantt_data))

            for i, (idx, row) in enumerate(gantt_data):
                bar_color = color_map.get(row["状态"], "#6c757d")

                # 绘制计划时间窗口（灰色背景条）
                window_duration = row["计划结束"] - row["计划开始"]
                ax.barh(
                    i,
                    window_duration,
                    left=row["计划开始"],
                    height=0.5,
                    color="#e9ecef",
                    edgecolor="#dee2e6",
                    linewidth=1,
                )

                # 绘制实际执行时间点（如果已执行）
                if row["实际执行日"] is not None:
                    ax.scatter(
                        row["实际执行日"],
                        i,
                        color=bar_color,
                        s=100,
                        zorder=5,
                        marker="o",
                    )
                    # 如果偏离，绘制一条线连接计划窗口和实际执行点
                    if row["状态"] in ("early_deviation", "late_deviation"):
                        ax.plot(
                            [row["计划开始"], row["实际执行日"]],
                            [i, i],
                            color=bar_color,
                            linewidth=2,
                            linestyle="--",
                            zorder=4,
                        )
                else:
                    # 未开始用虚线圆圈表示
                    ax.scatter(
                        row["计划开始"] + window_duration / 2,
                        i,
                        color="#6c757d",
                        s=80,
                        zorder=5,
                        marker="x",
                        linewidths=2,
                    )

            # 设置Y轴标签
            ax.set_yticks(list(y_positions))
            ax.set_yticklabels([d["节点"] for d in gantt_data])
            ax.invert_yaxis()

            # 设置X轴
            max_day = max(max(d["计划结束"] for d in gantt_data), 30)
            ax.set_xlim(0, max_day + 5)
            ax.set_xlabel("入院后天数 (天)")
            ax.set_ylabel("")

            # 添加图例
            legend_patches = [
                mpatches.Patch(color="#28a745", label="按时完成"),
                mpatches.Patch(color="#ffc107", label="提前偏离"),
                mpatches.Patch(color="#dc3545", label="超时偏离"),
                mpatches.Patch(color="#6c757d", label="未开始/遗漏"),
            ]
            ax.legend(handles=legend_patches, loc="upper right", fontsize=8)

            # 添加网格线
            ax.grid(axis="x", linestyle="--", alpha=0.5)
            ax.set_axisbelow(True)

            plt.title(
                f"临床路径甘特图 - {pathway.name}", fontsize=12, fontweight="bold"
            )
            plt.tight_layout()

            st.pyplot(fig)

            # 详细状态表格
            st.markdown("**节点详细状态**")
            display_df = pd.DataFrame(
                {
                    "节点": [d["节点"] for d in gantt_data],
                    "状态": [d["状态"] for d in gantt_data],
                    "计划窗口": [
                        f"{d['计划开始']}~{d['计划结束']}天" for d in gantt_data
                    ],
                    "实际执行日": [
                        (
                            f"第{d['实际执行日']}天"
                            if d["实际执行日"] is not None
                            else "未执行"
                        )
                        for d in gantt_data
                    ],
                }
            )
            st.dataframe(display_df, use_container_width=True)


def render_team_rankings(pathways, executions, role_filter, role_type):
    """渲染战队排行组件"""
    st.subheader("🏆 战队排行")

    checkpoint_engine = get_checkpoint_engine(pathways, executions)

    # 时间周期切换器
    period_options = {"本周": "week", "本月": "month", "本季": "quarter", "全部": "all"}
    selected_period = st.selectbox(
        "📅 选择时间周期", list(period_options.keys()), index=3
    )

    # 根据时间周期过滤数据
    team_scores = checkpoint_engine.compute_team_scores()

    # 按角色过滤战队
    if role_type == RoleType.QC:
        filtered_teams = team_scores
    elif role_type == RoleType.DEPARTMENT_DIRECTOR:
        dept = list(role_filter.get_accessible_departments(role_type))
        filtered_teams = [
            t
            for t in team_scores
            if t.team_type == "department" and t.team_name in dept
        ]
    else:
        doctor = list(role_filter.get_accessible_doctors(role_type))
        filtered_teams = [
            t for t in team_scores if t.team_type == "doctor" and t.team_name in doctor
        ]

    if not filtered_teams:
        st.info("当前角色没有可查看的战队")
        return

    # 排序
    sorted_teams = sorted(filtered_teams, key=lambda t: t.total_score, reverse=True)

    # 排行表格
    ranking_data = []
    for i, team in enumerate(sorted_teams, 1):
        ranking_data.append(
            {
                "排名": i,
                "战队": team.team_name,
                "类型": {"qc": "质控办", "department": "科室", "doctor": "医生"}.get(
                    team.team_type, team.team_type
                ),
                "总分": team.total_score,
                "完成率": f"{team.completion_rate*100:.1f}%",
                "偏离率": f"{team.deviation_rate*100:.1f}%",
            }
        )

    df = pd.DataFrame(ranking_data)
    st.dataframe(df, use_container_width=True)

    # 柱状图
    chart_data = pd.DataFrame(
        {
            "战队": [t.team_name for t in sorted_teams],
            "总分": [t.total_score for t in sorted_teams],
        }
    )
    st.bar_chart(chart_data, x="战队", y="总分")

    # 详细统计
    with st.expander("📋 详细统计"):
        for team in sorted_teams[:5]:  # 只显示前5
            st.markdown(f"**{team.team_name}** ({team.team_type})")
            stats_col1, stats_col2, stats_col3, stats_col4, stats_col5 = st.columns(5)
            stats_col1.metric("按时", team.on_time_count)
            stats_col2.metric("提前偏离", team.early_deviation_count)
            stats_col3.metric("超时偏离", team.late_deviation_count)
            stats_col4.metric("未开始", team.not_started_count)
            stats_col5.metric("遗漏", team.missed_count)
            st.markdown("---")

    # 点击下钻到科室详情页
    if role_type == RoleType.QC or role_type == RoleType.DEPARTMENT_DIRECTOR:
        st.markdown("---")
        st.markdown("### 🔍 科室详情下钻")
        selected_team_name = st.selectbox(
            "选择战队查看详情",
            [t.team_name for t in sorted_teams if t.team_type == "department"],
            key="team_detail_select",
        )

        if selected_team_name:
            team_detail = next(
                (t for t in sorted_teams if t.team_name == selected_team_name), None
            )
            if team_detail:
                # 显示科室详细信息
                dept_pathways = [
                    p
                    for p in pathways
                    for n in p.nodes
                    if n.department == selected_team_name
                ]
                pathway_names = list(set(p.name for p in dept_pathways))

                col1, col2, col3 = st.columns(3)
                col1.metric("所属战队", team_detail.team_name)
                col2.metric("战队类型", "科室")
                col3.metric("总分", team_detail.total_score)

                col4, col5, col6 = st.columns(3)
                col4.metric("完成率", f"{team_detail.completion_rate*100:.1f}%")
                col5.metric("偏离率", f"{team_detail.deviation_rate*100:.1f}%")
                col6.metric("涉及路径", len(pathway_names))

                st.markdown("**涉及临床路径:**")
                for pn in pathway_names[:5]:  # 最多显示5条
                    st.markdown(f"- {pn}")

                # 该科室各节点执行情况
                st.markdown("**节点执行明细:**")
                node_details = []
                for status_result in checkpoint_engine._status_results:
                    pathway = checkpoint_engine._get_pathway(status_result.pathway_id)
                    if pathway:
                        node = pathway.get_node(status_result.node_id)
                        if node and node.department == selected_team_name:
                            node_details.append(
                                {
                                    "路径": pathway.name,
                                    "节点": node.name,
                                    "状态": status_result.status,
                                    "扣分": status_result.penalty,
                                }
                            )

                if node_details:
                    detail_df = pd.DataFrame(node_details)
                    st.dataframe(detail_df, use_container_width=True)


def render_deviation_list(pathways, executions, role_filter, role_type, criteria):
    """渲染偏离清单及下钻"""
    st.subheader("⚠️ 偏离清单")

    status_engine = get_status_engine(pathways, executions)
    all_status_results = status_engine.evaluate_all_executions(executions)
    filtered_results = role_filter.filter_status_results(
        all_status_results, role_type, criteria
    )

    # 筛选偏离记录
    deviations = [
        r for r in filtered_results if r.status in ("early_deviation", "late_deviation")
    ]

    if not deviations:
        st.success("当前没有偏离记录 🎉")
        return

    # 构建偏离数据
    deviation_data = []
    for result in deviations:
        pathway = next((p for p in pathways if p.pathway_id == result.pathway_id), None)
        node = pathway.get_node(result.node_id) if pathway else None

        deviation_data.append(
            {
                "患者ID": result.patient_id,
                "路径": pathway.name if pathway else result.pathway_id,
                "节点": node.name if node else result.node_id,
                "科室": node.department if node else "-",
                "医生": node.responsible_doctor if node else "-",
                "状态": result.status,
                "执行日": result.executed_day,
                "扣分": result.penalty,
                "执行时间": (
                    result.executed_time.isoformat() if result.executed_time else None
                ),
                "原因": result.deviation_reason or "-",
            }
        )

    df = pd.DataFrame(deviation_data)

    # 显示严重程度筛选
    severity = st.multiselect(
        "偏离类型", ["全部", "early_deviation", "late_deviation"], default=["全部"]
    )

    if "全部" not in severity:
        df = df[df["状态"].isin(severity)]

    # 显示偏离记录
    st.dataframe(
        df[["患者ID", "路径", "节点", "科室", "状态", "执行日", "扣分"]],
        use_container_width=True,
    )

    # 下钻详情
    st.markdown("**🔍 偏离详情（点击查看）**")
    selected_idx = st.selectbox(
        "选择记录查看详情",
        range(len(deviation_data)),
        format_func=lambda i: f"{deviation_data[i]['患者ID']} - {deviation_data[i]['节点']}",
    )

    if selected_idx is not None:
        detail = deviation_data[selected_idx]
        st.markdown(f"### {detail['患者ID']} - {detail['节点']}")
        col1, col2 = st.columns(2)
        col1.markdown(f"**路径:** {detail['路径']}")
        col1.markdown(f"**科室:** {detail['科室']}")
        col1.markdown(f"**医生:** {detail['医生']}")
        col2.markdown(f"**状态:** {detail['状态']}")
        col2.markdown(f"**执行日:** {detail['执行日']}")
        col2.markdown(f"**扣分:** {detail['扣分']}")

        st.markdown(f"**偏离原因:** {detail['原因']}")
        st.markdown("**整改建议:**")
        st.info("请检查执行时间是否在规定时间窗口内，如有特殊情况请在备注中说明。")

        # 执行时间信息
        if detail["执行时间"]:
            st.markdown(f"**实际执行时间:** {detail['执行时间']}")


def render_filters(pathways, executions, role_filter, role_type, criteria):
    """渲染筛选器"""
    st.sidebar.markdown("---")
    st.sidebar.subheader("📌 当前筛选条件")

    if criteria.department:
        st.sidebar.text(f"科室: {criteria.department}")
    if criteria.pathway_id:
        st.sidebar.text(f"路径: {criteria.pathway_id}")

    st.sidebar.text(f"角色: {role_type.value}")


def main():
    """主函数"""
    st.set_page_config(page_title="临床路径打卡系统", page_icon="🏥", layout="wide")

    st.title("🏥 临床路径执行协同打卡系统")
    st.markdown("主管医生/科室主任/质控办三方各自看到自己节点的完成率，像战队打卡")

    # 加载数据
    pathways, executions = load_data()

    # 渲染侧边栏
    role_type, role_filter, criteria, selected_dept, selected_doctor = render_sidebar(
        pathways, executions
    )

    # 主内容区
    tab1, tab2, tab3, tab4 = st.tabs(
        ["📊 打卡概览", "📅 甘特图", "🏆 战队排行", "⚠️ 偏离清单"]
    )

    with tab1:
        render_overview_stats(pathways, executions, role_filter, role_type, criteria)

    with tab2:
        render_gantt_chart(pathways, executions, role_filter, role_type, criteria)

    with tab3:
        render_team_rankings(pathways, executions, role_filter, role_type)

    with tab4:
        render_deviation_list(pathways, executions, role_filter, role_type, criteria)

    # 页脚
    st.markdown("---")
    st.caption(
        "临床路径执行协同打卡系统 v1.0 | 支持临床路径执行偏离打卡、战队排行、多角色视图"
    )


if __name__ == "__main__":
    main()
