import pytest

from cadia_core.core import CadIACore, CoreRequest
from cadia_core.provider import DeterministicProvider
from cadia_engine.engine import CadIAEngine


def test_deterministic_core_proposes_valid_beam():
    core = CadIACore(DeterministicProvider(), CadIAEngine())
    result = core.propose(CoreRequest(message="Crée une poutre de 8 mètres, section 200 × 400"))
    assert result.intent == "create_beam"
    assert result.plan_status in ("validated", "needs_clarification")
    assert result.proposed_plan is not None
    assert result.proposed_plan.width == 200
    assert result.proposed_plan.height == 400
    assert result.proposed_plan.p2.x == 8000


def test_deterministic_core_rejects_missing_poutre():
    core = CadIACore(DeterministicProvider(), CadIAEngine())
    result = core.propose(CoreRequest(message="Ajoute une toiture"))
    assert result.intent in ("unsupported", "clarification")
    assert result.plan_status == "needs_clarification"


def test_deterministic_core_stream_returns_validated_final_result():
    core = CadIACore(DeterministicProvider(), CadIAEngine())
    fragments = list(core.stream_propose(CoreRequest(
        message="Crée une poutre de 8 mètres, section 200 × 400",
    )))
    assert fragments
    assert core.last_result is not None
    assert core.last_result.proposed_plan is not None


@pytest.mark.parametrize(("message", "expected_length"), [
    ("Crée une poutre de 2,5 m en 100 x 200", 2500),
    ("Poutre 100 cm, 50 × 100", 1000),
    ("Poutre 3000 mm, 100 × 200", 3000),
])
def test_deterministic_core_normalizes_units(message, expected_length):
    from cadia_core.provider import DeterministicProvider

    core = CadIACore(DeterministicProvider(), CadIAEngine())
    result = core.propose(CoreRequest(message=message))
    assert result.proposed_plan is not None
    assert result.proposed_plan.p2.x == expected_length
