"""Fediverse Enhancement Proposals, ordered by proposal identifier."""

import base64
import hashlib
from urllib.parse import urlsplit

from activitypub_fuzz import values
from activitypub_fuzz.vocabulary import filter_closure

from .model import ACTORS, COLLECTIONS, POSTS, Extension, boolean, iri

FEP = "https://w3id.org/fep/"
ALTERNATE_888D = (
    "https://raw.codeberg.page/fediverse/fep/fep/888d/context-alternate.jsonld"
)
APPLICATION = frozenset({"Application"})
CONTENT = POSTS | {"Audio", "Document", "Image", "Video"}
WORKS = CONTENT | {"Event"}
WHOLE_COLLECTIONS = COLLECTIONS & {"Collection", "OrderedCollection"}
ORDERED = frozenset({"OrderedCollection"})
ACTIVITIES = filter_closure("Activity")


def _endpoint(term):
    address = iri(term)
    return lambda rng, doc: {term: address(rng, doc)}


def _proposal(doc):
    return doc.get("id") and doc.get("attributedTo") and doc.get("to")


def _purpose(rng, doc):
    if _proposal(doc):
        return rng.choice(("offer", "request"))


def _intent(rng, doc):
    if _proposal(doc):
        return {
            "type": "Intent",
            "id": doc["id"] + "#primary",
            "action": "transfer",
            "resourceConformsTo": iri("resources")(rng, doc),
            "resourceQuantity": {
                "hasUnit": "one",
                "hasNumericalValue": str(rng.randint(1, 24)),
            },
        }


def _translations(rng, doc):
    if "id" not in doc:
        return
    for key in ("contentMap", "nameMap", "summaryMap"):
        versions = doc.get(key, {})
        if len(versions) > 1:
            language = rng.choice(list(versions)[1:])
            translation = {
                "type": "Translation",
                "inLanguage": language,
                "translator": [iri("translators")(rng, doc)],
                "translationOfWork": doc["id"],
            }
            updated = doc.get("updated", doc.get("published"))
            if updated:
                translation["sourceUpdated"] = updated
            return [translation]


def _category(rng, doc):
    source = urlsplit(doc.get("id", ""))
    origin = source.netloc if source.scheme == "https" else "journal.example"
    topic = rng.choice(("Gardening", "Composting", "Seedlings"))
    return {
        "type": "Category",
        "id": f"https://{origin}/categories/{topic.lower()}",
        "name": topic,
        "inScheme": FEP + "2fa1#Topic",
    }


def _search(rng, doc):
    return {"type": "FilterEndpoint", "template": iri("filter")(rng, doc)}


def _license(rng, doc):
    return rng.choice(
        (
            "https://creativecommons.org/licenses/by/4.0/",
            "https://creativecommons.org/publicdomain/zero/1.0/",
        )
    )


def _authenticated(rng, doc):
    for key in ("to", "cc", "bto", "bcc", "audience"):
        value = doc.get(key)
        if value == "as:Public" or isinstance(value, list) and "as:Public" in value:
            return
    return "http://www.w3.org/ns/auth/acl#AuthenticatedAgent"


def _implements(rng, doc):
    return [
        {
            "type": "Link",
            "href": iri("capabilities")(rng, doc),
            "name": "Garden updates",
        }
    ]


def _example_object(rng, doc):
    return {
        "type": "SomeType",
        "exampleA": values.word(rng),
        "exampleB": iri("references")(rng, doc),
        "exampleC": [rng.randrange(100) for _ in range(rng.randint(1, 4))],
    }


def _server_move(rng, doc):
    return {
        "type": "ServerMove",
        "actor": "https://origin.example/actor",
        "object": "https://origin.example/.well-known/server-migration/1",
    }


def _remove_all(rng, doc):
    return {
        "type": "RemoveAll",
        "actor": iri("actors")(rng, doc),
        "target": iri("collections")(rng, doc),
    }


def _digested_attachment(rng, doc):
    data = values.sentence(rng).encode()
    # SHA2-256 multihash, encoded as unpadded base64url multibase.
    digest = b"\x12\x20" + hashlib.sha256(data).digest()
    return {
        "type": "Document",
        "mediaType": "text/plain",
        "url": "data:text/plain;base64," + base64.b64encode(data).decode(),
        "digestMultibase": "u" + base64.urlsafe_b64encode(digest).decode().rstrip("="),
    }


def _export(rng, doc):
    return {
        "id": iri("services")(rng, doc),
        "type": "Export",
        "serviceEndpoint": iri("exports")(rng, doc),
    }


