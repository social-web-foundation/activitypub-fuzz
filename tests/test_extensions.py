"""Extension selection, compaction, and interactions with core AS2."""

import base64
import hashlib
import random

from activitypub_fuzz.extensions import EXTENSIONS, extend, variants
from activitypub_fuzz.generator import FuzzGenerator
from activitypub_fuzz.vocabulary import AP_CONTEXT, TYPE_PARENTS, filter_closure

FEP = "https://w3id.org/fep/"
SOCIAL = "https://purl.archive.org/socialweb/"
MISC = "https://purl.archive.org/miscellany"
GTS = "https://gotosocial.org/ns"


def documents(typ, count=96):
    generator = FuzzGenerator()
    rng = random.Random(41)
    return [generator.build(rng, typ, i) for i in range(1, count + 1)]


def test_every_extension_variant_preserves_the_as2_root_type():
    for typ in sorted(filter_closure("Object")):
        for doc in documents(typ, len(variants(typ))):
            types = doc["type"] if isinstance(doc["type"], list) else [doc["type"]]
            assert types[0] == typ
            assert len(types) == len(set(types))
            ctx = doc["@context"]
            if isinstance(ctx, list) and isinstance(ctx[-1], dict):
                assert ctx[-1].get(typ, "as:" + typ) == "as:" + typ


def test_every_profile_has_an_applicable_output():
    rng = random.Random(27)
    for profile in EXTENSIONS:
        assert profile.domains and profile.domains <= TYPE_PARENTS.keys()
        for typ in sorted(profile.domains):
            doc = {
                "@context": AP_CONTEXT,
                "type": typ,
                "id": "https://journal.example/objects/1",
                "attributedTo": "https://journal.example/actors/19",
                "to": "https://social.example/actors/12",
                "inReplyTo": "https://journal.example/objects/2",
                "content": "The seedlings are ready.",
                "nameMap": {"en": "Seedlings", "fr": "Semis"},
            }
            before = dict(doc)
            extend(rng, doc, typ, (profile,))
            urls = [entry for entry in doc["@context"] if isinstance(entry, str)]
            if profile.bindings:
                assert urls == [AP_CONTEXT, *profile.contexts]
                assert doc["@context"][-1] == profile.bindings
            else:
                assert urls == [AP_CONTEXT, *profile.contexts, profile.uri]
            assert any(
                doc.get(key) != before.get(key) for key in profile.fields
            ), profile.uri


def test_inapplicable_terms_do_not_add_a_context():
    doc = {"@context": AP_CONTEXT, "type": "Note"}
    translation = next(ext for ext in EXTENSIONS if ext.uri == FEP + "22cd")
    extend(random.Random(0), doc, "Note", (translation,))
    assert doc == {"@context": AP_CONTEXT, "type": "Note"}


def test_actor_profiles_have_required_https_references():
    docs = documents("Application", 200)
    clients = [doc for doc in docs if "redirectURI" in doc]
    assert clients and all(doc["id"].startswith("https://") for doc in clients)
    publishers = [doc for doc in docs if "pollOnly" in doc]
    assert publishers
    for doc in publishers:
        for key in ("id", "inbox", "outbox"):
            assert doc[key].startswith("https://")


def test_extensions_rotate_with_plain_documents():
    examples = [
        ("Person", SOCIAL + "webfinger", "webfinger"),
        ("Person", MISC, "manuallyApprovesFollowers"),
        ("Note", SOCIAL + "thread/1.0.1", "thread"),
        ("Note", MISC, "sensitive"),
        ("OrderedCollection", FEP + "5711", "followersOf"),
        ("OrderedCollection", SOCIAL + "seekitem/1.0.0", "seekItem"),
        ("OrderedCollection", FEP + "1985", "orderType"),
        ("Event", FEP + "8a8e", "eventStatus"),
        ("Article", FEP + "336f", "coauthors"),
    ]
    for typ, uri, term in examples:
        docs = documents(typ)
        assert any(doc["@context"] == AP_CONTEXT for doc in docs)
        assert any(term in doc for doc in docs), term
        for doc in docs:
            ctx = doc["@context"]
            if ctx != AP_CONTEXT:
                assert isinstance(ctx, list) and ctx[0] == AP_CONTEXT
                urls = [entry for entry in ctx if isinstance(entry, str)]
                assert len(ctx) > 1 and len(urls) == len(set(urls))
                if len(urls) == 1:
                    assert isinstance(ctx[-1], dict) and ctx[-1]
            if term in doc:
                assert uri in ctx


