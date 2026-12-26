from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, get_engine, get_session_factory
import app.models  # noqa: F401
from app.services.seed import seed_catalog


def main() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    db = get_session_factory()()
    try:
        stats = seed_catalog(db)
        print(f"Seed complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
