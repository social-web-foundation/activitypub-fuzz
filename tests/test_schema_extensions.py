"""Schema.org co-types and properties in compacted AS2 documents."""

import random

import pytest

from activitypub_fuzz.extensions import EXTENSIONS, extend, variants
from activitypub_fuzz.generator import FuzzGenerator
from activitypub_fuzz.vocabulary import AP_CONTEXT

SCHEMA = "https://schema.org/"


def documents(typ):
    generator = FuzzGenerator()
    rng = random.Random(41)
    return [generator.build(rng, typ, i + 1) for i in range(len(variants(typ)))]


@pytest.mark.parametrize(
    "typ, action",
    [
        ("Like", "LikeAction"),
        ("Announce", "ShareAction"),
        ("Follow", "FollowAction"),
        ("Question", "AskAction"),
        ("Move", "Action"),
    ],
)
def test_actions_use_bare_terms_and_keep_the_as2_type(typ, action):
    docs = documents(typ)
    assert any(doc["@context"] == AP_CONTEXT for doc in docs)
    matches = [doc for doc in docs if "actionStatus" in doc]
    assert matches
    for doc in matches:
        assert doc["type"][0] == typ
        assert doc["type"][-1] == action
        assert doc["@context"] == [
            AP_CONTEXT,
            {
                action: SCHEMA + action,
                "actionStatus": {"@id": SCHEMA + "actionStatus", "@type": "@id"},
            },
        ]
        assert doc["actionStatus"] in {
            SCHEMA + status + "ActionStatus"
            for status in ("Active", "Completed", "Failed", "Potential")
        }
        if typ == "Question":
            assert "object" not in doc


def test_schema_preserves_vcard_and_core_properties():
    doc = {
        "@context": AP_CONTEXT,
        "type": ["Person", "vcard:Individual"],
        "id": "https://journal.example/actors/19",
        "name": "Garden coordinator",
    }
    profiles = [p for p in EXTENSIONS if p.uri == SCHEMA and "Person" in p.domains]
    assert len(profiles) == 1
    extend(random.Random(1), doc, "Person", tuple(profiles))
    assert doc["type"] == ["Person", "vcard:Individual", "schema:Person"]
    assert doc["name"] == "Garden coordinator"
    assert doc["givenName"] and doc["familyName"]
    assert doc["@context"] == [
        AP_CONTEXT,
        {
            "schema": SCHEMA,
            "givenName": SCHEMA + "givenName",
            "familyName": SCHEMA + "familyName",
        },
    ]


def test_schema_geo_qualifies_only_conflicting_coordinates():
    places = [doc for doc in documents("Place") if "geo" in doc]
    assert places
    for place in places:
        assert place["type"][-1] == "schema:Place"
        assert place["@context"][-1] == {
            "schema": SCHEMA,
            "geo": SCHEMA + "geo",
            "GeoCoordinates": SCHEMA + "GeoCoordinates",
        }
        point = place["geo"]
        assert point["type"] == "GeoCoordinates"
        for key, limit in (("latitude", 90), ("longitude", 180)):
            coordinate = point["schema:" + key]
            assert -limit <= coordinate <= limit
            if key in place:
                assert coordinate == place[key]


@pytest.mark.parametrize(
    "typ, co_type, term",
    [
        ("Application", "SoftwareApplication", "softwareVersion"),
        ("Organization", "schema:Organization", "legalName"),
        ("Article", "schema:Article", "headline"),
        ("Note", "SocialMediaPosting", "keywords"),
        ("Image", "ImageObject", "caption"),
        ("Event", "schema:Event", "maximumAttendeeCapacity"),
    ],
)
def test_schema_terms_rotate_only_with_their_definitions(typ, co_type, term):
    docs = documents(typ)
    assert any(term in doc for doc in docs)
    for doc in docs:
        ctx = doc["@context"]
        bindings = ctx[-1] if isinstance(ctx[-1], dict) else {}
        assert (term in doc) == (bindings.get(term) == SCHEMA + term)
        if term in doc:
            assert doc["type"][0] == typ and doc["type"][-1] == co_type
            if co_type.startswith("schema:"):
                assert bindings["schema"] == SCHEMA and typ not in bindings
            else:
                assert bindings[co_type] == SCHEMA + co_type
                assert "schema" not in bindings


def test_schema_terms_can_accompany_a_remote_extension():
    docs = documents("Article")
    paired = [doc for doc in docs if "headline" in doc and "sensitive" in doc]
    assert paired
    for doc in paired:
        assert doc["@context"][:2] == [
            AP_CONTEXT,
            "https://purl.archive.org/miscellany",
        ]
        assert doc["@context"][-1]["headline"] == SCHEMA + "headline"


def test_media_urls_have_independent_iri_mappings():
    first, second = [
        doc for _ in range(2) for doc in documents("Video") if "contentUrl" in doc
    ]
    assert first["contentUrl"].startswith("https://")
    mapping = first["@context"][-1]["contentUrl"]
    assert mapping == {"@id": SCHEMA + "contentUrl", "@type": "@id"}
    assert mapping is not second["@context"][-1]["contentUrl"]


@pytest.mark.parametrize("typ", ["Collection", "OrderedCollection"])
def test_schema_item_list_counts_compacted_items(typ):
    docs = [doc for doc in documents(typ) if "numberOfItems" in doc]
    assert docs
    for doc in docs:
        assert doc["type"][-1] == "ItemList"
        items = doc.get("items", doc.get("orderedItems"))
        assert doc["numberOfItems"] == (len(items) if isinstance(items, list) else 1)
