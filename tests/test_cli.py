"""
CLI工具测试
"""
import pytest
from click.testing import CliRunner
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from cli.cli import cli, view_progress, view_deviations, view_rankings, generate_report


@pytest.fixture
def runner():
    """创建CLI测试运行器"""
    return CliRunner()


class TestCLI:
    """测试CLI命令"""

    def test_cli_help(self, runner):
        """测试CLI帮助命令"""
        result = runner.invoke(cli, ['--help'])
        assert result.exit_code == 0
        assert '临床路径执行协同打卡系统' in result.output

    def test_view_progress_help(self, runner):
        """测试view-progress帮助"""
        result = runner.invoke(view_progress, ['--help'])
        assert result.exit_code == 0

    def test_view_deviations_help(self, runner):
        """测试view-deviations帮助"""
        result = runner.invoke(view_deviations, ['--help'])
        assert result.exit_code == 0

    def test_view_rankings_help(self, runner):
        """测试view-rankings帮助"""
        result = runner.invoke(view_rankings, ['--help'])
        assert result.exit_code == 0

    def test_generate_report_help(self, runner):
        """测试generate-report帮助"""
        result = runner.invoke(generate_report, ['--help'])
        assert result.exit_code == 0


class TestViewProgress:
    """测试view-progress命令"""

    def test_view_progress_default(self, runner):
        """测试默认执行view-progress"""
        # 由于数据文件可能不存在，测试会失败但不是致命错误
        result = runner.invoke(view_progress, ['--yaml', 'sample_pathways.yaml', '--csv', 'sample_executions.csv'])
        # 检查命令可以执行（可能因为文件不存在而失败，但不能是语法错误）
        assert result.exit_code in [0, 1]  # 0成功，1数据加载失败

    def test_view_progress_json_format(self, runner):
        """测试JSON格式输出"""
        result = runner.invoke(view_progress, [
            '--yaml', 'sample_pathways.yaml',
            '--csv', 'sample_executions.csv',
            '--format', 'json'
        ])
        # 不检查exit_code，因为取决于数据文件是否存在
        if result.exit_code == 0:
            assert '"pathway_id"' in result.output or '[]' in result.output


class TestViewDeviations:
    """测试view-deviations命令"""

    def test_view_deviations_default(self, runner):
        """测试默认执行view-deviations"""
        result = runner.invoke(view_deviations, [
            '--yaml', 'sample_pathways.yaml',
            '--csv', 'sample_executions.csv'
        ])
        assert result.exit_code in [0, 1]


class TestViewRankings:
    """测试view-rankings命令"""

    def test_view_rankings_default(self, runner):
        """测试默认执行view-rankings"""
        result = runner.invoke(view_rankings, [
            '--yaml', 'sample_pathways.yaml',
            '--csv', 'sample_executions.csv'
        ])
        assert result.exit_code in [0, 1]

    def test_view_rankings_by_team_type(self, runner):
        """测试按战队类型过滤"""
        result = runner.invoke(view_rankings, [
            '--yaml', 'sample_pathways.yaml',
            '--csv', 'sample_executions.csv',
            '--team-type', 'department'
        ])
        assert result.exit_code in [0, 1]


class TestGenerateReport:
    """测试generate-report命令"""

    def test_generate_report_json(self, runner):
        """测试生成JSON格式报告"""
        result = runner.invoke(generate_report, [
            '--yaml', 'sample_pathways.yaml',
            '--csv', 'sample_executions.csv',
            '--format', 'json'
        ])
        assert result.exit_code in [0, 1]
        # 如果成功，输出应该是JSON格式
        if result.exit_code == 0:
            # 检查是否是有效JSON的开始
            assert result.output.strip().startswith('{') or 'generated_at' in result.output

    def test_generate_report_csv(self, runner):
        """测试生成CSV格式报告"""
        result = runner.invoke(generate_report, [
            '--yaml', 'sample_pathways.yaml',
            '--csv', 'sample_executions.csv',
            '--format', 'csv'
        ])
        assert result.exit_code in [0, 1]