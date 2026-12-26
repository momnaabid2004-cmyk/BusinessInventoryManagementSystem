from sqlalchemy import func, select
from sqlalchemy.orm import Session


def like(text: str) -> str:
    """Case-insensitive 'contains' pattern with wildcards in user input escaped (use escape='\\\\')."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def paginate(db: Session, stmt, page: int, page_size: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.limit(page_size).offset((page - 1) * page_size)).unique().all()
    return rows, total
