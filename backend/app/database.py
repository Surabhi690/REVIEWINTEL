from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

url = get_settings().database_url
is_sqlite = url.startswith("sqlite")
engine = create_engine(url, connect_args={"check_same_thread": False} if is_sqlite else {})

if is_sqlite:
    # SQLite ignores foreign keys unless asked.
    @event.listens_for(engine, "connect")
    def _enable_fk(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Bring the database up to the latest migration."""
    from alembic import command
    from alembic.config import Config

    from .config import BACKEND_DIR

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
