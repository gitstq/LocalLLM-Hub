"""
日志工具模块
Logger Utility Module
"""

import logging
import sys
from typing import Optional


def setup_logger(
    name: str = "localllm_hub",
    level: str = "INFO",
    log_file: Optional[str] = None,
    format_string: Optional[str] = None,
) -> logging.Logger:
    """设置日志记录器"""
    logger = logging.getLogger(name)

    # 避免重复添加handler
    if logger.handlers:
        return logger

    log_level = getattr(logging, level.upper(), logging.INFO)

    if format_string is None:
        format_string = (
            "\033[36m[%(asctime)s]\033[0m "
            "\033[34m%(name)s\033[0m "
            "\033[33m%(levelname)s\033[0m "
            "%(message)s"
        )

    formatter = logging.Formatter(format_string, datefmt="%Y-%m-%d %H:%M:%S")

    # 控制台handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件handler（可选）
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.setLevel(log_level)
    return logger
