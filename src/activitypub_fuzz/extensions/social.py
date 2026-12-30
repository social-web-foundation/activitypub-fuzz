"""Social Web and Miscellany extensions for actors, collections, and posts."""

from urllib.parse import urlsplit

from activitypub_fuzz import values

from .model import ACTORS, COLLECTIONS, POSTS, Extension, boolean, iri

SOCIAL = "https://purl.archive.org/socialweb/"
MISCELLANY = "https://purl.archive.org/miscellany"

CLIENTS = frozenset({"Application", "Service"})
ORDERED = frozenset({"OrderedCollection"})
WHOLE_COLLECTIONS = COLLECTIONS & {"Collection", "OrderedCollection"}
CONTENT = POSTS | {"Audio", "Document", "Image", "Video", "Question", "Event"}


def _webfinger(rng, doc):
    username = doc.get("preferredUsername") or values.username(rng)
    host = urlsplit(doc.get("id", "")).hostname or rng.choice(values.EXAMPLE_DOMAINS)
    return f"{username}@{host}"


def _hashtag(rng, doc):
    word = values.word(rng)
    return {
        "type": "Hashtag",
        "name": "#" + word,
        "href": f"https://social.example/tags/{word}",
    }


def _sensitive_tag(rng, doc):
    if boolean(rng, doc):
        tag = {"type": "Mention", "href": values.actor_uri(rng)}
    else:
        tag = values.media_link(rng, iri("media")(rng, doc))
    tag["sensitive"] = boolean(rng, doc)
    return tag


def _thread_root(rng, doc):
    items = doc.get("orderedItems")
    if items:
        last = items[-1]
        if isinstance(last, str):
            return last
        root = last.get("id") or last.get("href")
        if root:
            return root
    return iri("posts")(rng, doc)


EXTENSIONS = (
    Extension(SOCIAL + "webfinger", ACTORS, {"webfinger": _webfinger}),
    Extension(SOCIAL + "blocked/1.0.0", ACTORS, {"blocked": iri("blocked")}),
    Extension(SOCIAL + "blocks/1.0.0", ACTORS, {"blocks": iri("blocks")}),
    Extension(
        SOCIAL + "blocked/2.0.0",
        ACTORS,
        {"blocked": iri("blocked"), "blocks": iri("blocks")},
    ),
    Extension(SOCIAL + "blocked/2.0.0", ORDERED, {"blockedOf": iri("actors")}),
    Extension(SOCIAL + "blocked/2.0.0", ORDERED, {"blocksOf": iri("actors")}),
    *(
        Extension(
            SOCIAL + "pending/" + version,
            ACTORS,
            {
                "pendingFollowers": iri("pending-followers"),
                "pendingFollowing": iri("pending-following"),
            },
        )
        for version in ("1.0.0", "1.1.0")
    ),
    Extension(
        SOCIAL + "pending/1.1.0",
        WHOLE_COLLECTIONS,
        {"pendingFollowersOf": iri("actors")},
    ),
    Extension(
        SOCIAL + "pending/1.1.0",
        WHOLE_COLLECTIONS,
        {"pendingFollowingOf": iri("actors")},
    ),
    Extension(SOCIAL + "seekitem/1.0.0", WHOLE_COLLECTIONS, {"seekItem": iri("seek")}),
    Extension(
        SOCIAL + "thread/1.0.1", CONTENT | {"Announce"}, {"thread": iri("threads")}
    ),
    Extension(SOCIAL + "thread/1.0.1", ORDERED, {"root": _thread_root}),
    *(
        Extension(
            SOCIAL + "oauth/" + version,
            CLIENTS,
            {"redirectURI": iri("callback")},
            https_fields=("id",),
        )
        for version in ("1.0.0", "1.1.0", "1.2.0", "2.0.0")
    ),
    Extension(SOCIAL + "oauth/1.1.0", ACTORS, {"universalClientID": boolean}),
    Extension(
        SOCIAL + "oauth/1.2.0",
        ACTORS,
        {"universalClientID": boolean, "objectIDasClientID": boolean},
    ),
    Extension(SOCIAL + "oauth/2.0.0", ACTORS, {"objectIDAsClientID": boolean}),
    Extension(
        MISCELLANY,
        ACTORS,
        {"manuallyApprovesFollowers": boolean, "movedTo": iri("actors")},
    ),
    Extension(MISCELLANY, CONTENT, {"sensitive": boolean}),
    Extension(MISCELLANY, CONTENT, {"tag": _sensitive_tag}),
    Extension(MISCELLANY, CONTENT, {"tag": _hashtag}),
)
