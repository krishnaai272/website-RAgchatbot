import logging
import json
from datetime import datetime
from typing import Any

from app.core.config import settings


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        payload: dict[str, Any] = {
            "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # include any extra keys passed via the `extra` kwarg
        for key, value in record.__dict__.items():
            if key in ("name", "msg", "args", "levelname", "levelno", "created", "msecs", "relativeCreated", "thread", "threadName", "processName", "process", "module", "filename", "lineno", "funcName", "stack_info", "exc_info"):
                continue
            try:
                json.dumps(value)
                payload[key] = value
            except Exception:
                try:
                    payload[key] = str(value)
                except Exception:
                    payload[key] = None

        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


logger = logging.getLogger("app")


def setup_logging():
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(JSONFormatter())
    logger.setLevel(level)
    if not logger.handlers:
        logger.addHandler(handler)
    # configure uvicorn loggers to match
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        ul = logging.getLogger(name)
        if not ul.handlers:
            ul.addHandler(handler)
        ul.setLevel(level)
    logger.debug("logging_configured")
