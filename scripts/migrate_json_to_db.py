"""
Simple migration script to create DB tables and import JSON assets into SQLite.
Run from project root (with virtualenv activated):

    python scripts/migrate_json_to_db.py

It will call db.init_db() then db.migrate_from_json() and print counts for vehicles and eld reports.
"""
from db import init_db, migrate_from_json, engine
from sqlmodel import Session, select

def main():
    print("Initializing DB and creating tables...")
    init_db()
    print("Running migration from JSON files into DB...")
    migrate_from_json()
    # quick counts using raw SQL (table names default to class name lowercased)
    with Session(engine) as session:
        try:
            v_res = session.exec("SELECT COUNT(*) FROM vehicle").one()
            vcount = int(v_res[0]) if isinstance(v_res, (list, tuple)) else int(v_res)
        except Exception:
            vcount = 'unknown'
        try:
            # SQLModel/SQLAlchemy will create table name 'eldreport' for class EldReport
            e_res = session.exec("SELECT COUNT(*) FROM eldreport").one()
            ecount = int(e_res[0]) if isinstance(e_res, (list, tuple)) else int(e_res)
        except Exception:
            ecount = 'unknown'
    print(f"Migration complete. Vehicles: {vcount}, ELD reports: {ecount}")

if __name__ == '__main__':
    main()
