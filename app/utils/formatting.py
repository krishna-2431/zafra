import re
from datetime import datetime, timezone
from urllib.parse import urlparse
from flask import jsonify


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NON_DIGIT_RE = re.compile(r"\D+")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def format_inr(paise: int | None) -> str:
    amount = int(paise or 0)
    rupees, rem = divmod(abs(amount), 100)
    sign = "-" if amount < 0 else ""
    digits = str(rupees)
    if len(digits) > 3:
        last_three = digits[-3:]
        rest = digits[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        groups.reverse()
        rupee_str = ",".join(groups) + "," + last_three
    else:
        rupee_str = digits
    if rem:
        return f"{sign}\u20b9{rupee_str}.{rem:02d}"
    return f"{sign}\u20b9{rupee_str}"


def clean_text(value, max_length: int = 255) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()[:max_length]


def clean_multiline(value, max_length: int = 1000) -> str:
    if not isinstance(value, str):
        return ""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.splitlines()]
    return "\n".join(line for line in lines if line).strip()[:max_length]


def slugify(value: str, max_length: int = 100) -> str:
    text = clean_text(value, max_length * 2).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:max_length] or "item"


def validate_email(raw_email) -> tuple[str | None, str | None]:
    email = clean_text(raw_email, 255).lower()
    if not email:
        return None, "Enter your email address."
    if not EMAIL_RE.match(email):
        return None, "Enter a valid email address."
    return email, None


def validate_phone(raw_phone) -> tuple[str | None, str | None]:
    raw = clean_text(raw_phone, 30)
    if not raw:
        return None, "Enter your phone number."
    digits = NON_DIGIT_RE.sub("", raw)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10:
        return None, "Enter a valid 10-digit phone number."
    return digits, None


def validate_pincode(raw_pin) -> tuple[str | None, str | None]:
    digits = NON_DIGIT_RE.sub("", clean_text(raw_pin, 12))
    if len(digits) != 6:
        return None, "Enter a valid 6-digit pincode."
    return digits, None


def parse_int(value, min_value: int = 1, max_value: int = 10**9) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().lstrip("-").isdigit():
        parsed = int(value.strip())
    else:
        return None
    if parsed < min_value or parsed > max_value:
        return None
    return parsed


def safe_next_url(raw_next: str | None, fallback: str = "/home") -> str:
    if not raw_next:
        return fallback
    parsed = urlparse(raw_next)
    if parsed.scheme or parsed.netloc:
        return fallback
    if not raw_next.startswith("/") or raw_next.startswith("//"):
        return fallback
    return raw_next


def api_ok(data=None, message: str = "OK", status_code: int = 200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status_code


def api_error(message: str, status_code: int = 400, errors: dict | None = None, code: str | None = None, data: dict | None = None):
    payload = {"success": False, "message": message, "errors": errors or {}}
    if code:
        payload["code"] = code
    if data is not None:
        payload["data"] = data
    return jsonify(payload), status_code
