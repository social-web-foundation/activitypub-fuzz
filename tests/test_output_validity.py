"""Output validity: generated files must be legal, compacted AS2."""

import json
import re
from pathlib import Path

from activitypub_fuzz.extensions import EXTENSIONS
from activitypub_fuzz.generator import FuzzGenerator
from activitypub_fuzz.vocabulary import (
    ACTOR_TYPES,
    CONTENT_TYPES,
    filter_closure,
    properties_for,
)

AS_CONTEXT = "https://www.w3.org/ns/activitystreams"
ARRAY_TERMS = {
    AS_CONTEXT: {"orderedItems"},
    "https://www.w3.org/ns/did/v1": {"assertionMethod"},
    "https://w3id.org/fep/22cd": {"translations", "translator"},
    "https://w3id.org/fep/336f": {"coauthors"},
    "https://w3id.org/fep/5e53": {"xRobotsTag", "SPC"},
    "https://w3id.org/fep/844e": {"implements"},
    "https://w3id.org/fep/888d": {"exampleC"},
    "https://raw.codeberg.page/fediverse/fep/fep/888d/context-alternate.jsonld": {
        "exampleC"
    },
    "https://w3id.org/fep/8a8e": {"category"},
    "https://w3id.org/fep/a070": {"orderedTag", "orderedAttachment"},
    "https://w3id.org/fep/f799": {"controlledOrigin"},
}
DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$"
)
DURATION_RE = re.compile(
    r"^P(?!$)(\d+Y)?(\d+M)?(\d+W)?(\d+D)?(T(?=\d)(\d+H)?(\d+M)?(\d+(\.\d+)?S)?)?$"
)

FUNCTIONAL = frozenset(
    {
        "accuracy",
        "altitude",
        "current",
        "deleted",
        "describes",
        "duration",
        "endTime",
        "first",
        "height",
        "href",
        "hreflang",
        "id",
        "last",
        "latitude",
        "longitude",
        "mediaType",
        "next",
        "partOf",
        "prev",
        "published",
        "radius",
        "replies",
        "startIndex",
        "startTime",
        "subject",
        "totalItems",
        "units",
        "updated",
        "width",
        "inbox",
        "outbox",
        "followers",
        "following",
        "liked",
        "likes",
        "shares",
        "preferredUsername",
        "endpoints",
        "source",
    }
)


def generate(parent_type, count, seed, tmp_path):
    out = tmp_path / "out" / parent_type.lower()
    FuzzGenerator().generate(
        count=count, parent_type=parent_type, directory=out, seed=seed
    )
    return out, sorted(out.glob("*.jsonld"))


def load_all(files):
    return [(Path(f).name, json.loads(Path(f).read_text())) for f in files]


def top_type(obj):
    t = obj["type"]
    return t[0] if isinstance(t, list) else t


def types_of(obj):
    t = obj["type"]
    return t if isinstance(t, list) else [t]


def contexts(obj):
    context = obj["@context"]
    return context if isinstance(context, list) else [context]


def test_all_files_parse_with_context(tmp_path):
    _, files = generate("Object", 40, 42, tmp_path)
    assert len(files) == 40
    for name, obj in load_all(files):
        assert contexts(obj)[0] == AS_CONTEXT, name
        assert "type" in obj, name


def test_filename_matches_type_and_index(tmp_path):
    _, files = generate("Link", 30, 5, tmp_path)
    assert len(files) == 30
    indexes = sorted(int(p.rsplit("-", 1)[1].split(".")[0]) for p in map(str, files))
    assert indexes == list(range(1, 31))
    for name, obj in load_all(files):
        stem = name[: -len(".jsonld")]
        typ, index = stem.rsplit("-", 1)
        assert 1 <= int(index) <= 30
        as2_types = [t for t in types_of(obj) if not t.startswith("vcard:")]
        assert typ == as2_types[0].lower(), (name, obj["type"])


def test_respects_closure(tmp_path):
    for parent in ("Object", "Link", "Activity", "Collection", "Actor", "Content"):
        closure = filter_closure(parent)
        _, files = generate(parent, 50, 99, tmp_path)
        for name, obj in load_all(files):
            as2_types = [t for t in types_of(obj) if not t.startswith("vcard:")]
            assert set(as2_types) <= closure, (parent, name, as2_types)


def test_compact_terms_belong_to_declared_contexts(tmp_path):
    for name, obj in load_all(generate("Object", 240, 3, tmp_path)[1]):
        allowed = set(properties_for(top_type(obj))) | {"id", "type"}
        for ext in EXTENSIONS:
            if top_type(obj) in ext.domains and ext.uri in contexts(obj):
                allowed.update(ext.fields)
        for entry in contexts(obj):
            if isinstance(entry, dict):
                allowed.update(key for key in entry if ":" in key)
        if top_type(obj).startswith("Ordered"):
            allowed.add("orderedItems")  # compacted form of items on Ordered*
        for key in obj:
            if key.startswith("@") or key.startswith("vcard:"):
                continue
            if key.endswith("Map") and key[: -len("Map")] in allowed:
                continue  # natural-language map variant of a known property
            assert key in allowed, (name, key)


