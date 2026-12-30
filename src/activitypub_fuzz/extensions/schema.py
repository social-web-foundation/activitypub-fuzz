"""Schema.org terms alongside AS2 types, following AS2 Core section 4.4."""

from activitypub_fuzz import values
from activitypub_fuzz.vocabulary import PROPERTIES_META, TYPE_PARENTS, filter_closure

from .model import Extension, boolean, iri

SCHEMA = "https://schema.org/"

ACTION_TYPES = {
    "Accept": "AcceptAction",
    "Add": "AddAction",
    "Announce": "ShareAction",
    "Arrive": "ArriveAction",
    "Create": "CreateAction",
    "Delete": "DeleteAction",
    "Dislike": "DislikeAction",
    "Follow": "FollowAction",
    "Ignore": "IgnoreAction",
    "Invite": "InviteAction",
    "Join": "JoinAction",
    "Leave": "LeaveAction",
    "Like": "LikeAction",
    "Listen": "ListenAction",
    "Question": "AskAction",
    "Read": "ReadAction",
    "Reject": "RejectAction",
    "Travel": "TravelAction",
    "Update": "UpdateAction",
    "View": "ViewAction",
}


def _profile(typ, co_type, *, nested=(), **fields):
    bindings = {}

    def compact(term):
        if term in TYPE_PARENTS or term in PROPERTIES_META:
            bindings["schema"] = SCHEMA
            return "schema:" + term
        if term in ("actionStatus", "contentUrl"):
            bindings[term] = {"@id": SCHEMA + term, "@type": "@id"}
        else:
            bindings[term] = SCHEMA + term
        return term

    name = compact(co_type)
    properties = {compact(key): build for key, build in fields.items()}
    for term in nested:
        compact(term)
    return Extension(
        SCHEMA,
        frozenset({typ}),
        {"type": lambda rng, doc: name, **properties},
        bindings=bindings,
    )


def _status(rng, doc):
    state = rng.choice(("Active", "Completed", "Failed", "Potential"))
    return SCHEMA + state + "ActionStatus"


def _geo(rng, doc):
    return {
        "type": "GeoCoordinates",
        "schema:latitude": doc.get("latitude", round(rng.uniform(-90, 90), 4)),
        "schema:longitude": doc.get("longitude", round(rng.uniform(-180, 180), 4)),
    }


def _item_count(rng, doc):
    items = doc.get("orderedItems", doc.get("items", []))
    return len(items) if isinstance(items, list) else 1


EXTENSIONS = (
    *(
        _profile(typ, ACTION_TYPES.get(typ, "Action"), actionStatus=_status)
        for typ in sorted(filter_closure("Activity"))
    ),
    _profile(
        "Person",
        "Person",
        givenName=lambda rng, doc: values.username(rng).capitalize(),
        familyName=lambda rng, doc: rng.choice(values.SURNAMES),
    ),
    _profile(
        "Organization",
        "Organization",
        legalName=lambda rng, doc: f"{values.word(rng).title()} Cooperative",
    ),
    _profile(
        "Application",
        "SoftwareApplication",
        softwareVersion=lambda rng, doc: f"{rng.randint(1, 9)}.{rng.randrange(20)}",
    ),
    _profile("Service", "Service", serviceType=lambda rng, doc: values.word(rng)),
    _profile("Article", "Article", headline=lambda rng, doc: values.sentence(rng)),
    _profile(
        "Note",
        "SocialMediaPosting",
        keywords=lambda rng, doc: rng.sample(values.WORDS, 2),
    ),
    *(
        _profile(typ, work, inLanguage=lambda rng, doc: values.language(rng))
        for typ, work in (
            ("Document", "DigitalDocument"),
            ("Page", "WebPage"),
            ("Profile", "ProfilePage"),
        )
    ),
    *(
        _profile(
            typ,
            typ + "Object",
            caption=lambda rng, doc: values.sentence(rng),
            contentUrl=iri("media"),
        )
        for typ in ("Audio", "Image", "Video")
    ),
    _profile(
        "Event",
        "Event",
        maximumAttendeeCapacity=lambda rng, doc: rng.randint(1, 500),
        isAccessibleForFree=boolean,
    ),
    _profile("Place", "Place", geo=_geo, nested=("GeoCoordinates",)),
    *(
        _profile(typ, "ItemList", numberOfItems=_item_count)
        for typ in ("Collection", "OrderedCollection")
    ),
)
