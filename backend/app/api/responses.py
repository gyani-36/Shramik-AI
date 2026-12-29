import re
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Request

from app.schemas.common import ApiMeta, WageTotals

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def build_meta(
    request: Request,
    *,
    page: int | None = None,
    page_size: int | None = None,
    total: int | None = None,
    totals: WageTotals | None = None,
) -> ApiMeta:
    supplied_id = request.headers.get("X-Request-Id", "")
    request_id = (
        supplied_id
        if _REQUEST_ID_PATTERN.fullmatch(supplied_id)
        else f"req_{uuid4().hex}"
    )
    has_more = page * page_size < total if page and page_size and total is not None else None
    return ApiMeta(
        request_id=request_id,
        timestamp=datetime.now(timezone.utc),
        page=page,
        page_size=page_size,
        total=total,
        has_more=has_more,
        totals=totals,
    )