def test_actor_props_on_actors_only(tmp_path):
    for name, obj in load_all(generate("Actor", 30, 8, tmp_path)[1]):
        typ = top_type(obj)
        assert typ in ACTOR_TYPES, name
        for key in ("inbox", "outbox", "preferredUsername", "endpoints"):
            if key in obj:
                assert not isinstance(obj[key], list) or key == "endpoints"


def test_functional_props_single_valued(tmp_path):
    for name, obj in load_all(generate("Object", 80, 77, tmp_path)[1]):
        for key, value in obj.items():
            if key in FUNCTIONAL:
                assert not isinstance(value, list), (name, key)


def test_singleton_arrays_are_compacted(tmp_path):
    def check_properties(obj, containers):
        for key, value in obj.items():
            if key in containers:
                assert isinstance(value, list), (name, key, value)
            elif isinstance(value, list):
                assert len(value) != 1, (name, key, value)
            for child in value if isinstance(value, list) else [value]:
                if isinstance(child, dict):
                    check_properties(child, containers)

    _, files = generate("Object", 240, 42, tmp_path)
    for name, obj in load_all(files):
        containers = set()
        for ctx in contexts(obj):
            if isinstance(ctx, str):
                containers.update(ARRAY_TERMS.get(ctx, ()))
        check_properties(obj, containers)


def test_public_address_uses_compact_iri(tmp_path):
    _, files = generate("Object", 24, 42, tmp_path)
    documents = load_all(files)
    for prop in ("to", "cc", "bto", "bcc"):
        addresses = [obj[prop] for _, obj in documents if prop in obj]
        assert "as:Public" in addresses, prop
        assert f"{AS_CONTEXT}#Public" not in addresses, prop
        assert "Public" not in addresses, prop


def test_link_family_has_href(tmp_path):
    _, files = generate("Link", 30, 21, tmp_path)
    for name, obj in load_all(files):
        assert "href" in obj, name
        assert isinstance(obj["href"], str)


def test_ordered_collections_use_ordered_items(tmp_path):
    _, files = generate("Collection", 40, 13, tmp_path)
    for name, obj in load_all(files):
        t = top_type(obj)
        if t.startswith("Ordered"):
            assert "items" not in obj, (name, "items on Ordered type")
            assert isinstance(obj["orderedItems"], list), name
        elif t in ("Collection", "CollectionPage"):
            assert "orderedItems" not in obj, (name, "orderedItems on unordered")


def test_collection_counts_match_compacted_items(tmp_path):
    _, files = generate("Collection", 80, 13, tmp_path)
    counts = set()
    for name, obj in load_all(files):
        items = obj.get("items", obj.get("orderedItems"))
        if "totalItems" in obj:
            count = len(items) if isinstance(items, list) else 1
            assert obj["totalItems"] == count, name
            counts.add(count)
    assert 1 in counts and max(counts) > 1


def test_start_index_only_on_ordered_collection_page(tmp_path):
    _, files = generate("Collection", 40, 17, tmp_path)
    for name, obj in load_all(files):
        if "startIndex" in obj:
            assert top_type(obj) == "OrderedCollectionPage", name


def test_question_has_at_most_one_option_property(tmp_path):
    _, files = generate("Activity", 120, 31, tmp_path)
    questions = [o for _, o in load_all(files) if top_type(o) == "Question"]
    assert questions, "expected Question objects in Activity run"
    for obj in questions:
        assert not ("oneOf" in obj and "anyOf" in obj), obj.get("id")
        assert "object" not in obj, obj.get("id")


def test_datetime_and_duration_shapes(tmp_path):
    for name, obj in load_all(generate("Object", 80, 55, tmp_path)[1]):
        for key in ("published", "updated", "startTime", "endTime", "deleted"):
            if key in obj:
                assert DATETIME_RE.match(obj[key]), (name, key, obj[key])
        if "duration" in obj:
            assert DURATION_RE.match(obj["duration"]), (name, obj["duration"])


def test_no_bare_third_party_types(tmp_path):
    for name, obj in load_all(generate("Object", 60, 66, tmp_path)[1]):
        for t in types_of(obj):
            if t.startswith("vcard:"):
                continue  # extension co-type under the official AS2 context
            assert t in filter_closure("Object") or t in {"Link", "Mention"}, (name, t)


def test_seed_reproducibility_byte_identical(tmp_path):
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    FuzzGenerator().generate(
        count=25, parent_type="Object", directory=out_a, seed=424242
    )
    FuzzGenerator().generate(
        count=25, parent_type="Object", directory=out_b, seed=424242
    )
    fa = sorted(out_a.glob("*.jsonld"))
    fb = sorted(out_b.glob("*.jsonld"))
    assert [f.name for f in fa] == [f.name for f in fb]
    assert [f.read_bytes() for f in fa] == [f.read_bytes() for f in fb]
