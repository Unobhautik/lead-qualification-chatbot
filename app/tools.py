"""Business tools. Pure functions over the dataset: no LLM, fully deterministic.

The flow policy calls these to qualify leads. A subset is also exposed to the LLM
(see app/side_agent.py) so it can look things up when answering side questions.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from app.config import MAX_MATCHES, NEW_BUILD_MIN_BUDGET
from app.data import Dataset, Listing, get_dataset
from app.parsing import normalise_postcode


def check_new_build_budget(budget: int) -> bool:
    """A2 / C6: new-build buyers need a budget of £1,000,000 or more (inclusive)."""
    return budget >= NEW_BUILD_MIN_BUDGET


def listings_at_postcode(postcode: str, category: str, ds: Dataset | None = None) -> list[Listing]:
    """A4 / B3: every listing of this category at the postcode, whatever its status."""
    ds = ds or get_dataset()
    pc = normalise_postcode(postcode) or postcode
    return [p for p in ds.listings if p.postcode == pc and p.listing_category == category]


def available_matches(
    postcode: str, category: str, max_price: int | None = None, limit: int = MAX_MATCHES, ds: Dataset | None = None
) -> list[Listing]:
    """A5 / B4: available listings at the postcode, optionally at or below a budget.

    Ordering: new-builds closest to the budget first (best use of budget),
    resale newest listed first (budget is not a filter there).
    """
    found = [p for p in listings_at_postcode(postcode, category, ds) if p.is_available]
    if max_price is not None:
        found = [p for p in found if p.price_gbp <= max_price]
        found.sort(key=lambda p: (max_price - p.price_gbp, p.property_id))
    else:
        found.sort(key=lambda p: (p.listed_date, p.property_id), reverse=True)
    return found[:limit]


def check_seller_coverage(postcode: str, ds: Dataset | None = None) -> bool:
    """D2: postcode must be in seller_coverage.csv. Exact match on the normalised full postcode."""
    ds = ds or get_dataset()
    pc = normalise_postcode(postcode)
    return bool(pc) and pc in ds.seller_postcodes


@dataclass(frozen=True)
class PropertyMatch:
    listing: Listing
    score: float


_FILLER = re.compile(
    r"\b(the one|is called|called|named|i like|i want|i'm interested in|interested in|looking at|it's|its|it is|property|please)\b",
    re.I,
)


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def find_property(query: str, ds: Dataset | None = None, min_score: float = 82.0) -> list[PropertyMatch]:
    """C2: look a property up by name or address, tolerant to typos and partial input.

    Returns [] (not found), one match, or several (the bot then asks which one).
    Exact name hits win outright, so "The Old Rectory" returns both rectories and
    nothing else. Numbers in the query must appear in the listing, so
    "Apartment 3" never matches "Apartment 13".
    """
    ds = ds or get_dataset()
    q = query.strip().lower().strip(".?!")
    if not q:
        return []
    exact = [p for p in ds.listings if p.property_name.lower() == q or p.address.lower() == q]
    if exact:
        return [PropertyMatch(p, 100.0) for p in exact]

    pc = normalise_postcode(query)
    cleaned = _FILLER.sub(" ", q)
    if pc:
        cleaned = cleaned.replace(pc.lower(), " ").replace(pc.replace(" ", "").lower(), " ")
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned and pc:
        return []  # a bare postcode is not a property reference
    nums = _numbers(cleaned)
    out: list[PropertyMatch] = []
    for p in ds.listings:
        if pc and p.postcode != pc:
            continue
        name, addr = p.property_name.lower(), p.address.lower()
        if nums and not nums <= _numbers(f"{name} {addr}"):
            continue
        score = max(
            fuzz.token_set_ratio(cleaned, name),
            fuzz.token_sort_ratio(cleaned, name),
            fuzz.token_set_ratio(cleaned, addr),
            fuzz.WRatio(cleaned, name),
        )
        if score >= min_score:
            out.append(PropertyMatch(p, float(score)))
    if not out:
        return []
    out.sort(key=lambda m: (-m.score, m.listing.property_id))
    best = out[0].score
    # keep only the clear leaders, so near misses do not drown the right answer
    return [m for m in out if m.score >= best - 2][:5]


def search_properties(
    town: str | None = None,
    postcode: str | None = None,
    category: str | None = None,
    min_bedrooms: int | None = None,
    max_price: int | None = None,
    ds: Dataset | None = None,
    limit: int = MAX_MATCHES,
) -> list[Listing]:
    """Side question search ("anything with 4 beds in Richmond?"). Available listings only."""
    ds = ds or get_dataset()
    pc = normalise_postcode(postcode) if postcode else None
    out = [
        p
        for p in ds.listings
        if p.is_available
        and (not town or town.lower() in (p.town.lower(), p.branch.lower()))
        and (not pc or p.postcode == pc)
        and (not category or p.listing_category == category)
        and (min_bedrooms is None or p.bedrooms >= min_bedrooms)
        and (max_price is None or p.price_gbp <= max_price)
    ]
    out.sort(key=lambda p: p.price_gbp)
    return out[:limit]
