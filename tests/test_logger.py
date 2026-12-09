"""Unit tests for the taralog module."""

import asyncio
import json
import logging
import sys
from argparse import ArgumentParser
from contextlib import contextmanager
from datetime import datetime
from io import StringIO

import pytest
from hamcrest import (
    assert_that,
    contains_exactly,
    contains_string,
    equal_to,
    has_entries,
    has_item,
    has_length,
    has_properties,
    is_,
    matches_regexp,
)

from taralog import (
    JsonFormatter,
    LoggerFormatter,
    LoggerHandlerAction,
    LoggerLevelAction,
    logger_context,
    remove_log_context,
    set_log_context,
    setup_logger,
)
from taralog.testing.logger import logger_time

DATE_PATTERN = r"\d{4}\-\d{2}\-\d{2} \d{2}:\d{2}:\d{2}\.\d{6}"


@contextmanager
def logger_stream(formatter):
    """Context manager for a stream used by a logger handler at debug level."""
    stream = StringIO()
    handler = logging.StreamHandler(stream)

    setup_logger(logging.DEBUG, handler, formatter)
    try:
        yield stream
    finally:
        setup_logger()


def test_logger_formatter_default():
    """The LoggerFormatter should include microseconds by default."""
    with logger_stream(LoggerFormatter()) as stream:
        message = "message"
        logging.debug(message)
        stream.seek(0)

        assert_that(
            stream.readline(),
            matches_regexp(f'{DATE_PATTERN} {"DEBUG":<7} root {message}\n'),
        )


def test_logger_formatter_non_root_logger():
    """The LoggerFormatter includes the name even for non-root loggers."""
    with logger_stream(LoggerFormatter()) as stream:
        message = "message"
        logger = logging.getLogger("deeply.nested.logger")
        logger.error(message)
        stream.seek(0)

        assert_that(
            stream.readline(),
            matches_regexp(f'{DATE_PATTERN} {"ERROR":<7} deeply.nested.logger {message}\n'),
        )


def test_logger_formatter_custom_fmt():
    """The LoggerFormatter can take fmt as argument."""
    with logger_stream(LoggerFormatter(fmt="%(message)s")) as stream:
        message = "message"
        logging.info(message)
        stream.seek(0)

        assert_that(stream.readline(), equal_to(f"{message}\n"))


def test_logger_formatter_custom_datefmt():
    """The LoggerFormatter can also take datefmt as argument."""
    with logger_stream(LoggerFormatter(datefmt="%a, %d %b %Y %H:%M:%S")) as stream:
        date_pattern = r"\w{3}, \d{2} \w{3} \d{4} \d{2}:\d{2}:\d{2}"
        message = "message"
        logging.info(message)
        stream.seek(0)

        assert_that(
            stream.readline(),
            matches_regexp(f'{date_pattern} {"INFO":<7} root {message}\n'),
        )


def test_json_formatter_default():
    """The JsonFormatter should include Level, Message, Name and Timestamp."""
    with logger_stream(JsonFormatter()) as stream:
        message = "message"
        logging.debug(message)
        stream.seek(0)

        assert_that(
            json.loads(stream.readline()),
            has_entries(
                Level="DEBUG",
                Message=message,
                Name="root",
                Timestamp=matches_regexp(DATE_PATTERN),
            ),
        )


def test_json_formatter_context():
    """The JsonFormatter should include context data."""
    with logger_stream(JsonFormatter()) as stream:
        message = "message"
        source = "source"
        with logger_context({"Source": source}):
            logging.debug(message)
        stream.seek(0)

        assert_that(
            json.loads(stream.readline()),
            has_entries(
                Level="DEBUG",
                Message=message,
                Name="root",
                Timestamp=matches_regexp(DATE_PATTERN),
                Source=source,
            ),
        )


def test_logger_handler_action_default():
    """A LoggerHandlerAction should default to stderr."""
    parser = ArgumentParser()
    parser.add_argument("--handler", action=LoggerHandlerAction)

    result = parser.parse_args([])

    assert_that(
        result,
        has_properties(
            handler=has_properties(
                stream=sys.stderr,
                formatter=is_(LoggerFormatter),
            )
        ),
    )


def test_logger_handler_action_stdout():
    """A LoggerHandlerAction should use stdout with -."""
    parser = ArgumentParser()
    parser.add_argument("--handler", action=LoggerHandlerAction)

    result = parser.parse_args(["--handler", "-"])

    assert_that(
        result,
        has_properties(
            handler=has_properties(
                stream=sys.stdout,
                formatter=is_(LoggerFormatter),
            )
        ),
    )


