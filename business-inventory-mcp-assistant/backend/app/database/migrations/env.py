from alembic import context

from app.database import models  # noqa: F401  (registers tables)
from app.database.base import Base
from app.database.session import get_engine

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
