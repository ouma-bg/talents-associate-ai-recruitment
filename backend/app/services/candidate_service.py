from uuid import UUID

from sqlalchemy import func as sa_func, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Candidate
from app.schemas import CandidateCreate, CandidateUpdate
from app.services.timeline_service import create_timeline_event


def create_candidate(db: Session, candidate_in: CandidateCreate) -> Candidate:
    candidate_data = candidate_in.model_dump()
    for url_field in ("linkedin_url", "portfolio_url"):
        if candidate_data[url_field] is not None:
            candidate_data[url_field] = str(candidate_data[url_field])

    candidate = Candidate(**candidate_data)
    db.add(candidate)

    try:
        db.flush()
        event_type = "outlook_imported" if candidate.source == "outlook_import" else "candidate_created"
        title = "Candidate imported from Outlook" if candidate.source == "outlook_import" else "Candidate created"
        description = (
            f"{candidate.first_name} {candidate.last_name} was imported from Outlook."
            if candidate.source == "outlook_import"
            else f"{candidate.first_name} {candidate.last_name} was added to the database."
        )
        create_timeline_event(
            db,
            candidate_id=candidate.id,
            event_type=event_type,
            title=title,
            description=description,
            metadata={"source": candidate.source, "status": candidate.status},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise

    db.refresh(candidate)
    return candidate


def count_candidates(db: Session) -> int:
    """Return total number of candidates (fast – uses catalog stats or index-only scan)."""
    return db.scalar(select(sa_func.count()).select_from(Candidate)) or 0


def list_candidates(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    after_id: UUID | None = None,
) -> list[Candidate]:
    """List candidates ordered by created_at DESC.

    Supports two pagination modes:
    - **Offset** (legacy): pass ``skip`` and ``limit`` – works fine for small offsets
      but degrades for skip > a few thousand rows.
    - **Cursor / keyset**: pass ``after_id`` (UUID of the last candidate on the
      previous page). The query then uses a WHERE filter on (created_at, id) which
      leverages the ``idx_candidates_created_at_desc`` composite index and is O(1)
      regardless of how deep the page is.
    """
    if after_id is not None:
        # Cursor-based: fetch the cursor row to get its created_at value
        cursor_row = db.get(Candidate, after_id)
        if cursor_row is None:
            # If the cursor candidate was deleted, fall back to first page
            statement = (
                select(Candidate)
                .order_by(Candidate.created_at.desc(), Candidate.id.desc())
                .limit(limit)
            )
        else:
            # Keyset condition using tuple comparison: rows that come *after* the cursor in
            # (created_at DESC, id DESC) order.
            statement = (
                select(Candidate)
                .where(
                    tuple_(Candidate.created_at, Candidate.id) < (cursor_row.created_at, cursor_row.id)
                )
                .order_by(Candidate.created_at.desc(), Candidate.id.desc())
                .limit(limit)
            )
    else:
        # Legacy offset-based pagination (unchanged for backward compat)
        statement = (
            select(Candidate)
            .order_by(Candidate.created_at.desc(), Candidate.id.desc())
            .offset(skip)
            .limit(limit)
        )

    return list(db.scalars(statement).all())



def get_candidate(db: Session, candidate_id: UUID) -> Candidate | None:
    return db.get(Candidate, candidate_id)


def update_candidate(db: Session, candidate: Candidate, candidate_in: CandidateUpdate) -> Candidate:
    candidate_data = candidate_in.model_dump(exclude_unset=True)
    for url_field in ("linkedin_url", "portfolio_url"):
        if url_field in candidate_data and candidate_data[url_field] is not None:
            candidate_data[url_field] = str(candidate_data[url_field])

    for field, value in candidate_data.items():
        setattr(candidate, field, value)

    try:
        create_timeline_event(
            db,
            candidate_id=candidate.id,
            event_type="candidate_updated",
            title="Candidate updated",
            description="Candidate profile information was updated.",
            metadata={"updated_fields": sorted(candidate_data.keys())},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise

    db.refresh(candidate)
    return candidate


def delete_candidate(db: Session, candidate: Candidate) -> None:
    db.delete(candidate)
    db.commit()
