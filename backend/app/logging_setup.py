import logging
import re

from app.config import get_settings

# API keys travel in query strings (FRED: api_key=..., BLS: registrationkey=...). Never log them.
# BLS also echoes a rejected key in its error text as "The key:XXXX provided ...".
_SECRET_RE = re.compile(r"((?:api_key|registrationkey|UserID|key)=|\bkey:\s*)[^&\s\"']+", re.IGNORECASE)


def redact(text: str) -> str:
    return _SECRET_RE.sub(r"\1***", text)


class RedactSecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        clean = redact(msg)
        if clean != msg:
            record.msg, record.args = clean, None
        return True


def configure_logging() -> None:
    logging.basicConfig(
        level=get_settings().log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs every request URL at INFO, and those URLs contain the API key.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    for h in logging.getLogger().handlers:
        h.addFilter(RedactSecrets())
