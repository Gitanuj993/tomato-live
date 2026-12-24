import itertools

import pytest

from app.core.errors import AppError
from app.services import state_machine as sm
from app.services.state_machine import OrderStatus as S

LEGAL = {
    (S.PLACED, S.ACCEPTED),
    (S.ACCEPTED, S.READY),
    (S.READY, S.PICKED_UP),
    (S.PICKED_UP, S.DELIVERED),
    (S.PLACED, S.CANCELLED),
    (S.ACCEPTED, S.CANCELLED),
    (S.READY, S.CANCELLED),
}


@pytest.mark.parametrize("current,target", list(itertools.product(S, S)))
def test_every_pair_in_the_matrix(current, target):
    if (current, target) in LEGAL:
        sm.ensure_legal(current, target)
    else:
        with pytest.raises(AppError) as e:
            sm.ensure_legal(current, target)
        assert e.value.status_code == 409
        assert e.value.code == "ILLEGAL_TRANSITION"


def test_terminal_states_have_no_exits():
    assert sm.allowed_next(S.DELIVERED) == set()
    assert sm.allowed_next(S.CANCELLED) == set()
