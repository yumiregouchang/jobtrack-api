"""Which status changes are allowed. Pure Python: no database, easy to test."""

from app.models import Status

ALLOWED_TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.saved: frozenset({Status.applied, Status.withdrawn}),
    Status.applied: frozenset({Status.interview, Status.rejected, Status.withdrawn}),
    Status.interview: frozenset({Status.offer, Status.rejected, Status.withdrawn}),
    Status.offer: frozenset({Status.withdrawn}),  # withdrawn here = you declined the offer
    Status.rejected: frozenset(),
    Status.withdrawn: frozenset(),
}


class InvalidTransition(Exception):
    def __init__(self, current: Status, target: Status) -> None:
        allowed = ", ".join(sorted(ALLOWED_TRANSITIONS[current])) or "none"
        super().__init__(f"Cannot move from '{current}' to '{target}'. Allowed: {allowed}.")


def can_transition(current: Status, target: Status) -> bool:
    return target in ALLOWED_TRANSITIONS[current]


def check_transition(current: Status, target: Status) -> None:
    if not can_transition(current, target):
        raise InvalidTransition(current, target)
