"""Spec-derived Activity Streams 2.0 vocabulary tables.

Sources (primary documents only):
- AS2: https://www.w3.org/TR/activitystreams-core/ (Extends sections; property table)
- AS2 context: https://www.w3.org/ns/activitystreams
- ActivityPub: https://www.w3.org/TR/activitypub/ sections 3.3, 4, 5
- vCard: https://www.w3.org/2006/vcard/ns

``Link`` is a disjoint Core Type (not a subclass of ``Object``).
``Question`` extends ``IntransitiveActivity``.
"""

AP_CONTEXT = "https://www.w3.org/ns/activitystreams"

TYPE_PARENTS: dict[str, str | None] = {
    "Object": None,
    "Link": None,
    "Article": "Object",
    "Document": "Object",
    "Event": "Object",
    "Note": "Object",
    "Place": "Object",
    "Profile": "Object",
    "Relationship": "Object",
    "Tombstone": "Object",
    "Collection": "Object",
    "CollectionPage": "Collection",
    "OrderedCollection": "Collection",
    "OrderedCollectionPage": "CollectionPage",
    "Activity": "Object",
    "IntransitiveActivity": "Activity",
    "Accept": "Activity",
    "TentativeAccept": "Accept",
    "Add": "Activity",
    "Announce": "Activity",
    "Arrive": "IntransitiveActivity",
    "Block": "Ignore",
    "Create": "Activity",
    "Delete": "Activity",
    "Dislike": "Activity",
    "Flag": "Activity",
    "Follow": "Activity",
    "Ignore": "Activity",
    "Invite": "Offer",
    "Join": "Activity",
    "Leave": "Activity",
    "Like": "Activity",
    "Listen": "Activity",
    "Move": "Activity",
    "Offer": "Activity",
    "Question": "IntransitiveActivity",
    "Read": "Activity",
    "Reject": "Activity",
    "Remove": "Activity",
    "TentativeReject": "Reject",
    "Travel": "IntransitiveActivity",
    "Undo": "Activity",
    "Update": "Activity",
    "View": "Activity",
    "Audio": "Document",
    "Image": "Document",
    "Page": "Document",
    "Video": "Document",
    "Mention": "Link",
    "Application": "Object",
    "Group": "Object",
    "Organization": "Object",
    "Person": "Object",
    "Service": "Object",
}

ACTOR_TYPES = frozenset({"Application", "Group", "Organization", "Person", "Service"})

