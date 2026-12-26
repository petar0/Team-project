from collections.abc import Sequence
from math import ceil
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.schemas.common import PageQuery


def paginate(db: Session, query: Select, paging: PageQuery) -> dict[str, Any]:
    """Run a query for one page and count all matching rows."""
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    items: Sequence[Any] = db.scalars(query.offset(paging.offset).limit(paging.page_size)).all()
    return {
        "items": items,
        "total": total,
        "page": paging.page,
        "page_size": paging.page_size,
        "pages": ceil(total / paging.page_size),
    }
