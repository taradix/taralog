"""Logger to setup logging for consistent messages.

The root logger can be setup like this which typically happens in the main
entrypoint or in the lambda handler:

    >>> logger = setup_logger()
    >>> logger.name
    'root'

The setup can also be parameterized with a custom log level or log handler:

    >>> handler = LoggerHandlerAction.get_handler('-')
    >>> logger = setup_logger(logging.DEBUG, handler)

The logger is typically instantiated with the name of the module at the top
of source files:

    >>> log = logging.getLogger(__name__)

Then, that logger is used inside functions and methods to log messages:

    >>> from taralog.testing.logger import logger_time
    >>> with logger_time():
    ...     log.info('created %(user)s', {'user': 'x'})
    1970-01-01 00:00:00.000000 INFO    taralog created x

It is also possible to add structured context information to the messages:

    >>> with logger_context({'lambda': 'x'}), logger_time():
    ...     log.warning('message')
    1970-01-01 00:00:00.000000 WARNING taralog [{"lambda": "x"}] message

The LoggerLevelAction provides argument defaults for the log level:

    >>> from argparse import ArgumentParser
    >>> parser = ArgumentParser()
    >>> action = parser.add_argument('--log-level', action=LoggerLevelAction)
    >>> args = parser.parse_args(['--log-level', 'debug'])
    >>> args.log_level == logging.DEBUG
    True

The LoggerHandlerAction also provides argument defaults for the log handler:

    >>> action = parser.add_argument('--log-file', action=LoggerHandlerAction)
    >>> args = parser.parse_args(['--log-file', '-'])
    >>> from logging import StreamHandler
    >>> isinstance(args.log_file, StreamHandler)
    True

The log level and log file can then be used to setup the root logger like this:

    >>> logger = setup_logger(args.log_level, args.log_file)
"""

import json
import logging
import sys
import threading
from argparse import Action
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import ClassVar

__all__ = [
    "DEFAULT_LEVEL",
    "JsonFormatter",
    "LoggerFormatter",
    "LoggerHandlerAction",
    "LoggerLevelAction",
    "logger_context",
    "remove_log_context",
    "set_log_context",
    "setup_logger",
]

DEFAULT_LEVEL = logging.INFO


class LoggerFormatter(logging.Formatter):
    """Logger formatter with sensible defaults."""

    converter = lambda _, t: datetime.fromtimestamp(t, UTC)

    def __init__(self, fmt=None, datefmt=None):
        """Initialize a formatter with default fmt and datefmt."""
        if fmt is None:
            fmt = "%(asctime)s %(levelname)-7s %(name)s %(message)s"
        if datefmt is None:
            datefmt = "%Y-%m-%d %H:%M:%S.%f"
        super().__init__(fmt, datefmt)

    def formatTime(self, record, datefmt=None):
        """Format time with support for microseconds."""
        ct = self.converter(record.created)
        return ct.strftime(datefmt)

    def formatMessage(self, record):
        """Format the message prefixed with the log context, if any."""
        ctx = getattr(record, "ctx", None)
        if not ctx:
            return super().formatMessage(record)

        message = record.message
        record.message = f"[{json.dumps(ctx, default=str)}] {message}"
        try:
            return super().formatMessage(record)
        finally:
            record.message = message


