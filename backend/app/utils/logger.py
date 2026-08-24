"""結構化日誌（≒ Node 版 utils/logger.js，pino → structlog）。"""
import logging
import sys

import structlog

from app.config.settings import settings

# structlog 的 filtering logger 僅接受標準 logging 層級（最高到 CRITICAL=50）；
# 測試環境用 CRITICAL 讓 info/warning/error 皆靜音，對齊 Node 版 pino({level:'silent'})。
_LEVEL = logging.CRITICAL if settings.NODE_ENV == "test" else logging.INFO

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer() if settings.NODE_ENV != "development" else structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(_LEVEL),
    logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
)

logger = structlog.get_logger()
