Version 1.0.0
-------------

Breaking changes:

-   The ``logger_handler`` pytest fixture is no longer ``autouse``. Tests
    that read ``logger_handler.records`` must request the fixture.
-   ``setup_logger`` only replaces the handler it added itself. It leaves
    other handlers on the logger, like pytest's.
-   The log context prefix is added by ``LoggerFormatter`` instead of
    ``LogRecord.getMessage()``, so ``getMessage()`` returns the plain message.

Fixes:

-   The log record factory is wrapped once, instead of once per
    ``set_log_context``, ``remove_log_context`` or ``logger_context`` call,
    which repeated the context prefix and eventually raised RecursionError.
-   ``set_log_context`` and ``remove_log_context`` replace the context
    instead of changing it in place, so it no longer leaks across asyncio
    tasks.
-   ``JsonFormatter`` merges the arguments into the message, puts the
    exception and stack inside the JSON object, formats values that JSON
    can't encode as strings, doesn't let context keys replace the core
    fields, and handles records without a context.
-   ``logger_time`` sets ``time_ns`` in nanoseconds, for Python 3.13 and
    later.

Version 0.1.0
-------------

-   Initial release.
