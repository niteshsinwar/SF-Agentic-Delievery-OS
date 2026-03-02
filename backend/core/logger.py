"""
Structured Logging Configuration for SF-Agentic-Delivery-OS

Provides:
- Structured JSON logging for production
- Human-readable console logging for development
- Request correlation IDs
- Performance timing
- Contextual logging with extra fields
"""

import logging
import sys
import json
from datetime import datetime
from typing import Optional, Any, Dict
from functools import wraps
import time
import uuid
from contextvars import ContextVar

# Context variable for request correlation ID
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)


class StructuredFormatter(logging.Formatter):
    """JSON formatter for structured logging in production."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add request ID if available
        request_id = request_id_var.get()
        if request_id:
            log_data["request_id"] = request_id

        # Add extra fields
        if hasattr(record, "extra_data"):
            log_data["data"] = record.extra_data

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data)


class ConsoleFormatter(logging.Formatter):
    """Human-readable formatter for development."""

    COLORS = {
        "DEBUG": "\033[36m",  # Cyan
        "INFO": "\033[32m",   # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",  # Red
        "CRITICAL": "\033[35m",  # Magenta
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, self.RESET)
        timestamp = datetime.now().strftime("%H:%M:%S")

        # Build prefix with request ID if available
        request_id = request_id_var.get()
        prefix = f"[{request_id[:8]}]" if request_id else ""

        message = f"{color}{timestamp}{self.RESET} {prefix} {color}{record.levelname:8}{self.RESET} {record.name}: {record.getMessage()}"

        # Add extra data if present
        if hasattr(record, "extra_data") and record.extra_data:
            message += f" | {record.extra_data}"

        # Add exception info if present
        if record.exc_info:
            message += f"\n{self.formatException(record.exc_info)}"

        return message


class Logger:
    """
    Application logger with structured logging support.

    Usage:
        from core.logger import logger

        logger.info("Processing request", project_id="123", stage="development")
        logger.error("Failed to process", exc_info=True, error_code="E001")

        with logger.timed("database_query"):
            # ... your code ...
    """

    def __init__(self, name: str = "sf_agentic"):
        self._logger = logging.getLogger(name)
        self._setup_handlers()

    def _setup_handlers(self):
        """Configure logging handlers."""
        # Clear existing handlers
        self._logger.handlers.clear()
        self._logger.setLevel(logging.DEBUG)

        # Console handler with human-readable format
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(ConsoleFormatter())
        self._logger.addHandler(console_handler)

        # Prevent propagation to root logger
        self._logger.propagate = False

    def _log(self, level: int, message: str, exc_info: bool = False, **kwargs):
        """Internal logging method with extra data support."""
        extra = {"extra_data": kwargs} if kwargs else {}
        self._logger.log(level, message, exc_info=exc_info, extra=extra)

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self._log(logging.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self._log(logging.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self._log(logging.WARNING, message, **kwargs)

    def error(self, message: str, exc_info: bool = False, **kwargs):
        """Log error message, optionally with exception info."""
        self._log(logging.ERROR, message, exc_info=exc_info, **kwargs)

    def critical(self, message: str, exc_info: bool = False, **kwargs):
        """Log critical message."""
        self._log(logging.CRITICAL, message, exc_info=exc_info, **kwargs)

    def timed(self, operation: str):
        """Context manager for timing operations."""
        return TimedOperation(self, operation)

    def get_child(self, name: str) -> "Logger":
        """Get a child logger with a specific name."""
        child = Logger(f"{self._logger.name}.{name}")
        return child


class TimedOperation:
    """Context manager for timing and logging operations."""

    def __init__(self, logger: Logger, operation: str):
        self.logger = logger
        self.operation = operation
        self.start_time = None

    def __enter__(self):
        self.start_time = time.perf_counter()
        self.logger.debug(f"Starting: {self.operation}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = (time.perf_counter() - self.start_time) * 1000
        if exc_type:
            self.logger.error(
                f"Failed: {self.operation}",
                duration_ms=round(elapsed, 2),
                error=str(exc_val)
            )
        else:
            self.logger.info(
                f"Completed: {self.operation}",
                duration_ms=round(elapsed, 2)
            )
        return False


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())


def set_request_id(request_id: Optional[str] = None) -> str:
    """Set the request ID for the current context."""
    rid = request_id or generate_request_id()
    request_id_var.set(rid)
    return rid


def get_request_id() -> Optional[str]:
    """Get the current request ID."""
    return request_id_var.get()


def log_function_call(logger_instance: Optional[Logger] = None):
    """Decorator to log function entry/exit with timing."""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            log = logger_instance or logger
            func_name = func.__name__
            log.debug(f"Entering: {func_name}", args_count=len(args), kwargs_keys=list(kwargs.keys()))
            start = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                elapsed = (time.perf_counter() - start) * 1000
                log.debug(f"Exiting: {func_name}", duration_ms=round(elapsed, 2))
                return result
            except Exception as e:
                elapsed = (time.perf_counter() - start) * 1000
                log.error(f"Failed: {func_name}", exc_info=True, duration_ms=round(elapsed, 2))
                raise

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            log = logger_instance or logger
            func_name = func.__name__
            log.debug(f"Entering: {func_name}", args_count=len(args), kwargs_keys=list(kwargs.keys()))
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                elapsed = (time.perf_counter() - start) * 1000
                log.debug(f"Exiting: {func_name}", duration_ms=round(elapsed, 2))
                return result
            except Exception as e:
                elapsed = (time.perf_counter() - start) * 1000
                log.error(f"Failed: {func_name}", exc_info=True, duration_ms=round(elapsed, 2))
                raise

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


# Global logger instance
logger = Logger()

# Export child loggers for different modules
api_logger = logger.get_child("api")
service_logger = logger.get_child("service")
agent_logger = logger.get_child("agent")
ws_logger = logger.get_child("websocket")