CONTENT_TYPES = frozenset(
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


def ancestors_of(typ: str) -> frozenset[str]:
    chain: set[str] = set()
    current: str | None = typ
    while current is not None:
        chain.add(current)
        current = TYPE_PARENTS.get(current)
    return frozenset(chain)


def descendants_of(typ: str) -> frozenset[str]:
    return frozenset(
        candidate
        for candidate in TYPE_PARENTS
        if candidate != typ and typ in ancestors_of(candidate)
    )


def filter_closure(parent_type: str) -> frozenset[str]:
    """Types selectable for a given --parent-type value."""
    if parent_type == "Actor":
        return ACTOR_TYPES
    if parent_type == "Content":
        return CONTENT_TYPES
    return frozenset({parent_type}) | descendants_of(parent_type)


# kind codes -> how the generator builds values
# ref       : Object | Link value (URI string, embedded object, or Link)
# actor     : actor IRI, embedded actor, or Link where allowed
# address   : actor value or the compact IRI "as:Public"
# media     : Image (URI or object) or Link
# text      : string or language map (content/summary/name)
# items     : collection items list (items/orderedItems)
# collection: Collection/Page/Link value for current/first/last/next/prev/partOf/replies
# options   : Question oneOf/anyOf values
# closed    : Question closed: dateTime | boolean | Object | Link
# source    : AP source {content, mediaType}
_PROPERTY_META: dict[str, dict] = {
    "attachment": {
        "domains": frozenset({"Object"}),
        "functional": False,
        "kind": "ref",
    },
    "attributedTo": {
        "domains": frozenset({"Object", "Link"}),
        "functional": False,
        "kind": "actor",
    },
    "audience": {
        "domains": frozenset({"Object"}),
        "functional": False,
        "kind": "actor",
    },
    "bcc": {"domains": frozenset({"Object"}), "functional": False, "kind": "address"},
    "bto": {"domains": frozenset({"Object"}), "functional": False, "kind": "address"},
    "cc": {"domains": frozenset({"Object"}), "functional": False, "kind": "address"},
    "to": {"domains": frozenset({"Object"}), "functional": False, "kind": "address"},
    "context": {"domains": frozenset({"Object"}), "functional": False, "kind": "ref"},
    "generator": {"domains": frozenset({"Object"}), "functional": False, "kind": "ref"},
    "icon": {"domains": frozenset({"Object"}), "functional": False, "kind": "media"},
    "image": {"domains": frozenset({"Object"}), "functional": False, "kind": "media"},
    "inReplyTo": {"domains": frozenset({"Object"}), "functional": False, "kind": "ref"},
    "location": {"domains": frozenset({"Object"}), "functional": False, "kind": "ref"},
    "preview": {
        "domains": frozenset({"Object", "Link"}),
        "functional": False,
        "kind": "ref",
    },
    "replies": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "collection",
    },
    "tag": {"domains": frozenset({"Object"}), "functional": False, "kind": "ref"},
    "url": {"domains": frozenset({"Object"}), "functional": False, "kind": "ref"},
    "altitude": {"domains": frozenset({"Object"}), "functional": True, "kind": "float"},
    "content": {"domains": frozenset({"Object"}), "functional": False, "kind": "text"},
    "name": {
        "domains": frozenset({"Object", "Link"}),
        "functional": False,
        "kind": "text",
    },
    "summary": {"domains": frozenset({"Object"}), "functional": False, "kind": "text"},
    "duration": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "duration",
    },
    "endTime": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "datetime",
    },
    "published": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "datetime",
    },
    "startTime": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "datetime",
    },
    "updated": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "datetime",
    },
    "actor": {"domains": frozenset({"Activity"}), "functional": False, "kind": "actor"},
    "object": {
        "domains": frozenset({"Activity", "Relationship"}),
        "functional": False,
        "kind": "ref",
    },
    "instrument": {
        "domains": frozenset({"Activity"}),
        "functional": False,
        "kind": "ref",
    },
    "origin": {"domains": frozenset({"Activity"}), "functional": False, "kind": "ref"},
    "result": {"domains": frozenset({"Activity"}), "functional": False, "kind": "ref"},
    "target": {"domains": frozenset({"Activity"}), "functional": False, "kind": "ref"},
    "oneOf": {
        "domains": frozenset({"Question"}),
        "functional": False,
        "kind": "options",
    },
    "anyOf": {
        "domains": frozenset({"Question"}),
        "functional": False,
        "kind": "options",
    },
    "closed": {
        "domains": frozenset({"Question"}),
        "functional": False,
        "kind": "closed",
    },
    "current": {
        "domains": frozenset({"Collection"}),
        "functional": True,
        "kind": "collection",
    },
    "first": {
        "domains": frozenset({"Collection"}),
        "functional": True,
        "kind": "collection",
    },
    "last": {
        "domains": frozenset({"Collection"}),
        "functional": True,
        "kind": "collection",
    },
    "items": {
        "domains": frozenset({"Collection"}),
        "functional": False,
        "kind": "items",
    },
    "totalItems": {
        "domains": frozenset({"Collection"}),
        "functional": True,
        "kind": "nnint",
    },
    "next": {
        "domains": frozenset({"CollectionPage"}),
        "functional": True,
        "kind": "collection",
    },
    "prev": {
        "domains": frozenset({"CollectionPage"}),
        "functional": True,
        "kind": "collection",
    },
    "partOf": {
        "domains": frozenset({"CollectionPage"}),
        "functional": True,
        "kind": "collection",
    },
    "startIndex": {
        "domains": frozenset({"OrderedCollectionPage"}),
        "functional": True,
        "kind": "nnint",
    },
    "accuracy": {
        "domains": frozenset({"Place"}),
        "functional": True,
        "kind": "pct-float",
    },
    "latitude": {"domains": frozenset({"Place"}), "functional": True, "kind": "float"},
    "longitude": {"domains": frozenset({"Place"}), "functional": True, "kind": "float"},
    "radius": {"domains": frozenset({"Place"}), "functional": True, "kind": "nn-float"},
    "units": {"domains": frozenset({"Place"}), "functional": True, "kind": "units"},
    "subject": {
        "domains": frozenset({"Relationship"}),
        "functional": True,
        "kind": "actor",
    },
    "relationship": {
        "domains": frozenset({"Relationship"}),
        "functional": False,
        "kind": "url",
    },
    "describes": {
        "domains": frozenset({"Profile"}),
        "functional": True,
        "kind": "actor",
    },
    "deleted": {
        "domains": frozenset({"Tombstone"}),
        "functional": True,
        "kind": "datetime",
    },
    "formerType": {
        "domains": frozenset({"Tombstone"}),
        "functional": False,
        "kind": "type",
    },
    "href": {"domains": frozenset({"Link"}), "functional": True, "kind": "url"},
    "hreflang": {"domains": frozenset({"Link"}), "functional": True, "kind": "lang"},
    "height": {"domains": frozenset({"Link"}), "functional": True, "kind": "nnint"},
    "width": {"domains": frozenset({"Link"}), "functional": True, "kind": "nnint"},
    "rel": {"domains": frozenset({"Link"}), "functional": False, "kind": "url"},
    "mediaType": {
        "domains": frozenset({"Link", "Object"}),
        "functional": True,
        "kind": "mime",
    },
    # ActivityPub extensions (AP sections 3.3, 4, 5)
    "source": {
        "domains": frozenset({"Object"}),
        "functional": True,
        "kind": "source",
        "extension": "AP",
    },
    "preferredUsername": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "username",
        "extension": "AP",
    },
    "inbox": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "outbox": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "followers": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "following": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "liked": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "likes": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "shares": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "url",
        "extension": "AP",
    },
    "streams": {
        "domains": ACTOR_TYPES,
        "functional": False,
        "kind": "url",
        "extension": "AP",
    },
    "endpoints": {
        "domains": ACTOR_TYPES,
        "functional": True,
        "kind": "endpoints",
        "extension": "AP",
    },
}


def properties_for(typ: str) -> tuple[str, ...]:
    """Properties whose domain includes ``typ`` or one of its ancestors."""
    if typ == "Link" or typ == "Mention":
        scope = frozenset({"Link", "Mention"})
    else:
        scope = ancestors_of(typ)
    return tuple(
        sorted(
            prop
            for prop, meta in _PROPERTY_META.items()
            if set(meta["domains"]) & scope
        )
    )


PROPERTIES_META: dict[str, dict] = _PROPERTY_META
