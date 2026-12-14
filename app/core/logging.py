"""Logging with a filter that redacts anything that looks like a secret."""
import logging
import re

_SECRET = re.compile(r"(EAA[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{30,}|eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-\.]+)")


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _SECRET.sub("***REDACTED***", str(record.msg))
        if record.args:
            record.args = tuple(_SECRET.sub("***REDACTED***", str(a)) for a in record.args)
        return True


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RedactFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=level, handlers=[handler], force=True)
