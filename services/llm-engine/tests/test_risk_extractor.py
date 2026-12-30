import json

import pytest

from app.risk_extractor import parse_risks

TEXT = (
    "We rely on a limited group of suppliers for semiconductor\nproducts, and a shortage could harm us. "
    "Our customers’ data could be stolen in a cyberattack on our systems."
)


def answer(*items):
    return "```json\n" + json.dumps([{"risk": r, "quote": q} for r, q in items]) + "\n```"


def test_keeps_a_risk_whose_quote_is_in_the_filing():
    result = parse_risks(answer(
        ("supply chain risk", "We rely on a limited group of suppliers for semiconductor products, and a shortage could harm us."),
        ("Cybersecurity Risk", "Our customers' data could be stolen in a cyberattack on our systems."),
    ), TEXT)
    assert [r.name for r in result.risks] == ["supply chain risk", "cybersecurity risk"]
    assert result.rejected == 0


@pytest.mark.parametrize("risk, quote", [
    ("supply chain risk", "We rely on one supplier for every semiconductor product that we sell."),  # invented
    ("alien risk", "We rely on a limited group of suppliers for semiconductor products"),             # not on the list
    ("supply chain risk", "suppliers"),                                                               # proves nothing
])
def test_rejects_a_risk_without_proof(risk, quote):
    result = parse_risks(answer((risk, quote)), TEXT)
    assert result.risks == [] and result.rejected == 1


def test_an_answer_that_is_not_json_is_an_error():
    with pytest.raises(ValueError):
        parse_risks("I found several risks.", TEXT)
