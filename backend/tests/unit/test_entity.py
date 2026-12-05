"""Entity normalization + extraction + dedup."""

from __future__ import annotations

from app.services.entity_extraction_service import (
    dedupe_entities,
    entity_extraction_service,
    normalize_entity_name,
)
from app.models.entity import Entity


def test_conservative_normalization() -> None:
    assert normalize_entity_name("  TP53 ") == "tp53"
    assert normalize_entity_name("The tumor  suppressor") == "tumor suppressor"
    assert normalize_entity_name("a cell") == "cell"
    assert normalize_entity_name("Cancer's") == "cancer"
    assert normalize_entity_name("(MDM2)") == "mdm2"
    assert normalize_entity_name("   ") == ""
    # conservative: does NOT merge distinct entities
    assert normalize_entity_name("p53") != normalize_entity_name("TP53".casefold() + "x")


def test_distinct_entities_not_overmerged() -> None:
    assert normalize_entity_name("p53") != normalize_entity_name("p53 protein")  # no aggressive stripping


def test_extraction_real() -> None:
    ents = entity_extraction_service.extract("p53 activates TP53 and inhibits MDM2 in human cancer cells.")
    assert ents
    names = {e.name for e in ents}
    assert "p53" in names or "tp53" in names
    assert all(e.type for e in ents)


def test_dedupe_entities() -> None:
    e = Entity(name="tp53", type="GENE_OR_GENE_PRODUCT")
    assert len(dedupe_entities([e, e, Entity(name="tp53", type="GENE_OR_GENE_PRODUCT")])) == 1


def test_empty_text() -> None:
    assert entity_extraction_service.extract("") == []
