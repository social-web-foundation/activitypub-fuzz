"""Checks for FEP terms whose values depend on the surrounding AS2 object."""

import random
from urllib.parse import urlsplit

import pytest

from activitypub_fuzz.extensions.fep import EXTENSIONS


def profiles(slug, typ):
    return [
        profile
        for profile in EXTENSIONS
        if profile.uri == f"https://w3id.org/fep/{slug}" and typ in profile.domains
    ]


def fields(slug, typ, **properties):
    (profile,) = profiles(slug, typ)
    rng = random.Random(42)
    doc = {"type": typ, **properties}
    return {
        key: value
        for key, build in profile.fields.items()
        if (value := build(rng, doc)) is not None
    }


@pytest.mark.parametrize("slug,term", [("0499", "multibox"), ("34ec", "notifications")])
def test_endpoints_are_nested_on_actors(slug, term):
    endpoint = fields(slug, "Person")["endpoints"]
    assert endpoint[term].startswith("https://")
    assert not profiles(slug, "Note")


def test_proof_references_require_the_corresponding_relation():
    assert not fields("0391", "Note")
    reply = fields("0391", "Note", inReplyTo="https://social.example/notes/2")
    assert set(reply) == {"inReplyToProof"}
    assert reply["inReplyToProof"].startswith("https://")
    context = fields("0391", "Article", context="https://social.example/topics/7")
    assert set(context) == {"contextProof"}


def test_marketplace_intents_are_attached_to_complete_proposals():
    assert not fields("0837", "Note")
    proposal = "https://market.example/offers/17"
    terms = fields(
        "0837",
        "Note",
        id=proposal,
        attributedTo="https://market.example/actors/3",
        to="as:Public",
    )
    assert terms["purpose"] in {"offer", "request"}
    intent = terms["publishes"]
    assert intent["type"] == "Intent"
    assert intent["id"] == proposal + "#primary"
    assert intent["action"] == "transfer"
    assert intent["resourceConformsTo"].startswith("https://")
    assert intent["resourceQuantity"]["hasUnit"] == "one"


def test_translation_refers_to_an_existing_localization_and_source():
    source = "https://journal.example/articles/2"
    assert not fields("22cd", "Article", id=source)
    translations = fields(
        "22cd",
        "Article",
        id=source,
        contentMap={"en": "Spring", "fr": "Printemps"},
        published="2026-04-05T12:00:00Z",
    )["translations"]
    assert len(translations) == 1
    entry = translations[0]
    assert entry["type"] == "Translation"
    assert entry["inLanguage"] == "fr"
    assert entry["translationOfWork"] == source
    assert entry["translator"][0].startswith("https://")
    assert entry["sourceUpdated"] == "2026-04-05T12:00:00Z"


def test_categories_are_embedded_in_tags_at_the_source_origin():
    category = fields("2fa1", "Event", id="https://calendar.example/events/39")["tag"]
    assert category["type"] == "Category"
    assert category["name"]
    assert category["id"].startswith("https://calendar.example/")
    assert category["inScheme"] == "https://w3id.org/fep/2fa1#Topic"


def test_set_and_list_containers_are_preserved():
    credits = fields("336f", "Video")["coauthors"]
    assert credits[0]["id"].startswith("https://")
    signals = fields("5e53", "Person")
    assert signals["SPC"] == [1]
    assert "noai" in signals["xRobotsTag"]


def test_collection_terms_follow_the_collection_type():
    assert not profiles("1985", "Collection")
    assert fields("1985", "OrderedCollection")["orderType"] in {
        "ForwardChronological",
        "ReverseChronological",
    }
    search = fields("34c1", "Collection")["search"]
    assert search["type"] == "FilterEndpoint"
    assert search["template"].startswith("https://")
    inverse = profiles("5711", "Collection")
    assert inverse and all(len(profile.fields) == 1 for profile in inverse)


