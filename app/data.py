"""Loads the three CSVs once and exposes them as typed, normalised structures."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import get_settings
from app.parsing import normalise_postcode


@dataclass(frozen=True)
class Listing:
    property_id: str
    property_name: str
    address: str
    town: str
    postcode: str
    listing_category: str  # new_build | resale
    property_type: str
    bedrooms: int
    bathrooms: int
    price_gbp: int
    status: str  # available | under_offer | sold
    description: str
    branch: str
    listed_date: str

    @property
    def is_available(self) -> bool:
        return self.status == "available"

    def card(self) -> dict:
        """Small dict for the UI and for showing matches."""
        return {
            "property_id": self.property_id,
            "name": self.property_name,
            "address": self.address,
            "town": self.town,
            "postcode": self.postcode,
            "category": self.listing_category,
            "type": self.property_type,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "price_gbp": self.price_gbp,
            "status": self.status,
        }


@dataclass(frozen=True)
class FaqItem:
    faq_id: str
    category: str
    question: str
    answer: str


@dataclass(frozen=True)
class Dataset:
    listings: tuple[Listing, ...]
    seller_postcodes: frozenset[str]
    faqs: tuple[FaqItem, ...]

    def by_id(self, property_id: str) -> Listing | None:
        return next((p for p in self.listings if p.property_id == property_id), None)


def _rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_dataset(data_dir: Path) -> Dataset:
    listings = tuple(
        Listing(
            property_id=r["property_id"],
            property_name=r["property_name"],
            address=r["address"],
            town=r["town"],
            postcode=normalise_postcode(r["postcode"]) or r["postcode"].strip().upper(),
            listing_category=r["listing_category"].strip(),
            property_type=r["property_type"],
            bedrooms=int(r["bedrooms"]),
            bathrooms=int(r["bathrooms"]),
            price_gbp=int(r["price_gbp"]),
            status=r["status"].strip(),
            description=r["description"],
            branch=r["branch"],
            listed_date=r["listed_date"],
        )
        for r in _rows(data_dir / "properties_for_buyers.csv")
    )
    seller = frozenset(
        pc for pc in (normalise_postcode(r["postcode"]) for r in _rows(data_dir / "seller_coverage.csv")) if pc
    )
    faqs = tuple(FaqItem(r["faq_id"], r["category"], r["question"], r["answer"]) for r in _rows(data_dir / "faq.csv"))
    return Dataset(listings, seller, faqs)


@lru_cache
def get_dataset() -> Dataset:
    return load_dataset(get_settings().data_dir)
