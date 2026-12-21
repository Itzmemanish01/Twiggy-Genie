from pathlib import Path
import os

from dotenv import load_dotenv
import psycopg

backend = Path(__file__).resolve().parents[1]
load_dotenv(backend / ".env")
with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    for migration in sorted((backend / "app/db/migrations").glob("*.sql")):
        db.execute(migration.read_text(encoding="utf-8"))
        print(migration.name)
