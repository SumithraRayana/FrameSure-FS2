"""Block until PostgreSQL accepts connections. Used by the container entrypoint."""
import sys
import time

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings

MAX_WAIT_SECONDS = 60


def main() -> int:
    engine = create_engine(get_settings().database_url)
    deadline = time.monotonic() + MAX_WAIT_SECONDS
    while True:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            print("Database is ready.")
            return 0
        except OperationalError:
            if time.monotonic() > deadline:
                print(f"Database not reachable after {MAX_WAIT_SECONDS} s.", file=sys.stderr)
                return 1
            time.sleep(1)


if __name__ == "__main__":
    sys.exit(main())