def test_actor_migration_alternatives_are_separate():
    alternatives = profiles("7628", "Person")
    assert {tuple(profile.fields) for profile in alternatives} == {
        ("movedTo",),
        ("copiedTo",),
    }
    assert not profiles("7628", "Move")


def test_authenticated_audience_is_not_added_to_public_activities():
    assert not fields("7502", "Create", cc="as:Public")
    assert not fields(
        "7502", "Create", to=["as:Public", "https://social.example/actors/4"]
    )
    assert (
        fields("7502", "Create")["to"]
        == "http://www.w3.org/ns/auth/acl#AuthenticatedAgent"
    )


def test_event_terms_follow_their_domains_and_containers():
    event = fields("8a8e", "Event")
    assert event["eventStatus"] in {
        "EventScheduled",
        "EventTentative",
        "EventCancelled",
        "EventMovedOnline",
        "EventPostponed",
        "EventRescheduled",
    }
    assert event["eventCommerciality"] in ("commercial", "nonCommercial")
    assert event["eventMonetization"] in ("free", "fixedPrice", "payAsYouWish")
    assert isinstance(event["isAllDayEvent"], bool)
    assert isinstance(event["category"], list) and event["category"]
    assert set(fields("8a8e", "Image")) == {"isBannerImage"}
    assert set(fields("8a8e", "Person")) == {"upcomingEvents"}
    assert not profiles("8a8e", "Note")


def test_ordered_properties_retain_singletons_and_multiple_values():
    attachment = {"type": "Image", "url": "https://photos.example/pics/1"}
    tags = ["https://garden.example/tags/ivy", "https://garden.example/tags/moss"]
    post = fields("a070", "Article", attachment=attachment, tag=tags)
    assert post["orderedAttachment"] == [attachment]
    assert post["orderedTag"] == tags


def test_export_service_uses_did_scope():
    export = next(ext for ext in EXTENSIONS if ext.uri.endswith("/9091"))
    assert "https://www.w3.org/ns/did/v1" in export.contexts
    service = fields("9091", "Person", id="https://garden.example/actor")["service"]
    assert service["type"] == "Export"
    assert service["serviceEndpoint"].startswith("https://")
    assert service["id"].startswith("https://")


def test_nested_endpoints_and_origin():
    assert set(fields("c0a8", "Person")["endpoints"]) == {"governableEvents"}
    assert set(fields("de8d", "Person")["endpoints"]) == {"emojiCatalog"}
    endpoints = fields("e03f", "Application", id="https://garden.example/app")[
        "endpoints"
    ]
    assert set(endpoints) == {"placeSearch", "placeCoverage"}
    assert all(url.startswith("https://garden.example/") for url in endpoints.values())
    assert not fields("e03f", "Application", id="urn:example:app")
    assert not profiles("e03f", "Person")


def test_application_capabilities_and_controller_sets():
    capabilities = fields("844e", "Application")["implements"]
    assert isinstance(capabilities, list) and capabilities[0]["href"].startswith(
        "https://"
    )
    origins = fields("f799", "Application")["controlledOrigin"]
    assert isinstance(origins, list) and origins
    for origin in origins:
        assert origin.startswith("https://") and not urlsplit(origin).path
    assert fields("f799", "OrderedCollection")["deliveryController"].startswith(
        "https://"
    )


def test_attributions_embed_a_relationship():
    work = "https://garden.example/article/5"
    assert not fields("f12e", "Article")
    credits = fields("f12e", "Article", id=work)["attributions"]
    assert credits["type"] == "Collection"
    credit = credits["items"]
    assert credit["type"] == "Relationship"
    assert credit["subject"] == work
    assert credit["object"]["type"] == "Link"
    assert credit["object"]["href"].startswith("https://")


def test_content_flags_and_polling():
    assert not fields("c16b", "Article")
    assert fields("c16b", "Note", content="A tomato plant.")["htmlMfm"] is False
    poll = fields("b06c", "Service")
    assert poll["pollOnly"] is False
    assert poll["updateInterval"].startswith("PT")
    assert fields("e4de", "Application")["unattendedSince"].endswith("Z")