class JsonFormatter(LoggerFormatter):
    """Logger formatter of one JSON object per record, including the log context."""

    def format(self, record):
        """Format the record, its context and its exception as a JSON object."""
        data = {
            **(getattr(record, "ctx", None) or {}),
            "Level": record.levelname,
            "Message": record.getMessage(),
            "Name": record.name,
            "Timestamp": self.formatTime(record, self.datefmt),
        }
        if record.exc_info:
            data["Exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            data["Stack"] = self.formatStack(record.stack_info)

        return json.dumps(data, default=str)


class LoggerHandlerAction(Action):
    """Argument action for a logger handler.

    Return a stream handler to stderr by default, a stream handler to
    stdout with '-' or a file handler.
    """

    metavar = "FILE"

    def __init__(self, option_strings, **kwargs):
        """Initialize logger handler defaults."""
        kwargs.setdefault("default", self.get_handler())
        kwargs.setdefault("metavar", self.metavar)
        kwargs.setdefault("help", "file to write the log (default stderr)")
        super().__init__(option_strings, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        """Set the values to a stream handler or a file handler."""
        handler = self.get_handler(values)

        setattr(namespace, self.dest, handler)

    @classmethod
    def get_handler(cls, name=None):
        """Get a logger handler by name with a formatter."""
        if name == "-":
            handler = logging.StreamHandler(sys.stdout)
        elif name:
            handler = logging.FileHandler(name)
        else:
            handler = logging.StreamHandler()

        formatter = LoggerFormatter()
        handler.setFormatter(formatter)

        return handler


class LoggerLevelAction(Action):
    """Argument action for a logger level.

    Return a numeric value for the log level.
    """

    choices: ClassVar[list[str]] = ["debug", "info", "warning", "error", "critical"]
    default: ClassVar[int] = DEFAULT_LEVEL
    metavar: ClassVar[str] = "LEVEL"

    def __init__(self, option_strings, **kwargs):
        """Initialize logger level defaults."""
        kwargs.setdefault("choices", self.choices)
        kwargs.setdefault("default", self.default)
        kwargs.setdefault("metavar", self.metavar)
        kwargs.setdefault(
            "help",
            "{choices} (default {default})".format(
                choices=", ".join(kwargs["choices"]),
                default=logging.getLevelName(kwargs["default"]).lower(),
            ),
        )
        kwargs.setdefault("type", str.lower)
        super().__init__(option_strings, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        """Set the values to a numeric log level."""
        try:
            level = getattr(logging, values.upper())
        except AttributeError:
            parser.error(f"Unsupported log level: {values}")

        setattr(namespace, self.dest, level)


def setup_logger(level=DEFAULT_LEVEL, handler=None, formatter=None, name=None):
    """Set a Logger instance with a handler.

    Replaces the handler that an earlier call added, but leaves the
    handlers that others added, like pytest's.
    """
    logger = logging.getLogger(name)
    for old_handler in logger.handlers[:]:
        if getattr(old_handler, "_taralog", False):
            old_handler.flush()
            old_handler.close()
            logger.removeHandler(old_handler)

    if formatter is None:
        formatter = LoggerFormatter()

    if handler is None:
        handler = logging.StreamHandler()

    handler.setFormatter(formatter)
    handler._taralog = True
    logger.addHandler(handler)
    logger.setLevel(level)
    return logger


# The dict in the variable is never changed, only replaced, so asyncio tasks
# and threads that copied the context don't see each other's changes.
log_context_var = ContextVar("log_context_var", default=None)

_factory_lock = threading.Lock()
_factory_installed = False


def _log_context_cls(cls):
    """Extend the given class by giving it context awareness."""

    class LogRecordContext(cls):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.ctx = log_context_var.get() or {}

    return LogRecordContext


def _ensure_log_uses_context():
    """Ensure the log record factory records the context, wrapping it only once."""
    global _factory_installed
    with _factory_lock:
        if not _factory_installed:
            logging.setLogRecordFactory(_log_context_cls(logging.getLogRecordFactory()))
            _factory_installed = True


def set_log_context(ctx):
    """Set context to all log records."""
    _ensure_log_uses_context()
    log_context_var.set({**(log_context_var.get() or {}), **ctx})


def remove_log_context(key):
    """Remove a log context from all log records."""
    _ensure_log_uses_context()
    log_context_var.set({k: v for k, v in (log_context_var.get() or {}).items() if k != key})


@contextmanager
def logger_context(ctx):
    """Context managed function to add log message context."""
    _ensure_log_uses_context()

    token = log_context_var.set({**(log_context_var.get() or {}), **ctx})

    try:
        yield
    finally:
        log_context_var.reset(token)
