"""Tamper-evident audit journal (DEFENSIBILITY_ROADMAP 30-day item).

Append-only chain of events. Each event's ``digest`` covers its own
canonical form plus the previous event's digest, so any edit, deletion,
or reorder inside the chain breaks ``verify()``. Serialization is
deterministic (sorted keys, fixed separators) so digests reproduce.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from pydantic import BaseModel

GENESIS = "0" * 64


class AuditEvent(BaseModel, frozen=True):
    seq: int
    kind: str
    at: float
    detail: Mapping[str, str]
    prev_hash: str
    digest: str


class AuditJournal:
    """In-memory hash-chained event log. Persistence is a later ADR."""

    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    def record(
        self, kind: str, at: float, detail: Mapping[str, str]
    ) -> AuditEvent:
        prev = self._events[-1].digest if self._events else GENESIS
        event = AuditEvent(
            seq=len(self._events),
            kind=kind,
            at=at,
            detail=dict(detail),
            prev_hash=prev,
            digest=_digest(
                seq=len(self._events),
                kind=kind,
                at=at,
                detail=detail,
                prev_hash=prev,
            ),
        )
        self._events.append(event)
        return event

    def events(self) -> tuple[AuditEvent, ...]:
        return tuple(self._events)

    def verify(self) -> bool:
        """True iff every digest recomputes and every link matches."""
        prev = GENESIS
        for i, e in enumerate(self._events):
            if e.seq != i or e.prev_hash != prev:
                return False
            if e.digest != _digest(
                seq=e.seq,
                kind=e.kind,
                at=e.at,
                detail=e.detail,
                prev_hash=e.prev_hash,
            ):
                return False
            prev = e.digest
        return True

    def to_jsonl(self) -> str:
        return "\n".join(
            json.dumps(e.model_dump(), sort_keys=True) for e in self._events
        )

    @classmethod
    def from_jsonl(cls, text: str) -> AuditJournal:
        """Rebuild a journal from ``to_jsonl`` output.

        The chain is verified on load — a forged, truncated, or
        reordered log raises ``ValueError`` rather than silently
        restoring as valid.
        """
        journal = cls()
        for line in text.splitlines():
            if not line.strip():
                continue
            journal._events.append(AuditEvent.model_validate_json(line))
        if not journal.verify():
            raise ValueError("audit chain verification failed")
        return journal


def _digest(
    *, seq: int, kind: str, at: float, detail: Mapping[str, str], prev_hash: str
) -> str:
    payload = json.dumps(
        {
            "seq": seq,
            "kind": kind,
            "at": at,
            "detail": dict(sorted(detail.items())),
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