def _ordered(prop):
    def build(rng, doc):
        value = doc.get(prop)
        if value is None:
            value = iri(prop)(rng, doc)
        return value if isinstance(value, list) else [value]

    return build


def _content_url(rng, doc):
    url = iri("content")(rng, doc)
    if rng.choice((True, False)):
        return url
    return {"type": "Link", "href": url, "mediaType": "text/html"}


def _place_endpoints(rng, doc):
    actor = urlsplit(doc.get("id", ""))
    if actor.scheme != "https" or not actor.hostname:
        return None
    return {
        "placeSearch": f"https://{actor.netloc}/nearby/search",
        "placeCoverage": f"https://{actor.netloc}/nearby/coverage",
    }


def _attributions(rng, doc):
    if not doc.get("id"):
        return None
    credit = {
        "type": "Relationship",
        "subject": doc["id"],
        "relationship": "https://schema.org/contributor",
        "object": {"type": "Link", "href": iri("contributors")(rng, doc)},
    }
    return {"type": "Collection", "items": credit, "totalItems": 1}


def _choice(*options):
    return lambda rng, doc: rng.choice(options)


EXTENSIONS = (
    Extension(
        FEP + "0391",
        POSTS,
        {
            "inReplyToProof": lambda rng, doc: (
                iri("add")(rng, doc) if "inReplyTo" in doc else None
            ),
            "contextProof": lambda rng, doc: (
                iri("add")(rng, doc) if "context" in doc else None
            ),
        },
    ),
    Extension(FEP + "0499", ACTORS, {"endpoints": _endpoint("multibox")}),
    Extension(
        FEP + "0837",
        frozenset({"Note"}),
        {"purpose": _purpose, "publishes": _intent},
    ),
    Extension(
        FEP + "1580", ACTORS, {"migration": iri("migration"), "moves": iri("moves")}
    ),
    Extension(
        FEP + "171b",
        POSTS,
        {
            "contextHistory": iri("conversations"),
            "canReply": lambda rng, doc: [
                iri("followers")(rng, doc),
                iri("actors")(rng, doc),
            ],
        },
    ),
    Extension(
        FEP + "1985",
        ORDERED,
        {
            "orderType": lambda rng, doc: rng.choice(
                ("ForwardChronological", "ReverseChronological")
            )
        },
    ),
    Extension(FEP + "22cd", POSTS, {"translations": _translations}),
    Extension(FEP + "268d", ACTORS | CONTENT, {"searchableBy": iri("followers")}),
    Extension(FEP + "2fa1", CONTENT | {"Event"}, {"tag": _category}),
    Extension(
        FEP + "336f",
        CONTENT,
        {"coauthors": lambda rng, doc: [{"id": iri("authorizations")(rng, doc)}]},
    ),
    Extension(FEP + "34c1", WHOLE_COLLECTIONS, {"search": _search}),
    Extension(FEP + "34ec", ACTORS, {"endpoints": _endpoint("notifications")}),
    Extension(
        FEP + "4f18",
        filter_closure("Object"),
        {"networkTime": lambda rng, doc: rng.getrandbits(64)},
    ),
    *(
        Extension(FEP + "5711", WHOLE_COLLECTIONS, {term: iri("posts")})
        for term in ("likesOf", "sharesOf", "repliesOf")
    ),
    *(
        Extension(FEP + "5711", WHOLE_COLLECTIONS, {term: iri("actors")})
        for term in ("followersOf", "followingOf", "likedOf")
    ),
    *(
        Extension(FEP + "5711", ORDERED, {term: iri("actors")})
        for term in ("inboxOf", "outboxOf")
    ),
    Extension(
        FEP + "5e53",
        ACTORS | CONTENT,
        {
            "xRobotsTag": lambda rng, doc: ["noai", "noimageai"],
            "SPC": lambda rng, doc: [1],
        },
    ),
    Extension(FEP + "6757", CONTENT, {"license": _license}),
    Extension(FEP + "6757", ACTORS, {"preferredLicense": _license}),
    Extension(FEP + "7502", ACTIVITIES, {"to": _authenticated}),
    Extension(FEP + "7628", ACTORS, {"movedTo": iri("actors")}),
    Extension(FEP + "7628", ACTORS, {"copiedTo": iri("actors")}),
    Extension(
        FEP + "7aa9", ACTORS, {"featuredCollections": iri("featured-collections")}
    ),
    Extension(
        FEP + "7bad",
        CONTENT,
        {"createActivity": iri("create"), "updateActivity": iri("update")},
    ),
    Extension(
        FEP + "7bad", frozenset({"Tombstone"}), {"deleteActivity": iri("delete")}
    ),
    Extension(FEP + "7bad", frozenset({"Follow"}), {"acceptActivity": iri("accept")}),
    Extension(FEP + "7bad", frozenset({"Follow"}), {"rejectActivity": iri("reject")}),
    Extension(FEP + "7bad", ACTIVITIES, {"undoActivity": iri("undo")}),
    Extension(
        FEP + "7bad",
        WHOLE_COLLECTIONS,
        {"addActivityAsTarget": iri("add"), "removeActivityAsTarget": iri("remove")},
    ),
    Extension(FEP + "844e", APPLICATION, {"implements": _implements}),
    *(
        Extension(uri, frozenset({"Document"}), {"attachment": _example_object})
        for uri in (FEP + "888d", ALTERNATE_888D)
    ),
    Extension(
        FEP + "8a8e",
        frozenset({"Event"}),
        {
            "eventStatus": _choice(
                "EventScheduled", "EventTentative", "EventCancelled", "EventPostponed"
            ),
            "timezone": _choice("America/Toronto", "Europe/Paris", "Asia/Tokyo"),
            "isAllDayEvent": lambda rng, doc: False,
            "displayEndTime": lambda rng, doc: "endTime" in doc and boolean(rng, doc),
            "category": lambda rng, doc: [
                rng.choice(("COMMUNITY", "CRAFTS", "LEARNING"))
            ],
            "eventCommerciality": _choice("nonCommercial", "commercial"),
            "eventMonetization": _choice("free", "payAsYouWish", "fixedPrice"),
            "joinMode": lambda rng, doc: "external",
            "externalParticipationUrl": iri("registration"),
        },
    ),
    Extension(FEP + "8a8e", ACTORS, {"upcomingEvents": iri("events")}),
    Extension(FEP + "8a8e", frozenset({"Image"}), {"isBannerImage": boolean}),
    Extension(
        FEP + "9091",
        ACTORS,
        {"service": _export},
        contexts=("https://www.w3.org/ns/did/v1",),
    ),
    Extension(
        FEP + "a070",
        WORKS,
        {"orderedAttachment": _ordered("attachment"), "orderedTag": _ordered("tag")},
    ),
    Extension(FEP + "a427", frozenset({"Announce"}), {"object": _server_move}),
    Extension(FEP + "ae51", POSTS | {"Document"}, {"contentUrl": _content_url}),
    Extension(
        FEP + "b06c",
        ACTORS,
        {
            "pollOnly": lambda rng, doc: "inbox" in doc and boolean(rng, doc),
            "updateInterval": lambda rng, doc: values.duration_string(rng),
        },
        https_fields=("id", "inbox", "outbox"),
    ),
    Extension(FEP + "bad1", WORKS, {"history": iri("history")}),
    Extension(
        FEP + "c0a8",
        frozenset({"Person"}),
        {"endpoints": lambda rng, doc: {"governableEvents": iri("events")(rng, doc)}},
    ),
    Extension(FEP + "c0e0", WORKS, {"emojiReactions": iri("reactions")}),
    Extension(
        FEP + "c16b",
        POSTS,
        {"htmlMfm": lambda rng, doc: False if "content" in doc else None},
    ),
    Extension(
        FEP + "de8d",
        ACTORS,
        {"endpoints": lambda rng, doc: {"emojiCatalog": iri("emoji")(rng, doc)}},
    ),
    Extension(FEP + "db70", frozenset({"Announce"}), {"object": _remove_all}),
    Extension(
        FEP + "e03f", APPLICATION, {"endpoints": _place_endpoints}, https_fields=("id",)
    ),
    Extension(
        FEP + "e4de",
        APPLICATION,
        {"unattendedSince": lambda rng, doc: values.datetime_string(rng)},
    ),
    Extension(FEP + "ef61", POSTS, {"attachment": _digested_attachment}),
    Extension(FEP + "f12e", WORKS, {"attributions": _attributions}),
    Extension(
        FEP + "f799",
        APPLICATION | {"Service"},
        {
            "controlledOrigin": lambda rng, doc: [
                "https://" + rng.choice(values.EXAMPLE_DOMAINS)
            ]
        },
    ),
    Extension(
        FEP + "f799",
        frozenset({"OrderedCollection"}),
        {"deliveryController": iri("actors")},
    ),
    Extension(FEP + "fe34", WORKS, {"partialObject": lambda rng, doc: False}),
)
