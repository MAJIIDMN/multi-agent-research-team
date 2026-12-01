import pytest
from pydantic import ValidationError

from researchkit.core.schemas import Finding, Usage


def test_usage_adds_fieldwise():
    total = Usage(calls=1, input_tokens=10, output_tokens=5, cost_usd=0.5) + Usage(
        calls=2, input_tokens=1, output_tokens=1, cost_usd=0.25
    )
    assert total == Usage(calls=3, input_tokens=11, output_tokens=6, cost_usd=0.75)


def test_schemas_reject_unknown_fields():
    with pytest.raises(ValidationError):
        Finding(claim="c", url="u", quote="q", sub_question_id="s1", extra=1)
