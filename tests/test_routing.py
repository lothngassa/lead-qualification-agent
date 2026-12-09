import pytest

from leadqual.models import ScoreResult
from leadqual.routing import route

from .conftest import model_answer


def result(**kw) -> ScoreResult:
    return ScoreResult.model_validate(model_answer(**kw))


@pytest.mark.parametrize("tier,expected", [
    ("hot", "crm"), ("warm", "crm"), ("cold", "nurture"), ("not_a_lead", "drop"),
])
def test_tier_routes(tier, expected):
    assert route(result(tier=tier), [])[0] == expected


def test_low_confidence_goes_to_human():
    action, reason = route(result(confidence=0.55), [])
    assert action == "human_review" and "low confidence" in reason


def test_threshold_is_inclusive_at_0_6():
    assert route(result(confidence=0.6), [])[0] == "crm"


def test_precheck_injection_overrides_hot():
    assert route(result(tier="hot", confidence=0.99), ["injection_suspected"])[0] == "human_review"


def test_model_injection_flag_overrides_tier():
    assert route(result(tier="warm", injection_suspected=True), [])[0] == "human_review"


def test_drop_reason_uses_first_model_reason():
    action, reason = route(result(tier="not_a_lead", reasons=["Job applicant."]), [])
    assert action == "drop" and reason == "not a lead: Job applicant."
