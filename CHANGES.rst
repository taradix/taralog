Version 1.0.2
-------------

-   Ship type hints with a py.typed marker.

Version 1.0.1
-------------

-   Type check with mypy.

Version 1.0.0
-------------

-   Breaking: ``logger_handler`` is no longer autouse, ``setup_logger`` only
    replaces its own handler, and ``LoggerFormatter`` adds the context prefix.
-   Fix the repeated context prefix and the context leaking across tasks.
-   Fix ``JsonFormatter`` arguments, exceptions and context keys.

Version 0.1.0
-------------

-   Initial release.
