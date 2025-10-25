"""
Copy data from a local SQLite database into a target Postgres database.

Usage (locally):
  export SOURCE_SQLITE="sqlite:///./data/emat.db"
  export TARGET_POSTGRES="postgresql://user:pass@host:5432/dbname"
  python scripts/sqlite_to_postgres.py

This script is idempotent: it will create tables in the target and use session.merge()
so running multiple times will not create duplicate rows when primary keys are present.
It prints row counts per table before and after the copy.
"""
import os
from sqlmodel import SQLModel, Session, create_engine, select
from typing import Dict
import sys

# Import models from repo
from models import Driver, Shift, Bonus, ActionRule, RewardItem, Vehicle, EldReport

SOURCE = os.environ.get('SOURCE_SQLITE', 'sqlite:///./data/emat.db')
TARGET = os.environ.get('TARGET_POSTGRES') or os.environ.get('DATABASE_URL')

if not TARGET:
    print("ERROR: TARGET_POSTGRES or DATABASE_URL env var must be set to your Postgres URL")
    sys.exit(1)

print(f"Source: {SOURCE}")
print(f"Target: {TARGET}")

src_engine = create_engine(SOURCE, echo=False)
dst_engine = create_engine(TARGET, echo=False)

models = [Driver, Shift, Bonus, ActionRule, RewardItem, Vehicle, EldReport]

def count_rows(engine, model) -> int:
    try:
        with Session(engine) as s:
            return s.exec(select(["count(*)"]).select_from(model.__table__)).one()[0]
    except Exception:
        # fallback raw SQL
        with engine.connect() as conn:
            tbl = model.__table__.name
            try:
                r = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()
                return int(r[0])
            except Exception:
                return 0

def main():
    # create tables on target
    print("Creating tables on target (if not exists)")
    SQLModel.metadata.create_all(dst_engine)

    # counts before
    print('\nCounts before copy:')
    for m in models:
        print(f"  {m.__name__}: {count_rows(dst_engine, m)}")

    # copy each model
    for m in models:
        print(f"\nCopying {m.__name__}...")
        with Session(src_engine) as src, Session(dst_engine) as dst:
            try:
                items = src.exec(select(m)).all()
            except Exception:
                items = []
            print(f"  source rows: {len(items)}")
            for it in items:
                # merge into destination (idempotent if primary keys are preserved)
                dst.merge(it)
            dst.commit()
        print(f"  done {m.__name__}")

    # counts after
    print('\nCounts after copy:')
    for m in models:
        print(f"  {m.__name__}: {count_rows(dst_engine, m)}")

    print('\nCopy complete.')

if __name__ == '__main__':
    main()
