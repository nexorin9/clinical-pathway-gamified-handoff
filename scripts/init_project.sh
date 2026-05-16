#!/bin/bash
# 项目初始化脚本 - 一键安装依赖、生成演示数据、启动演示

set -e

echo "=========================================="
echo "临床路径执行协同打卡系统 - 初始化脚本"
echo "=========================================="

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo ""
echo "[1/4] 检查 Python 环境..."
if ! command -v python &> /dev/null; then
    echo "错误: 未找到 Python，请先安装 Python 3.10+"
    exit 1
fi

PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}')
echo "当前 Python 版本: $PYTHON_VERSION"

echo ""
echo "[2/4] 安装依赖..."
cd "$PROJECT_DIR"
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
    echo "依赖安装完成"
else
    echo "警告: 未找到 requirements.txt"
fi

echo ""
echo "[3/4] 生成演示数据..."
if [ -f "scripts/generate_demo_data.py" ]; then
    python scripts/generate_demo_data.py --patients 50 --output data/demo_executions.csv --seed 42
    echo "演示数据生成完成: data/demo_executions.csv"
else
    echo "警告: 未找到数据生成脚本"
fi

echo ""
echo "[4/4] 检查项目结构..."
if [ -f "cli/cli.py" ]; then
    echo "CLI 模块: ✓"
    python -m cli.cli --help > /dev/null 2>&1 && echo "CLI 测试: ✓" || echo "CLI 测试: ✗"
fi

if [ -f "streamlit_app.py" ]; then
    echo "Streamlit 应用: ✓"
fi

if [ -f "data/sample_pathways.yaml" ]; then
    echo "样本路径数据: ✓"
fi

if [ -f "data/sample_executions.csv" ]; then
    echo "样本执行数据: ✓"
fi

echo ""
echo "=========================================="
echo "初始化完成!"
echo "=========================================="
echo ""
echo "快速开始:"
echo "  CLI 工具: python -m cli.cli --help"
echo "  Streamlit: streamlit run streamlit_app.py"
echo "  运行测试: pytest tests/ -v"
echo ""