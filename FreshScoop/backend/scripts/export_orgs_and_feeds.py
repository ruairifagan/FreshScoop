"""Export organizations and feeds to a portable text file.

Run this script while connected to the source database (e.g. the legacy or
backup Postgres instance). It will dump all rows from the `organizations`
and `feeds` tables into a single JSON document so they can be restored later.

Example:
    python export_orgs_and_feeds.py --output data/orgs_feeds_dump.txt
"""
from __future__ import annotations

import argparse
import base64
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import sys

CURRENT_DIR = Path(__file__).resolve().parent
BACKEND_ROOT = CURRENT_DIR.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy.orm import Session

from app.database.models import Feed, Organization
from app.database.session import get_session_maker


@dataclass
class OrganizationPayload:
    id: int
    name: str
    description: Optional[str]
    website: Optional[str]
    region: Optional[str]
    logo_data: Optional[str]
    logo_type: Optional[str]
    created_at: Optional[str]


@dataclass
class FeedPayload:
    id: int
    title: str
    url: str
    description: Optional[str]
    icon_url: Optional[str]
    last_fetched: Optional[str]
    created_at: Optional[str]
    is_active: bool
    organization_id: Optional[int]
    scraping_difficulty: int
    error_count: int
    last_error: Optional[str]
    fetch_count: int
    success_count: int
    last_success_at: Optional[str]
    articles_added: int
    priority_tier: int
    category: Optional[str]
    meta_data: Optional[Dict[str, Any]]


def _isoformat(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    # SQLAlchemy may hand back strings already – keep them untouched
    return str(value)


def _encode_logo(logo_bytes: Optional[bytes]) -> Optional[str]:
    if not logo_bytes:
        return None
    return base64.b64encode(logo_bytes).decode("utf-8")


def collect_organizations(session: Session) -> List[OrganizationPayload]:
    payload: List[OrganizationPayload] = []
    for org in session.query(Organization).order_by(Organization.id).all():
        payload.append(
            OrganizationPayload(
                id=org.id,
                name=org.name,
                description=org.description,
                website=org.website,
                region=org.region,
                logo_data=_encode_logo(org.logo_data),
                logo_type=org.logo_type,
                created_at=_isoformat(org.created_at),
            )
        )
    return payload


def collect_feeds(session: Session) -> List[FeedPayload]:
    payload: List[FeedPayload] = []
    for feed in session.query(Feed).order_by(Feed.id).all():
        payload.append(
            FeedPayload(
                id=feed.id,
                title=feed.title,
                url=feed.url,
                description=feed.description,
                icon_url=feed.icon_url,
                last_fetched=_isoformat(feed.last_fetched),
                created_at=_isoformat(feed.created_at),
                is_active=bool(feed.is_active),
                organization_id=feed.organization_id,
                scraping_difficulty=feed.scraping_difficulty,
                error_count=feed.error_count,
                last_error=feed.last_error,
                fetch_count=feed.fetch_count,
                success_count=feed.success_count,
                last_success_at=_isoformat(feed.last_success_at),
                articles_added=feed.articles_added,
                priority_tier=feed.priority_tier,
                category=feed.category,
                meta_data=feed.meta_data or {},
            )
        )
    return payload


def dump_payload(data: Dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def export_data(output_path: Path) -> None:
    SessionMaker = get_session_maker()
    session: Session = SessionMaker()
    try:
        organizations = collect_organizations(session)
        feeds = collect_feeds(session)
        dump_payload(
            {
                "exported_at": datetime.utcnow().isoformat() + "Z",
                "organizations": [asdict(org) for org in organizations],
                "feeds": [asdict(feed) for feed in feeds],
            },
            output_path,
        )
    finally:
        session.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export all organizations and feeds to a JSON text file."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("organizations_feeds_dump.txt"),
        help="Destination file for the exported JSON payload.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    export_data(args.output)
    print(f"Exported organizations and feeds to {args.output}")


if __name__ == "__main__":
    main()
