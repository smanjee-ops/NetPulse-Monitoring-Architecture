import logging
import re
import sys

import structlog
from structlog.stdlib import ProcessorFormatter


_SAFE_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
_configured = False


class _CurrentStderr:
    def write(self, value: str) -> int:
        return sys.stderr.write(value)

    def flush(self) -> None:
        sys.stderr.flush()


def safe_device_id(device_id: str) -> str:
    return device_id if _SAFE_IDENTIFIER.fullmatch(device_id) else "***"


def redact_sensitive_fields(logger, method_name, event_dict):
    for key in tuple(event_dict):
        if key.lower() in _SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def configure_logging() -> None:
    global _configured
    if _configured:
        return

    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", key="timestamp", utc=True),
        redact_sensitive_fields,
    ]
    handler = logging.StreamHandler(_CurrentStderr())
    handler.setFormatter(
        ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=processors,
        )
    )
    handler._netpulse_json_handler = True

    application_logger = logging.getLogger("netpulse")
    if not any(
        getattr(existing, "_netpulse_json_handler", False)
        for existing in application_logger.handlers
    ):
        application_logger.addHandler(handler)
    application_logger.setLevel(logging.INFO)
    application_logger.propagate = False

    structlog.configure(
        processors=[*processors, ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    _configured = True