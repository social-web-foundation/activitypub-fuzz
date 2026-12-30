"""Social Web and Miscellany context terms and their placement."""

import random

from activitypub_fuzz.extensions.social import EXTENSIONS

SOCIAL = "https://purl.archive.org/socialweb/"
MISCELLANY = "https://purl.archive.org/miscellany"


def fields(uri, typ, **properties):
    doc = {"type": typ, **properties}
    rng = random.Random(42)
    return {
        key: build(rng, doc)
        for extension in EXTENSIONS
        if extension.uri == uri and typ in extension.domains
        for key, build in extension.fields.items()
    }


def test_actor_and_collection_properties_are_distinct():
    expected = {
        "blocked/1.0.0": ({"blocked"}, set()),
        "blocks/1.0.0": ({"blocks"}, set()),
        "blocked/2.0.0": ({"blocked", "blocks"}, {"blockedOf", "blocksOf"}),
        "pending/1.0.0": ({"pendingFollowers", "pendingFollowing"}, set()),
        "pending/1.1.0": (
            {"pendingFollowers", "pendingFollowing"},
            {"pendingFollowersOf", "pendingFollowingOf"},
        ),
    }
    for path, (actor_terms, inverse_terms) in expected.items():
        actor = fields(SOCIAL + path, "Person")
        collection = fields(SOCIAL + path, "OrderedCollection")
        assert set(actor) == actor_terms
        assert set(collection) == inverse_terms
        assert all(
            value.startswith("https://") for value in (actor | collection).values()
        )
        assert not fields(SOCIAL + path, "Note")


def test_oauth_versions_and_client_domains():
    flags = {
        "1.0.0": set(),
        "1.1.0": {"universalClientID"},
        "1.2.0": {"universalClientID", "objectIDasClientID"},
        "2.0.0": {"objectIDAsClientID"},
    }
    for version, keys in flags.items():
        uri = SOCIAL + "oauth/" + version
        actor = fields(uri, "Person")
        assert set(actor) == keys
        assert all(isinstance(value, bool) for value in actor.values())
        for typ in ("Application", "Service"):
            assert fields(uri, typ)["redirectURI"].startswith("https://")


def test_thread_and_collection_contexts():
    uri = SOCIAL + "thread/1.0.1"
    assert not any(ext.uri == SOCIAL + "thread/1.0.0" for ext in EXTENSIONS)
    assert set(fields(uri, "Note")) == {"thread"}
    root = "https://garden.example/notes/1"
    for last in (root, {"type": "Note", "id": root}, {"type": "Link", "href": root}):
        items = ["https://garden.example/notes/2", last]
        assert fields(uri, "OrderedCollection", orderedItems=items) == {"root": root}
    assert fields(SOCIAL + "seekitem/1.0.0", "Collection")["seekItem"].startswith(
        "https://"
    )


def test_webfinger_matches_actor():
    actor = fields(
        SOCIAL + "webfinger",
        "Person",
        id="https://garden.example/users/rio",
        preferredUsername="rio",
    )
    assert actor["webfinger"] == "rio@garden.example"


def test_miscellany_terms():
    actor = fields(MISCELLANY, "Group")
    assert isinstance(actor["manuallyApprovesFollowers"], bool)
    assert actor["movedTo"].startswith("https://")
    note = fields(MISCELLANY, "Note")
    assert isinstance(note["sensitive"], bool)


def test_miscellany_tags_include_hashtags_and_sensitive_links():
    rng = random.Random(42)
    tags = [
        profile.fields["tag"](rng, {"type": "Note"})
        for profile in EXTENSIONS
        if profile.uri == MISCELLANY
        and "Note" in profile.domains
        and "tag" in profile.fields
        for _ in range(20)
    ]
    hashtags = [tag for tag in tags if tag["type"] == "Hashtag"]
    assert hashtags
    for tag in hashtags:
        assert tag["href"].startswith("https://")
        assert tag["name"].startswith("#")
    links = [tag for tag in tags if "sensitive" in tag]
    assert {link["type"] for link in links} == {"Link", "Mention"}
    assert all(link["href"] and isinstance(link["sensitive"], bool) for link in links)
