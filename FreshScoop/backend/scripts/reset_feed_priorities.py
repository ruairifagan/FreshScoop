"""Bulk update script to normalize feed priority tiers.

Run this while connected to the desired database. By default it will set the
`priority_tier` column on all rows in the `feeds` table to 0, but an alternative
value can be provided. Optionally limit the update to active feeds only.

Example:
    python reset_feed_priorities.py --priority 0 --only-active
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import update
from sqlalchemy.orm import Session

CURRENT_DIR = Path(__file__).resolve().parent
BACKEND_ROOT = CURRENT_DIR.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database.models import Feed
from app.database.session import get_session_maker


def reset_priorities(priority: int, only_active: bool) -> int:
    SessionMaker = get_session_maker()
    session: Session = SessionMaker()
    try:
        stmt = update(Feed).values(priority_tier=priority).execution_options(
            synchronize_session=False
        )
        if only_active:
            stmt = stmt.where(Feed.is_active.is_(True))
        result = session.execute(stmt)
        session.commit()
        return result.rowcount or 0
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Set the priority_tier column for feeds to a fixed value."
    )
    parser.add_argument(
        "--priority",
        type=int,
        default=0,
        help="Priority value to apply to feeds (default: 0).",
    )
    parser.add_argument(
        "--only-active",
        action="store_true",
        help="Only update feeds where is_active is true.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    updated = reset_priorities(args.priority, args.only_active)
    scope = "active feeds" if args.only_active else "all feeds"
    print(f"Updated {updated} {scope} to priority tier {args.priority}")


if __name__ == "__main__":
    main()
