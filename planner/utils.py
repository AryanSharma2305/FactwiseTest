import json
import uuid
from datetime import datetime, timezone

from .exceptions import NotFoundError, ValidationError


def new_id():
    return uuid.uuid4().hex[:12]


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def parse_request(request):
    if isinstance(request, dict):
        return request
    try:
        data = json.loads(request)
    except (TypeError, json.JSONDecodeError):
        raise ValidationError("Request must be a valid JSON string")
    if not isinstance(data, dict):
        raise ValidationError("Request must be a JSON object")
    return data


def to_json(data):
    return json.dumps(data)


def required_str(data, field, max_len, allow_empty=False):
    value = data.get(field)
    if value is None:
        if allow_empty:
            return ""
        raise ValidationError(f"'{field}' is required")
    if not isinstance(value, str):
        raise ValidationError(f"'{field}' must be a string")
    value = value.strip()
    if not value and not allow_empty:
        raise ValidationError(f"'{field}' cannot be empty")
    if len(value) > max_len:
        raise ValidationError(f"'{field}' can be max {max_len} characters")
    return value


def get_or_404(table, record_id, label):
    if not record_id or not isinstance(record_id, str):
        raise ValidationError(f"'{label} id' is required")
    record = table.get(record_id)
    if record is None:
        raise NotFoundError(f"{label} '{record_id}' not found")
    return record
