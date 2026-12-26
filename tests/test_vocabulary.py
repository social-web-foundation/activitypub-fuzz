"""Vocabulary integrity tests: spec-derived tables must be internally consistent."""

import pytest

from activitypub_fuzz.vocabulary import (
    ACTOR_TYPES,
    CONTENT_TYPES,
    PROPERTIES_META,
    TYPE_PARENTS,
    ancestors_of,
    descendants_of,
    filter_closure,
    properties_for,
)

PARENT_FILTER_EXPECTED = {
    "Actor": frozenset({"Application", "Group", "Organization", "Person", "Service"}),
    "Link": frozenset({"Link", "Mention"}),
    "Collection": frozenset(
        {"Collection", "CollectionPage", "OrderedCollection", "OrderedCollectionPage"}
    ),
}

CONTENT_EXPECTED = frozenset(
    {
        "Article",
        "Audio",
        "Document",
        "Event",
        "Image",
        "Note",
        "Page",
        "Place",
        "Profile",
        "Relationship",
        "Tombstone",
        "Video",
    }
)


def test_parent_tables_are_self_consistent():
    for typ, parent in TYPE_PARENTS.items():
        if parent is not None:
            assert parent in TYPE_PARENTS


def test_actor_closure_exact():
    assert filter_closure("Actor") == PARENT_FILTER_EXPECTED["Actor"]
    assert set(ACTOR_TYPES) == PARENT_FILTER_EXPECTED["Actor"]


def test_content_closure_exact():
    assert filter_closure("Content") == CONTENT_EXPECTED
    assert set(CONTENT_TYPES) == CONTENT_EXPECTED
    assert "Mention" not in filter_closure("Content")


def test_link_closure():
    assert filter_closure("Link") == PARENT_FILTER_EXPECTED["Link"]


def test_collection_closure():
    assert filter_closure("Collection") == PARENT_FILTER_EXPECTED["Collection"]


def test_activity_closure():
    closure = filter_closure("Activity")
    assert "Activity" in closure
    assert "Question" in closure
    assert "Arrive" in closure
    assert "TentativeAccept" in closure
    assert "Note" not in closure
    assert "Person" not in closure
    assert "Link" not in closure


def test_object_closure_all_but_link_family():
    closure = filter_closure("Object")
    all_types = set(TYPE_PARENTS)
    assert closure == all_types - {"Link", "Mention"}


def test_ancestors_of_question():
    assert ancestors_of("Question") == frozenset(
        {"Question", "IntransitiveActivity", "Activity", "Object"}
    )


def test_ancestors_of_tentative_accept():
    assert ancestors_of("TentativeAccept") == frozenset(
        {"TentativeAccept", "Accept", "Activity", "Object"}
    )


def test_descendants_of_collection():
    assert descendants_of("Collection") == frozenset(
        {"CollectionPage", "OrderedCollection", "OrderedCollectionPage"}
    )


def test_properties_for_link():
    props = properties_for("Link")
    for prop in ("href", "hreflang", "height", "width", "rel", "name", "preview"):
        assert prop in props
    assert "content" not in props
    assert "source" not in props


def test_properties_for_mention_inherits_link():
    props = properties_for("Mention")
    assert "href" in props
    assert "height" in props


def test_properties_for_note():
    props = properties_for("Note")
    for prop in ("content", "summary", "name", "attachment", "source"):
        assert prop in props
    assert "href" not in props
    assert "actor" not in props


def test_properties_for_activity():
    props = properties_for("Accept")
    for prop in ("actor", "object", "instrument", "origin", "result", "target"):
        assert prop in props


def test_properties_for_question():
    props = properties_for("Question")
    assert "oneOf" in props
    assert "anyOf" in props
    assert "closed" in props
    assert "actor" in props


def test_properties_for_collection():
    props = properties_for("Collection")
    assert "items" in props
    assert "totalItems" in props


def test_properties_for_collection_page():
    props = properties_for("CollectionPage")
    assert "partOf" in props
    assert "startIndex" not in props


def test_properties_for_ordered_collection_page():
    props = properties_for("OrderedCollectionPage")
    assert "startIndex" in props


def test_properties_for_place():
    props = properties_for("Place")
    assert "latitude" in props
    assert "longitude" in props
    assert "units" in props
    assert "startIndex" not in props


def test_properties_for_relationship():
    props = properties_for("Relationship")
    assert "subject" in props
    assert "relationship" in props
    assert "object" in props


def test_properties_for_tombstone():
    props = properties_for("Tombstone")
    assert "formerType" in props
    assert "deleted" in props


def test_properties_for_actor():
    props = properties_for("Person")
    assert "preferredUsername" in props
    assert "inbox" in props
    assert "endpoints" in props


def test_properties_for_source():
    assert "source" in properties_for("Note")
    assert "source" in properties_for("Person")


def test_property_never_appears_outside_domain():
    for typ in TYPE_PARENTS:
        for prop in properties_for(typ):
            meta = PROPERTIES_META[prop]
            assert frozenset(meta["domains"]) & (ancestors_of(typ) | {typ}), (
                prop,
                typ,
            )


def test_meta_covers_every_type_property():
    closed = frozenset({p for typ in TYPE_PARENTS for p in properties_for(typ)})
    assert closed <= set(PROPERTIES_META)
