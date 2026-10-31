from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def migrate_schema(bind=engine) -> None:
    """Add classification to existing installations without replacing data."""
    inspector = inspect(bind)
    if "requirements" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("requirements")}
        if "scope" not in columns:
            with bind.begin() as connection:
                connection.execute(text(
                    "ALTER TABLE requirements ADD COLUMN scope VARCHAR(30) "
                    "NOT NULL DEFAULT 'unspecified'"
                ))
    additions = {
        "tender_documents": {"analysis_detail": "JSON NOT NULL DEFAULT '{}'"},
        "compliance_runs": {"analysis_detail": "JSON NOT NULL DEFAULT '{}'"},
        "required_documents": {"source_document": "VARCHAR(250) NOT NULL DEFAULT ''",
                               "delivery_stage": "VARCHAR(40) NOT NULL DEFAULT 'unspecified'",
                               "condition": "TEXT NOT NULL DEFAULT ''",
                               "alternatives": "JSON NOT NULL DEFAULT '[]'",
                               "sources": "JSON NOT NULL DEFAULT '[]'"},
        "tender_forms": {"signature_sources": "JSON NOT NULL DEFAULT '[]'",
                         "delivery_stage": "VARCHAR(40) NOT NULL DEFAULT 'unspecified'",
                         "condition": "TEXT NOT NULL DEFAULT ''"},
        "tender_deadlines": {"has_time": "BOOLEAN NOT NULL DEFAULT FALSE",
                             "relative_to": "TEXT", "offset_value": "INTEGER",
                             "offset_unit": "VARCHAR(30)", "offset_direction": "VARCHAR(20)"},
    }
    for table, fields in additions.items():
        if table not in inspector.get_table_names():
            continue
        columns = {column["name"] for column in inspector.get_columns(table)}
        for name, declaration in fields.items():
            if name not in columns:
                with bind.begin() as connection:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}"))
                    if name == "has_time" and bind.dialect.name == "sqlite":
                        connection.execute(text(
                            "UPDATE tender_deadlines SET has_time = TRUE "
                            "WHERE strftime('%H:%M:%S', due_at) != '00:00:00'"
                        ))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
