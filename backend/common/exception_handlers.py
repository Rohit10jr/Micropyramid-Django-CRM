"""Project-wide DRF exception handler.

Bug 26: error responses were hand-rolled in three different shapes across the
API -- `{"error": true, "errors": {...}}`, `{"error": "..."}`, and DRF's own
`{"detail": "..."}`. This handler gives every DRF-handled exception ONE shape:

    {"error": true, "errors": <field-errors-dict | message>}

- Validation errors keep their `{field: [messages]}` dict under `errors`, which
  is exactly what the frontend's field-error parser reads.
- `{"detail": "..."}` responses (authentication, permission, not-found, method
  not allowed, throttled, ...) collapse to the same `errors` key.
- Non-DRF exceptions still return `None` here, so Django's normal 500 handling
  (and DEBUG traceback) is untouched.

The HTTP status code and any headers DRF set (e.g. `Retry-After`, `WWW-Authenticate`)
are preserved -- only the response body is normalized.
"""

from rest_framework.views import exception_handler as drf_exception_handler


def api_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        # Not a DRF exception -> let Django return its own 500.
        return None

    data = response.data
    # DRF wraps single-message errors as {"detail": "..."}; unwrap it so the
    # message sits directly under `errors`. Field-error dicts and lists pass
    # through unchanged.
    if isinstance(data, dict) and set(data.keys()) == {"detail"}:
        errors = data["detail"]
    else:
        errors = data

    response.data = {"error": True, "errors": errors}
    return response
