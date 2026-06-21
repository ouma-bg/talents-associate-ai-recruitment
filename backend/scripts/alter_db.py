import os
from sqlalchemy import create_engine, text
from app.core.config import settings

def main():
    print(f"Connecting to {settings.postgres_dsn}")
    engine = create_engine(settings.postgres_dsn)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE ai_matching_results ALTER COLUMN recommendation TYPE VARCHAR(150);"))
        print("Successfully altered column recommendation to VARCHAR(150)")

if __name__ == "__main__":
    main()
