from sqlalchemy import create_engine, text

from app.db import create_tables


def test_old_database_gets_the_new_column():
    engine = create_engine("sqlite://")
    create_tables(engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE documents DROP COLUMN kind"))
        connection.execute(
            text(
                "INSERT INTO documents (user_id, filename, page_count, pages_without_text, created_at)"
                " VALUES (1, 'old.pdf', 1, 0, '2026-12-13')"
            )
        )
    create_tables(engine)
    create_tables(engine)  # Running it again must be safe.
    with engine.connect() as connection:
        assert connection.execute(text("SELECT kind FROM documents")).scalar() == "pdf"
