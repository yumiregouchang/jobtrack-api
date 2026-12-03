import pytest

from app.models import Status
from app.status_flow import (
    ALLOWED_TRANSITIONS,
    InvalidTransition,
    can_transition,
    check_transition,
)

S = Status


def test_every_status_has_a_rule():
    # Fails if someone adds a new Status but forgets to add its rule.
    assert set(ALLOWED_TRANSITIONS) == set(Status)


@pytest.mark.parametrize(
    "current, target",
    [
        (S.saved, S.applied),
        (S.saved, S.withdrawn),
        (S.applied, S.interview),
        (S.applied, S.rejected),
        (S.interview, S.offer),
        (S.interview, S.rejected),
        (S.offer, S.withdrawn),
    ],
)
def test_allowed_transitions(current, target):
    assert can_transition(current, target)


@pytest.mark.parametrize(
    "current, target",
    [
        (S.saved, S.saved),  # no change
        (S.saved, S.offer),  # skips steps
        (S.saved, S.interview),  # skips a step
        (S.interview, S.applied),  # goes backwards
        (S.rejected, S.applied),  # leaves a final state
        (S.withdrawn, S.saved),  # leaves a final state
    ],
)
def test_forbidden_transitions(current, target):
    assert not can_transition(current, target)


@pytest.mark.parametrize("final", [S.rejected, S.withdrawn])
def test_final_states_have_no_way_out(final):
    assert all(not can_transition(final, target) for target in Status)


def test_check_transition_error_lists_allowed_targets():
    with pytest.raises(InvalidTransition) as info:
        check_transition(S.saved, S.offer)

    assert str(info.value) == "Cannot move from 'saved' to 'offer'. Allowed: applied, withdrawn."


def test_error_message_for_a_final_state_says_none():
    with pytest.raises(InvalidTransition, match="Allowed: none"):
        check_transition(S.rejected, S.applied)
