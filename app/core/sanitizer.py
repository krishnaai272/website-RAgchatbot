import re
import unicodedata
from typing import Optional
from app.core.config import settings


_ctrl_re = re.compile(r"[\x00-\x1f\x7f]+")


def sanitize_question(text: str) -> str:
    """Sanitize and normalize a question string.

    - Normalize Unicode
    - Remove control characters
    - Collapse whitespace
    - Trim to MAX_QUESTION_LENGTH
    """
    if text is None:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = _ctrl_re.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    max_len = min(settings.MAX_QUESTION_LENGTH, 4000)
    if len(s) > max_len:
        s = s[:max_len]
    return s
