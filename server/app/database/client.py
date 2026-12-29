import app.database.models  # Register models
from sqlalchemy import inspect, text
from sqlmodel import SQLModel, create_engine, Session
from app.core.config import settings

# Supabase pooler requires sslmode=require or similar if configured, but typically the connection string handles it.
engine = create_engine(settings.database_url, pool_pre_ping=True)

def init_db():
    SQLModel.metadata.create_all(engine)
    additions = {
        "research_sessions": {"mode": "VARCHAR NOT NULL DEFAULT 'research'",
                              "depth": "VARCHAR NOT NULL DEFAULT 'quick'",
                              "title": "VARCHAR", "pinned": "BOOLEAN NOT NULL DEFAULT FALSE"},
        "chat_messages": {"evidence": "JSON"},
        "sources": {"excerpt": "VARCHAR"},
    }
    with engine.begin() as conn:
        for table, columns in additions.items():
            existing = {c["name"] for c in inspect(conn).get_columns(table)}
            for name, definition in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {definition}"))
        # The documented single API process owns every in-flight task.
        conn.execute(text("UPDATE research_sessions SET status='failed', error='Interrupted by restart. Retry this question.' WHERE status='pending'"))
        conn.execute(text("DELETE FROM inferencejob"))
        conn.execute(text("DELETE FROM companion_presence"))

def get_session():
    with Session(engine) as session:
        yield session
