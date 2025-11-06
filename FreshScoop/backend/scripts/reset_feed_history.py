"""Reset feed history metrics and optionally reactivate feeds.

Use this script when you want a clean slate for all RSS feeds. It clears
historical counters (fetch/success/error stats) and timestamps so the scheduler
can rebuild its view of feed quality. By default all feeds are set to active;
pass ``--keep-inactive`` to leave the current active state untouched.

Examples
--------
Reset everything and reactivate every feed::

    python reset_feed_history.py

Reset history but keep inactive feeds disabled::

    python reset_feed_history.py --keep-inactive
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


HISTORY_RESET_VALUES = dict(
    last_fetched=None,
    error_count=0,
    last_error=None,
    fetch_count=0,
    success_count=0,
    last_success_at=None,
    articles_added=0,
)


def reset_feed_history(keep_inactive: bool, priority: int | None) -> int:
    SessionMaker = get_session_maker()
    session: Session = SessionMaker()
    try:
        values = dict(HISTORY_RESET_VALUES)
        if not keep_inactive:
            values["is_active"] = True
        if priority is not None:
            values["priority_tier"] = priority

        stmt = (
            update(Feed)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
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
        description="Reset feed history counters and optionally reactivate feeds.",
    )
    parser.add_argument(
        "--keep-inactive",
        action="store_true",
        help="Leave feeds with is_active=False untouched instead of re-enabling them.",
    )
    parser.add_argument(
        "--priority",
        type=int,
        default=None,
        help="If provided, set priority_tier to this value for every feed.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    updated = reset_feed_history(args.keep_inactive, args.priority)
    scope = " (keeping inactive feeds)" if args.keep_inactive else ""
    priority_msg = (
        f" and priority tier {args.priority}"
        if args.priority is not None
        else ""
    )
    print(
        f"Reset history for {updated} feeds{scope}{priority_msg}."
    )


if __name__ == "__main__":
    main()