def test_logger_handler_action_file(tmpdir):
    """A LoggerHandlerAction should use file stream with a filename."""
    parser = ArgumentParser()
    parser.add_argument("--handler", action=LoggerHandlerAction)
    filename = str(tmpdir.join("test.log"))

    result = parser.parse_args(["--handler", filename])

    assert_that(
        result,
        has_properties(
            handler=has_properties(
                baseFilename=filename,
                formatter=is_(LoggerFormatter),
            )
        ),
    )


def test_logger_level_action_default():
    """A LoggerLevelAction should default to INFO."""
    parser = ArgumentParser()
    parser.add_argument("--level", action=LoggerLevelAction)

    result = parser.parse_args([])

    assert_that(result, has_properties(level=logging.INFO))


@pytest.mark.parametrize(
    "choice, level",
    [
        ("debug", logging.DEBUG),
        ("Debug", logging.DEBUG),
        ("DEBUG", logging.DEBUG),
    ],
)
def test_logger_level_action_valid_choice(choice, level):
    """A LoggerLevelAction should set on a valid choice."""
    parser = ArgumentParser()
    parser.add_argument("--level", action=LoggerLevelAction)

    result = parser.parse_args(["--level", choice])

    assert_that(result, has_properties(level=level))


def test_logger_level_action_invalid_choice():
    """A LoggerLevelAction should exit on an invalid choice."""
    parser = ArgumentParser()
    parser.add_argument("--level", action=LoggerLevelAction)

    with pytest.raises(SystemExit):
        parser.parse_args(["--level", "test"])


def test_logger_level_action_unsupported_choice():
    """A LoggerLevelAction should exit on an unsupported choice."""
    parser = ArgumentParser()
    parser.add_argument("--level", action=LoggerLevelAction, choices=["test"])

    with pytest.raises(SystemExit):
        parser.parse_args(["--level", "test"])


@pytest.mark.parametrize(
    "level, records",
    [
        pytest.param(
            logging.ERROR,
            [
                has_properties(levelname="ERROR"),
            ],
            id="ERROR",
        ),
        pytest.param(
            logging.WARNING,
            [
                has_properties(levelname="ERROR"),
                has_properties(levelname="WARNING"),
            ],
            id="WARNING",
        ),
        pytest.param(
            logging.INFO,
            [
                has_properties(levelname="ERROR"),
                has_properties(levelname="WARNING"),
                has_properties(levelname="INFO"),
            ],
            id="INFO",
        ),
        pytest.param(
            logging.DEBUG,
            [
                has_properties(levelname="ERROR"),
                has_properties(levelname="WARNING"),
                has_properties(levelname="INFO"),
                has_properties(levelname="DEBUG"),
            ],
            id="DEBUG",
        ),
    ],
)
def test_setup_logger_level(level, records, logger_handler):
    """The log level should output expected records."""
    logger = setup_logger(level, logger_handler)
    logger.error("This is error")
    logger.warning("This is warning")
    logger.info("This is info")
    logger.debug("This is debug")

    result = logger_handler.records

    assert_that(result, contains_exactly(*records))


def test_setup_logger_formatter(logger_handler):
    """setup_logger should set the formatter on the handler."""
    message = "message"
    logger = setup_logger(logging.DEBUG, logger_handler, JsonFormatter())
    logger.debug(message)

    record = logger_handler.records[0]
    result = json.loads(logger_handler.format(record))

    assert_that(
        result,
        has_entries(
            Level="DEBUG",
            Message=message,
            Name="root",
            Timestamp=matches_regexp(DATE_PATTERN),
        ),
    )


def test_set_remove_log_context():
    """Logging context is set and removed from log entries."""
    with logger_stream(LoggerFormatter(fmt="%(message)s")) as stream:
        logging.info("Test log0")
        set_log_context({"a": "1"})
        logging.info("Test log1")
        set_log_context({"b": "2"})
        logging.info("Test log2")

        # Remove the contexts
        remove_log_context("a")
        logging.info("Test log3")
        remove_log_context("b")
        logging.info("Test log4")

    assert_that(
        stream.getvalue().splitlines(),
        contains_exactly(
            "Test log0",
            '[{"a": "1"}] Test log1',
            '[{"a": "1", "b": "2"}] Test log2',
            '[{"b": "2"}] Test log3',
            "Test log4",
        ),
    )


