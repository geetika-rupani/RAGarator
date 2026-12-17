from __future__ import annotations

import io
import json
import logging

from app.v2.core.logging import ContextFilter, JsonFormatter, request_id_var


def test_json_formatter_includes_context_and_extra_fields():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(ContextFilter())
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("ragarator.v2.test")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)

    token = request_id_var.set("req-1")
    try:
        logger.info("chunked document", extra={"chunk_count": 12})
    finally:
        request_id_var.reset(token)

    record = json.loads(stream.getvalue())
    assert record["message"] == "chunked document"
    assert record["level"] == "INFO"
    assert record["request_id"] == "req-1"
    assert record["chunk_count"] == 12
    assert "run_id" not in record  # unset context values are omitted
