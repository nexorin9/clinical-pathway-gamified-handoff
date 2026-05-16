"""Logger模块测试"""
import pytest
import tempfile
import os
from pathlib import Path

from utils.logger import Logger, setup_global_exception_handler, get_logger


class TestLogger:
    """Logger类测试"""

    def test_get_logger_creates_instance(self):
        """测试获取logger实例"""
        logger = Logger.get_logger("test_logger_1")
        assert logger is not None
        assert logger.name == "test_logger_1"

    def test_get_logger_returns_same_instance(self):
        """测试单例模式返回同一实例"""
        logger1 = Logger.get_logger("test_logger_singleton")
        logger2 = Logger.get_logger("test_logger_singleton")
        assert logger1 is logger2

    def test_logger_with_different_names(self):
        """测试不同名称创建不同实例"""
        logger1 = Logger.get_logger("logger_a")
        logger2 = Logger.get_logger("logger_b")
        assert logger1 is not logger2

    def test_debug_log(self, capsys):
        """测试DEBUG级别日志"""
        logger = Logger.get_logger("test_debug", level="DEBUG")
        logger.debug("debug message")
        captured = capsys.readouterr()
        assert "debug message" in captured.out

    def test_info_log(self, capsys):
        """测试INFO级别日志"""
        logger = Logger.get_logger("test_info")
        logger.info("info message")
        captured = capsys.readouterr()
        assert "info message" in captured.out

    def test_warning_log(self, capsys):
        """测试WARNING级别日志"""
        logger = Logger.get_logger("test_warning")
        logger.warning("warning message")
        captured = capsys.readouterr()
        assert "warning message" in captured.out

    def test_error_log(self, capsys):
        """测试ERROR级别日志"""
        logger = Logger.get_logger("test_error")
        logger.error("error message")
        captured = capsys.readouterr()
        assert "error message" in captured.out

    def test_critical_log(self, capsys):
        """测试CRITICAL级别日志"""
        logger = Logger.get_logger("test_critical")
        logger.critical("critical message")
        captured = capsys.readouterr()
        assert "critical message" in captured.out

    def test_exception_log(self, capsys):
        """测试exception方法记录堆栈跟踪"""
        logger = Logger.get_logger("test_exception")
        try:
            raise ValueError("test exception")
        except ValueError:
            logger.exception("exception occurred")
        captured = capsys.readouterr()
        assert "exception occurred" in captured.out
        assert "ValueError" in captured.out

    def test_log_to_file(self):
        """测试日志写入文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.log', delete=False) as f:
            log_file = f.name

        try:
            logger = Logger.get_logger("test_file_log", log_file=log_file, level="INFO")
            logger.info("file log test")
            Logger._instances.pop("test_file_log", None)

            with open(log_file, 'r', encoding='utf-8') as f:
                content = f.read()
            assert "file log test" in content
        finally:
            if os.path.exists(log_file):
                try:
                    os.unlink(log_file)
                except PermissionError:
                    pass

    def test_log_method(self, capsys):
        """测试通用log方法"""
        logger = Logger.get_logger("test_log_method")
        logger.log("INFO", "通用日志方法测试")
        captured = capsys.readouterr()
        assert "通用日志方法测试" in captured.out

    def test_level_filtering(self, capsys):
        """测试日志级别过滤"""
        logger = Logger.get_logger("test_level_filter", level="WARNING")
        logger.debug("debug should not appear")
        logger.info("info should not appear")
        logger.warning("warning should appear")
        captured = capsys.readouterr()
        assert "debug should not appear" not in captured.out
        assert "info should not appear" not in captured.out
        assert "warning should appear" in captured.out

    def test_custom_format(self, capsys):
        """测试自定义日志格式"""
        logger = Logger(
            "test_custom_format",
            level="INFO",
            log_format="[%(levelname)s] %(message)s"
        )
        logger.info("custom format test")
        captured = capsys.readouterr()
        assert "[INFO] custom format test" in captured.out


class TestSetupGlobalExceptionHandler:
    """全局异常处理器测试"""

    def test_setup_exception_handler(self):
        """测试设置全局异常处理器"""
        import sys
        original_hook = sys.excepthook
        setup_global_exception_handler(log_file=None, level="ERROR")
        assert sys.excepthook is not original_hook


class TestGetLogger:
    """便捷函数测试"""

    def test_get_logger_function(self, capsys):
        """测试get_logger便捷函数"""
        logger = get_logger("test_function", level="INFO")
        logger.info("便捷函数测试")
        captured = capsys.readouterr()
        assert "便捷函数测试" in captured.out