def test_logger_context():
    """Logging contexts are added to log lines within the context only."""
    with logger_stream(LoggerFormatter(fmt="%(message)s")) as stream:
        logging.info("Test log0")

        with logger_context({"a": "1"}):
            logging.info("Test log1")
            with logger_context({"b": "2"}):
                logging.info("Test log2")
                with logger_context({"a": "3"}):
                    logging.info("Test log3")
            logging.info("Test log4")
        logging.info("Test log5")
        with logger_context({"a": "1", "b": "2"}):
            logging.info("Test log6")

    assert_that(
        stream.getvalue().splitlines(),
        contains_exactly(
            "Test log0",
            '[{"a": "1"}] Test log1',
            '[{"a": "1", "b": "2"}] Test log2',
            '[{"a": "3", "b": "2"}] Test log3',
            '[{"a": "1"}] Test log4',
            "Test log5",
            '[{"a": "1", "b": "2"}] Test log6',
        ),
    )


def test_logger_context_prefix_once():
    """Repeated contexts should prefix a message with the context only once."""
    with logger_stream(LoggerFormatter(fmt="%(message)s")) as stream:
        for _ in range(3):
            with logger_context({"a": "1"}):
                pass
        with logger_context({"a": "1"}):
            logging.info("message")

    assert_that(stream.getvalue(), equal_to('[{"a": "1"}] message\n'))


def test_set_log_context_task_isolation():
    """A context set in an asyncio task should not leak into another task."""

    async def first():
        set_log_context({"task": "first"})

    async def second():
        logging.info("second")

    async def main():
        await asyncio.gather(first(), second())

    with logger_stream(LoggerFormatter(fmt="%(message)s")) as stream, logger_context({"app": "x"}):
        asyncio.run(main())

    assert_that(stream.getvalue().splitlines()[-1], equal_to('[{"app": "x"}] second'))


def test_json_formatter_args():
    """The JsonFormatter should merge the arguments into the message."""
    with logger_stream(JsonFormatter()) as stream:
        logging.info("created %s", "x")

    assert_that(json.loads(stream.getvalue()), has_entries(Message="created x"))


def test_json_formatter_exception():
    """The JsonFormatter should put the traceback inside the JSON object."""
    with logger_stream(JsonFormatter()) as stream:
        logging.error("failed", exc_info=ValueError("boom"))

    assert_that(json.loads(stream.getvalue()), has_entries(Exception=contains_string("ValueError: boom")))


def test_json_formatter_stack():
    """The JsonFormatter should put the stack inside the JSON object."""
    with logger_stream(JsonFormatter()) as stream:
        logging.info("message", stack_info=True)

    assert_that(json.loads(stream.getvalue()), has_entries(Stack=contains_string("Stack (most recent call last)")))


def test_json_formatter_unserializable_context():
    """The JsonFormatter should format context values that JSON can't encode as strings."""
    with logger_stream(JsonFormatter()) as stream, logger_context({"When": datetime(2026, 1, 2)}):
        logging.info("message")

    assert_that(json.loads(stream.getvalue()), has_entries(When="2026-01-02 00:00:00"))


def test_json_formatter_context_keeps_core_fields():
    """The JsonFormatter should not let context keys replace the core fields."""
    with logger_stream(JsonFormatter()) as stream, logger_context({"Level": "x"}):
        logging.debug("message")

    assert_that(json.loads(stream.getvalue()), has_entries(Level="DEBUG"))


def test_json_formatter_none_context():
    """The JsonFormatter should format a record whose context is None."""
    record = logging.makeLogRecord({"msg": "message", "ctx": None})

    result = json.loads(JsonFormatter().format(record))

    assert_that(result, has_entries(Message="message"))


def test_logger_time_created():
    """Records created within logger_time should have the given time."""
    with logger_time(1.5):
        record = logging.makeLogRecord({})

    assert_that(record.created, equal_to(1.5))


def test_setup_logger_keeps_other_handlers():
    """setup_logger should leave the handlers it didn't add."""
    logger = logging.getLogger("other")
    other = logging.NullHandler()
    logger.addHandler(other)
    try:
        setup_logger(name="other")

        assert_that(logger.handlers, has_item(other))
    finally:
        logger.handlers.clear()


def test_setup_logger_replaces_own_handler():
    """setup_logger should replace the handler it added before."""
    logger = logging.getLogger("own")
    try:
        setup_logger(name="own")
        setup_logger(name="own")

        assert_that(logger.handlers, has_length(1))
    finally:
        logger.handlers.clear()