def test_same_name_different_namespaces():
    posts = [doc for doc in documents("Note") if "fep171b:canReply" in doc]
    assert posts
    for post in posts:
        ctx = post["@context"]
        assert FEP + "171b" in ctx and GTS in ctx
        assert ctx[-1]["fep171b"] == FEP + "171b/"
        assert ctx[-1]["gts"] == GTS + "#"
        assert "gts:canReply" in post["interactionPolicy"]
        assert "canReply" not in post
    actors = [doc for doc in documents("Person") if "fep7628:movedTo" in doc]
    assert actors
    for actor in actors:
        assert "movedTo" not in actor
        assert actor["as:movedTo"] == actor["fep7628:movedTo"]
        assert actor["@context"][-1]["fep7628"] == FEP + "7628#"


def test_list_and_set_containers_preserve_single_values():
    docs = documents("Article")
    assert any(len(doc.get("coauthors", [])) == 1 for doc in docs)
    ordered = [doc for doc in docs if "orderedTag" in doc]
    assert ordered
    for doc in ordered:
        assert FEP + "a070" in doc["@context"]
        assert "tag" not in doc and "attachment" not in doc
        assert isinstance(doc["orderedTag"], list)
        assert isinstance(doc["orderedAttachment"], list)


def test_actor_keys_use_the_actor_id_and_only_public_material():
    docs = documents("Person")
    keys = [doc for doc in docs if "publicKey" in doc]
    assert keys
    for doc in keys:
        assert "https://w3id.org/security/v1" in doc["@context"]
        assert doc["publicKey"]["owner"] == doc["id"]
        assert doc["publicKey"]["publicKeyPem"].startswith("-----BEGIN PUBLIC KEY-----")
    methods = [doc for doc in docs if "assertionMethod" in doc]
    assert methods
    for doc in methods:
        (method,) = doc["assertionMethod"]
        assert method["controller"] == doc["id"]
        assert method["type"] == "Multikey"
        assert method["publicKeyMultibase"].startswith("z")
        assert "secretKeyMultibase" not in method


def test_extension_activities_stay_inside_announces():
    docs = documents("Announce")
    for slug, typ in (("db70", "RemoveAll"), ("a427", "ServerMove")):
        matches = [doc for doc in docs if FEP + slug in doc["@context"]]
        assert matches
        for doc in matches:
            activity = doc["object"]
            assert activity["type"] == typ
            assert activity["actor"].startswith("https://")
            if typ == "ServerMove":
                bindings = doc["@context"][-1]
                assert bindings["source"] == "as:source"
                assert bindings["target"]["@id"] == "as:target"
                assert activity["object"].startswith("https://")
            else:
                assert activity["target"].startswith("https://")


def test_embedded_example_namespaces_are_separate():
    seen = set()
    for doc in documents("Document"):
        ctx = doc["@context"]
        if not isinstance(ctx, list):
            continue
        examples = [uri for uri in ctx if isinstance(uri, str) and "888d" in uri]
        if examples:
            assert len(examples) == 1
            seen.update(examples)
            attachments = doc["attachment"]
            if not isinstance(attachments, list):
                attachments = [attachments]
            example = next(
                a
                for a in attachments
                if isinstance(a, dict) and a.get("type") == "SomeType"
            )
            assert example["exampleA"]
            assert example["exampleB"].startswith("https://")
            assert all(n >= 0 for n in example["exampleC"])
    assert len(seen) == 2


def test_digested_document_has_matching_inline_content():
    docs = documents("Note")
    portable = [doc for doc in docs if FEP + "ef61" in doc["@context"]]
    assert portable
    for doc in portable:
        attachments = doc["attachment"]
        if not isinstance(attachments, list):
            attachments = [attachments]
        item = attachments[-1]
        data = base64.b64decode(item["url"].split(",")[1])
        digest = item["digestMultibase"]
        assert digest[0] == "u"
        assert (
            base64.urlsafe_b64decode(digest[1:] + "==")
            == b"\x12\x20" + hashlib.sha256(data).digest()
        )
