"""Generate alerts once or periodically from a Compose service."""

import argparse
import time

from app.db.session import SessionLocal
from app.features.alerts.service import generate_alerts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval-seconds", type=int, default=0)
    args = parser.parse_args()
    if args.interval_seconds < 0:
        parser.error("--interval-seconds must be nonnegative")
    while True:
        with SessionLocal() as db:
            notifications = generate_alerts(db, None)
        print(f"Generated {len(notifications)} notifications", flush=True)
        if not args.interval_seconds:
            return
        time.sleep(args.interval_seconds)


if __name__ == "__main__":
    main()
