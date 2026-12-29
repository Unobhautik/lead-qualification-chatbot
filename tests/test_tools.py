"""Business rules against the real CSVs."""
from app.tools import (
    available_matches, check_new_build_budget, check_seller_coverage, find_property, listings_at_postcode,
    search_properties,
)


def test_new_build_budget_boundary():
    assert check_new_build_budget(1_000_000)  # inclusive
    assert not check_new_build_budget(999_999)


def test_only_available_listings_are_matches():
    for p in available_matches("SW3 3RB", "new_build", max_price=10_000_000):
        assert p.status == "available"
    # Apartment 5, Aldermoor Place is under offer at SW3 3RB
    assert "AR-0005" not in {p.property_id for p in available_matches("SW3 3RB", "new_build", 10_000_000)}


def test_matches_capped_and_within_budget():
    found = available_matches("SW3 3RB", "new_build", max_price=1_500_000)
    assert [p.price_gbp for p in found] == [1_330_000, 1_230_000]  # closest to budget first
    assert len(available_matches("TW9 5YH", "new_build", 99_000_000)) <= 5


def test_listed_vs_available():
    assert listings_at_postcode("GU5 5EG", "new_build")  # listed...
    assert not available_matches("GU5 5EG", "new_build", 99_000_000)  # ...but none available
    assert listings_at_postcode("GU1 9QZ", "resale") and not available_matches("GU1 9QZ", "resale")


def test_category_filter():
    assert not listings_at_postcode("GU1 8XW", "new_build")  # resale only postcode
    assert listings_at_postcode("GU1 8XW", "resale")


def test_seller_coverage_is_exact_and_normalised():
    assert check_seller_coverage("gu5 7aq")
    assert check_seller_coverage("GU57AQ")
    assert not check_seller_coverage("SW1A 1AA")
    assert not check_seller_coverage("GU5")


def test_find_property():
    assert [m.listing.property_id for m in find_property("Rosemount House")] == ["AR-0008"]
    assert len(find_property("the old rectory")) == 2  # duplicate name, bot asks which one
    assert find_property("Apartment 3 Aldermor Place")[0].listing.property_name == "Apartment 3, Aldermoor Place"
    assert find_property("apartment 13 aldermoor") == []  # numbers must match
    assert find_property("Buckingham Palace") == []


def test_search_properties_available_only():
    found = search_properties(town="Richmond", min_bedrooms=4)
    assert found and all(p.is_available and p.bedrooms >= 4 for p in found)


def test_in_memory_vector_store_backend():
    from app.config import Settings
    from app.rag import FaqIndex

    ix = FaqIndex(Settings(vector_store="memory", llm_provider="none"))
    assert ix.backend == "memory"
    assert ix.search("Is the valuation free?", 1)[0].faq_id == "FAQ-039"
