"""Coverage of compact references in generated AS2 properties."""

import random

import pytest

from activitypub_fuzz.generator import FuzzGenerator
from activitypub_fuzz.vocabulary import ACTOR_TYPES

REFERENCE_FORMS = {
    "iri",
    "object",
    "link",
    ("iri", "iri"),
    ("object", "object"),
    ("link", "link"),
    ("iri", "object"),
    ("iri", "link"),
    ("link", "object"),
    ("iri", "link", "object"),
}


def documents(typ, count=48):
    generator = FuzzGenerator()
    rng = random.Random(42)
    return [generator.build(rng, typ, i) for i in range(1, count + 1)]


def reference_kind(value, object_types):
    if isinstance(value, str):
        return "public" if value == "as:Public" else "iri"
    if set(value) == {"id"}:
        assert isinstance(value["id"], str)
        return "iri"
    if value["type"] in ("Link", "Mention"):
        assert isinstance(value["href"], str) and value["href"]
        return value["type"].lower()
    if object_types:
        assert value["type"] in object_types
    return "object"


def forms(docs, prop, object_types=None):
    seen = set()
    for doc in docs:
        if prop not in doc:
            continue
        value = doc[prop]
        if prop == "orderedItems":
            assert isinstance(value, list)
            if len(value) == 1:
                value = value[0]
        if isinstance(value, list):
            assert len(value) >= 2
            kinds = sorted({reference_kind(item, object_types) for item in value})
            seen.add(tuple(kinds * 2 if len(kinds) == 1 else kinds))
        else:
            seen.add(reference_kind(value, object_types))
    return seen


def test_activity_reference_forms():
    docs = documents("Create")
    for prop in (
        "attachment",
        "context",
        "generator",
        "inReplyTo",
        "preview",
        "object",
        "instrument",
        "origin",
        "result",
        "target",
    ):
        assert forms(docs, prop) == REFERENCE_FORMS, prop
    for prop in ("actor", "attributedTo", "audience"):
        assert forms(docs, prop, ACTOR_TYPES) == REFERENCE_FORMS, prop
    for prop in ("to", "cc", "bto", "bcc"):
        assert forms(docs, prop, ACTOR_TYPES) == REFERENCE_FORMS | {"public"}, prop
    for prop in ("icon", "image"):
        assert forms(docs, prop, {"Image"}) == REFERENCE_FORMS, prop
    assert forms(docs, "location", {"Place"}) == REFERENCE_FORMS
    assert forms(docs, "tag", {"Note"}) >= REFERENCE_FORMS | {
        "mention",
        ("mention", "mention"),
        ("mention", "object"),
    }
    assert forms(docs, "url") == {
        "iri",
        "link",
        ("iri", "iri"),
        ("link", "link"),
        ("iri", "link"),
    }
    assert forms(docs, "replies", {"Collection", "OrderedCollection"}) == {
        "iri",
        "object",
    }


def test_relationship_reference_forms():
    docs = documents("Relationship")
    assert forms(docs, "subject", ACTOR_TYPES) == {"iri", "object", "link"}
    assert forms(docs, "object", ACTOR_TYPES) == REFERENCE_FORMS


def test_profile_describes_a_single_object():
    assert forms(documents("Profile"), "describes", ACTOR_TYPES) == {"iri", "object"}


def test_question_reference_forms():
    docs = documents("Question", 120)
    assert any("oneOf" not in doc and "anyOf" not in doc for doc in docs)
    assert all(not ("oneOf" in doc and "anyOf" in doc) for doc in docs)
    for prop in ("oneOf", "anyOf"):
        assert forms(docs, prop) == REFERENCE_FORMS
    closed = [doc["closed"] for doc in docs if "closed" in doc]
    assert any(isinstance(value, bool) for value in closed)
    assert any(isinstance(value, str) and value.endswith("Z") for value in closed)
    refs = [doc for doc in docs if isinstance(doc.get("closed"), (dict, list))]
    assert forms(refs, "closed") == REFERENCE_FORMS


@pytest.mark.parametrize(
    "typ",
    ["Collection", "CollectionPage", "OrderedCollection", "OrderedCollectionPage"],
)
def test_collection_reference_forms(typ):
    docs = documents(typ)
    ordered = typ.startswith("Ordered")
    assert forms(docs, "orderedItems" if ordered else "items") == REFERENCE_FORMS
    page = "OrderedCollectionPage" if ordered else "CollectionPage"
    for prop in ("current", "first", "last"):
        assert forms(docs, prop, {page}) == {"iri", "object", "link"}, prop
    if typ.endswith("Page"):
        for prop in ("next", "prev"):
            assert forms(docs, prop, {page}) == {"iri", "object", "link"}, prop
        collection = "OrderedCollection" if ordered else "Collection"
        assert forms(docs, "partOf", {collection}) == {"iri", "object", "link"}
