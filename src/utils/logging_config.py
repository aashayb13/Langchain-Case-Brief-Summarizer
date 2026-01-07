"""
Logging configuration for the Case Brief Summarizer system.
"""

import logging
import os
from pathlib import Path

from src.config import settings


def setup_logging():
    """
    Configure logging for the application.

    Sets up:
    - Console handler for INFO and above
    - File handler for all logs
    - Formatted output with timestamps
    """
    # Create logs directory if it doesn't exist
    log_dir = Path(settings.log_file).parent
    os.makedirs(log_dir, exist_ok=True)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    # Remove existing handlers
    root_logger.handlers = []

    # Console handler - INFO and above
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, settings.log_level))
    console_format = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    root_logger.addHandler(console_handler)

    # File handler - DEBUG and above
    file_handler = logging.FileHandler(settings.log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_format)
    root_logger.addHandler(file_handler)

    # Log startup
    root_logger.info(f"Logging initialized: console={settings.log_level}, file=DEBUG")
    root_logger.info(f"Log file: {settings.log_file}")

    return root_logger
