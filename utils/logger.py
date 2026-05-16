"""统一日志管理模块，支持DEBUG/INFO/WARNING/ERROR级别，输出到文件和stdout。"""

import logging
import sys
from pathlib import Path
from typing import Optional, Dict
import traceback


class Logger:
    """统一日志管理器

    支持：
    - 多级别日志（DEBUG/INFO/WARNING/ERROR）
    - 文件输出 + 控制台输出
    - 全局异常捕获
    - 可配置格式
    """

    _instances: Dict[str, "Logger"] = {}

    def __init__(
        self,
        name: str,
        log_file: Optional[str] = None,
        level: str = "INFO",
        log_format: Optional[str] = None,
    ):
        self.name = name
        self.log_file = log_file
        self.level = getattr(logging, level.upper(), logging.INFO)

        if log_format is None:
            log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

        self.log_format = log_format
        self._logger = self._setup_logger()

    def _setup_logger(self) -> logging.Logger:
        """设置logger实例"""
        logger = logging.getLogger(self.name)
        logger.setLevel(self.level)
        logger.handlers.clear()

        formatter = logging.Formatter(self.log_format)

        if self.log_file:
            log_path = Path(self.log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(self.log_file, encoding="utf-8")
            file_handler.setLevel(self.level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        return logger

    @classmethod
    def get_logger(
        cls,
        name: str = "clinical_pathway",
        log_file: Optional[str] = None,
        level: str = "INFO",
    ) -> "Logger":
        """获取或创建logger实例（单例模式）"""
        if name not in cls._instances:
            cls._instances[name] = cls(name, log_file, level)
        return cls._instances[name]

    def debug(self, message: str):
        """DEBUG级别日志"""
        self._logger.debug(message)

    def info(self, message: str):
        """INFO级别日志"""
        self._logger.info(message)

    def warning(self, message: str):
        """WARNING级别日志"""
        self._logger.warning(message)

    def error(self, message: str, exc_info: bool = False):
        """ERROR级别日志"""
        if exc_info:
            self._logger.error(message, exc_info=True)
        else:
            self._logger.error(message)

    def critical(self, message: str, exc_info: bool = False):
        """CRITICAL级别日志"""
        if exc_info:
            self._logger.critical(message, exc_info=True)
        else:
            self._logger.critical(message)

    def exception(self, message: str):
        """记录异常信息（自动包含堆栈跟踪）"""
        self._logger.exception(message)

    def log(self, level: str, message: str):
        """通用日志方法"""
        getattr(self._logger, level.lower())(message)


def setup_global_exception_handler(
    logger: Optional[Logger] = None,
    log_file: Optional[str] = None,
    level: str = "ERROR",
):
    """设置全局异常处理器

    捕获未处理的异常并记录到日志。
    在程序入口处调用一次即可。

    Args:
        logger: 已有的Logger实例，如果为None则创建新的
        log_file: 日志文件路径
        level: 日志级别
    """
    if logger is None:
        logger = Logger.get_logger("global_exception", log_file, level)

    def exception_handler(exc_type, exc_value, exc_traceback):
        """全局异常捕获回调"""
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        error_msg = "".join(
            traceback.format_exception(exc_type, exc_value, exc_traceback)
        )
        logger.critical(f"Unhandled exception: {error_msg}")

    sys.excepthook = exception_handler


def get_logger(
    name: str = "clinical_pathway",
    log_file: Optional[str] = None,
    level: str = "INFO",
) -> Logger:
    """便捷函数：获取logger实例"""
    return Logger.get_logger(name, log_file, level)
