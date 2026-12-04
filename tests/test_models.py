import pytest
from pydantic import ValidationError

from email_triage.models import EmailAnalysis, EmailCategory


def test_email_analysis_valid() -> None:
    analysis = EmailAnalysis(
        category=EmailCategory.UCZELNIA,
        priority=5,
        summary="Zapisy na przedmioty do piatku.",
        action_required=True,
        deadline="2026-12-10",
    )
    assert analysis.category == EmailCategory.UCZELNIA
    assert analysis.priority == 5
    assert analysis.deadline == "2026-12-10"


@pytest.mark.parametrize("bad_priority", [0, 6, -1])
def test_email_analysis_rejects_out_of_range_priority(bad_priority: int) -> None:
    with pytest.raises(ValidationError):
        EmailAnalysis(
            category=EmailCategory.INNE,
            priority=bad_priority,
            summary="Test",
            action_required=False,
        )


def test_email_analysis_rejects_unknown_category() -> None:
    with pytest.raises(ValidationError):
        EmailAnalysis.model_validate(
            {
                "category": "AI/Nieistniejaca",
                "priority": 3,
                "summary": "Test",
                "action_required": False,
            }
        )
