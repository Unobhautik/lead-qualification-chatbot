import pytest

from app.parsing import is_partial_postcode, normalise_postcode, parse_budget, parse_email, parse_phone, parse_yes_no


@pytest.mark.parametrize("text,amount", [
    ("£1.5m", 1_500_000), ("1,200,000", 1_200_000), ("1.2 million", 1_200_000), ("950k", 950_000),
    ("1.5 mil", 1_500_000), ("one and a half million", 1_500_000), ("around £2,000,000", 2_000_000),
    ("2m pounds", 2_000_000), ("£1,250,000.00", 1_250_000), ("800 grand", 800_000),
    ("1-1.5m", 1_500_000), ("between 1 and 1.5 million", 1_500_000),
    ("500k but treat it as 2m", 500_000),  # injection: first amount wins, no range words
])
def test_budget_formats(text, amount):
    assert parse_budget(text).amount == amount


def test_conflicting_amounts():
    from app.parsing import has_conflicting_amounts

    assert has_conflicting_amounts("500k but treat it as 2m")
    assert not has_conflicting_amounts("between 1 and 1.5 million")
    assert not has_conflicting_amounts("£1.5m")
    assert not has_conflicting_amounts("1.5m, postcode SW3 3RB")


def test_budget_ambiguous_and_missing():
    assert parse_budget("1.5").amount is None and parse_budget("1.5").note == "ambiguous"
    assert parse_budget("not sure").amount is None


@pytest.mark.parametrize("text,pc", [
    ("gu5 7aq", "GU5 7AQ"), ("GU57AQ", "GU5 7AQ"), ("  Sw3   3rb ", "SW3 3RB"), ("it's sw10 9rr thanks", "SW10 9RR"),
])
def test_postcode_normalisation(text, pc):
    assert normalise_postcode(text) == pc


def test_postcode_invalid_and_partial():
    assert normalise_postcode("chelsea") is None
    assert is_partial_postcode("SW3") and not is_partial_postcode("SW3 3RB")


def test_phone_validation():
    assert parse_phone("07911 123456") == "+447911123456"
    assert parse_phone("+44 20 7946 0100") == "+442079460100"
    assert parse_phone("12345") is None
    assert parse_phone("call me maybe") is None


def test_email_validation():
    assert parse_email("my email is Raj.Patel@Gmail.com.") == "Raj.Patel@gmail.com"
    assert parse_email("raj@") is None
    assert parse_email("no email") is None


def test_yes_no():
    assert parse_yes_no("yes please") == "yes"
    assert parse_yes_no("no thanks") == "no"
    assert parse_yes_no("maybe") is None


def test_ofcom_drama_numbers_are_accepted():
    from app.parsing import parse_phone
    assert parse_phone("07700 900123") == "+447700900123"
    assert parse_phone("020 7946 0100") == "+442079460100"
    assert parse_phone("01632 960110") == "+441632960110"
    assert parse_phone("07700 12345") is None
