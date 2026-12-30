"""Fuzz generator: legal AS2 objects with systematic value coverage.

Rules enforced here (beyond the vocabulary tables):
- ``href`` is mandatory on Link/Mention.
- Relationship reifies the triple: subject + relationship term + object.
- Intransitive family (Arrive, Question, Travel) never carries ``object``.
- ``closed`` takes dateTime, boolean, or Object/Link values.
- ``orderedItems`` is used for Ordered collections/pages, ``items`` otherwise.
- ``startIndex`` appears only on OrderedCollectionPage.
- Non-functional properties rotate value forms via a per-property cursor so
  that long runs cover IRIs, embedded Objects, Links, and their combinations.
"""

import json
from pathlib import Path

from activitypub_fuzz import extensions, ids, values
from activitypub_fuzz.vocabulary import (
    ACTOR_TYPES,
    AP_CONTEXT,
    PROPERTIES_META,
    TYPE_PARENTS,
    filter_closure,
    properties_for,
)

INTRANSITIVE = frozenset({"IntransitiveActivity", "Arrive", "Travel", "Question"})

VCARD_ACTOR_TYPE_TERMS = {
    "Person": "vcard:Individual",
    "Organization": "vcard:Organization",
    "Group": "vcard:Group",
}

VCARD_TYPED_CONTENT = {"Place": "vcard:Location"}

ROOT_TYPES = filter_closure("Object")

NOTEISH = ("Note", "Article", "Page", "Document")

ACTOR_TYPE_LIST = sorted(ACTOR_TYPES)

SINGLE_REFERENCES = (("iri",), ("object",), ("link",))
REFERENCE_FORMS = (
    *SINGLE_REFERENCES,
    ("iri", "iri"),
    ("object", "object"),
    ("link", "link"),
    ("iri", "object"),
    ("iri", "link"),
    ("object", "link"),
    ("iri", "object", "link"),
)
ADDRESS_FORMS = (("public",), *REFERENCE_FORMS)
PROPERTY_FORMS = {
    "url": tuple(form for form in REFERENCE_FORMS if "object" not in form),
    "replies": (("iri",), ("object",)),
    "describes": (("iri",), ("object",)),
    "tag": (
        *REFERENCE_FORMS,
        ("mention",),
        ("mention", "mention"),
        ("mention", "object"),
    ),
    "closed": (("datetime",), ("boolean",), *REFERENCE_FORMS),
}


class FuzzGenerator:
    """Deterministic under a fixed seed; one RNG for the whole run."""

    def __init__(self) -> None:
        self._cursor: dict[str, int] = {}
        self._rng = None

    def generate(
        self,
        count: int,
        parent_type: str,
        directory: str | Path,
        seed: int | None = None,
    ) -> list[Path]:
        if count <= 0:
            raise ValueError("count must be a positive integer")
        closure = sorted(filter_closure(parent_type))
        if not ROOT_TYPES.issuperset(closure):
            raise ValueError("document roots must be AS2 Objects")
        self._rng = ids.make_rng(seed)
        self._cursor = {}
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for index in range(1, count + 1):
            typ = closure[(index - 1) % len(closure)]
            document = self.build(self._rng, typ, index)
            path = directory / f"{typ.lower()}-{index}.jsonld"
            path.write_text(
                json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            written.append(path)
        return written

    # ---------------------------------------------------------- structure

    def build(self, rng, typ: str, index: int) -> dict:
        if typ not in ROOT_TYPES:
            raise ValueError("document roots must be AS2 Objects")
        document: dict = {"@context": AP_CONTEXT}
        if rng.random() > 0.1:  # transient objects may omit id (AP 3.1)
            document["id"] = ids.identifier(rng, typ, index)
        document["type"] = self._type_value(rng, typ)

        self._mandatory(rng, document, typ, index)

        for prop in properties_for(typ):
            if prop in document or prop in ("items", "totalItems"):
                continue
            if typ in INTRANSITIVE and prop == "object":
                continue  # Question/Arrive/Travel carry no object
            if typ == "Question" and prop in ("oneOf", "anyOf", "closed"):
                continue
            if prop == "source":
                if rng.random() < 0.5:
                    document[prop] = {
                        "content": (
                            values.sentence(rng)
                            if rng.random() < 0.5
                            else values.markup(rng)
                        ),
                        "mediaType": rng.choice(values.SOURCE_MEDIA_TYPES),
                    }
                continue
            if rng.random() < 0.72:
                self._attach(rng, document, typ, prop, index)

        self._inject_vcard(rng, document, typ)
        choices = extensions.variants(typ)
        key = f"extensions:{typ}"
        if key not in self._cursor:
            self._cursor[key] = rng.randrange(len(choices))
        extensions.extend(rng, document, typ, choices[self._cycle(key, len(choices))])
        return document

    def _type_value(self, rng, typ: str) -> str | list[str]:
        if typ in VCARD_ACTOR_TYPE_TERMS and rng.random() < 0.25:
            return [typ, VCARD_ACTOR_TYPE_TERMS[typ]]
        if typ in VCARD_TYPED_CONTENT and rng.random() < 0.25:
            return [typ, VCARD_TYPED_CONTENT[typ]]
        parent = TYPE_PARENTS.get(typ)
        if parent is not None and parent != "Object" and rng.random() < 0.2:
            return [typ, parent]
        return typ

    def _mandatory(self, rng, document: dict, typ: str, index: int) -> None:
        if typ == "Relationship":
            self._attach_ref(rng, document, typ, "subject", index)
            document["relationship"] = rng.choice(values.REL_TERMS)
            self._attach_ref(rng, document, typ, "object", index)
            return
        if typ == "Profile":
            self._attach_ref(rng, document, typ, "describes", index)
            return
        if typ == "Tombstone":
            document["formerType"] = rng.choice(("Note", "Article", "Page", "Person"))
            if rng.random() < 0.7:
                document["deleted"] = values.datetime_string(rng)
            return
        if typ == "Question":
            options = (None, "oneOf", "anyOf")
            prop = options[self._cycle("question-options", len(options))]
            if prop:
                self._attach_ref(rng, document, typ, prop, index)
            if rng.random() < 0.4:
                self._attach_ref(rng, document, typ, "closed", index)
            return
        if typ in (
            "Collection",
            "OrderedCollection",
            "CollectionPage",
            "OrderedCollectionPage",
        ):
            items = self._reference_values(rng, typ, "items", index)
            if typ.startswith("Ordered"):
                document["orderedItems"] = items
            else:
                document["items"] = items[0] if len(items) == 1 else items
            if rng.random() < 0.7:
                document["totalItems"] = len(items)
            if typ.endswith("Page"):
                self._attach_ref(rng, document, typ, "partOf", index)
                if typ == "OrderedCollectionPage" and rng.random() < 0.7:
                    document["startIndex"] = rng.randrange(0, 10_000)

    # ------------------------------------------------------------ cursors

    def _cycle(self, key: str, length: int) -> int:
        position = self._cursor.get(key, 0)
        self._cursor[key] = position + 1
        return position % length

    # ------------------------------------------------------ property glue

    def _attach(self, rng, document: dict, typ: str, prop: str, index: int) -> None:
        kind = PROPERTIES_META[prop]["kind"]
        if kind in ("ref", "actor", "address", "media", "collection"):
            self._attach_ref(rng, document, typ, prop, index)
            return
        if kind == "endpoints":
            return
        handler = {
            "text": self._attach_text,
            "datetime": self._attach_datetime,
            "duration": self._attach_duration,
            "float": self._attach_flat_float,
            "pct-float": self._attach_flat_float,
            "nn-float": self._attach_flat_float,
            "nnint": self._attach_flat_int,
            "lang": self._attach_flat_lang,
            "mime": self._attach_flat_mime,
            "units": self._attach_flat_units,
            "username": self._attach_flat_username,
            "url": self._attach_flat_uri,
            "type": self._attach_flat_formertype,
        }[kind]
        handler(rng, document, typ, prop, index)

    def _attach_ref(self, rng, doc, typ, prop, index):
        parts = self._reference_values(rng, typ, prop, index)
        doc[prop] = parts[0] if len(parts) == 1 else parts

    def _reference_values(self, rng, typ, prop, index):
        meta = PROPERTIES_META[prop]
        if prop in PROPERTY_FORMS:
            forms = PROPERTY_FORMS[prop]
        elif meta["functional"]:
            forms = SINGLE_REFERENCES
        elif meta["kind"] == "address":
            forms = ADDRESS_FORMS
        else:
            forms = REFERENCE_FORMS

        key = prop
        if (
            typ in ("Link", "Mention")
            or prop == "items"
            or (typ == "Relationship" and prop == "object")
        ):
            key = f"{typ}:{prop}"
        form = forms[self._cycle(key, len(forms))]
        if len(form) == 2 and form[0] == form[1]:
            form = (form[0],) * rng.randrange(2, 5)
        return [self._reference_part(rng, typ, prop, index, part) for part in form]

    def _reference_part(self, rng, typ, prop, index, part):
        if part == "public":
            return "as:Public"
        if part == "mention":
            return self._embedded_link(rng, "Mention", values.actor_uri(rng), index)
        if part == "datetime":
            return values.datetime_string(rng)
        if part == "boolean":
            return rng.choice([True, False])

        kind = PROPERTIES_META[prop]["kind"]
        if kind in ("actor", "address") or (typ == "Relationship" and prop == "object"):
            if part == "object":
                return self._actor_obj(rng)
            iri = values.actor_uri(rng)
        elif kind == "media":
            iri = values.image_uri(rng)
            if part == "object":
                return {
                    "type": "Image",
                    "url": iri,
                    "mediaType": rng.choice(values.IMAGE_MEDIA_TYPES),
                }
            if part == "link":
                return {"type": "Link", "href": iri}
        elif kind == "collection":
            page = prop not in ("partOf", "replies")
            iri = ids.identifier(rng, "page" if page else "collection", index)
            if part == "object":
                return self._collection_obj(rng, typ, iri, page, index)
        elif prop == "location":
            if part == "object":
                return values.place(rng)
            iri = ids.identifier(rng, "place", index)
        elif prop == "tag":
            iri = ids.identifier(rng, "hashtag", index)
            if part == "object":
                return {"type": "Note", "id": iri, "name": "#" + values.word(rng)}
        else:
            if part == "object":
                return self._note_obj(rng)
            iri = values.ref(rng, "note" if prop == "items" else typ, index)

        if part == "link":
            if prop == "url":
                return self._embedded_link(rng, "Link", iri, index)
            return values.media_link(rng, iri)
        if prop == "closed":
            # The AS2 context coerces bare strings here to xsd:dateTime.
            return {"id": iri}
        return iri

    def _attach_text(self, rng, doc, typ, prop, index):
        forms = ("plain", "markup", "map")
        pick = self._cycle(f"text:{prop}", len(forms))
        if pick == 0:
            doc[prop] = values.sentence(rng)
        elif pick == 1:
            doc[prop] = values.markup(rng)
        else:
            doc[prop + "Map"] = values.language_map(rng, values.sentence(rng))

    def _attach_datetime(self, rng, doc, typ, prop, index):
        doc[prop] = values.datetime_string(rng)

    def _attach_duration(self, rng, doc, typ, prop, index):
        doc[prop] = values.duration_string(rng)

    # flat scalars

    def _attach_flat_float(self, rng, doc, typ, prop, index):
        if prop == "accuracy":
            doc[prop] = round(rng.uniform(0.0, 100.0), 2)
        elif prop == "radius":
            doc[prop] = round(rng.uniform(0.5, 500.0), 2)
        else:
            doc[prop] = round(rng.uniform(-90.0, 90.0), 4)

    def _attach_flat_int(self, rng, doc, typ, prop, index):
        doc[prop] = rng.randrange(0, 10_000)

    def _attach_flat_lang(self, rng, doc, typ, prop, index):
        doc[prop] = values.language(rng)

    def _attach_flat_mime(self, rng, doc, typ, prop, index):
        doc[prop] = values.mime(rng)

    def _attach_flat_units(self, rng, doc, typ, prop, index):
        doc[prop] = rng.choice(values.UNITS)

    def _attach_flat_username(self, rng, doc, typ, prop, index):
        doc[prop] = values.username(rng)

    def _attach_flat_uri(self, rng, doc, typ, prop, index):
        doc[prop] = ids.identifier(rng, typ, index)

    def _attach_flat_formertype(self, rng, doc, typ, prop, index):
        doc[prop] = rng.choice(("Note", "Article", "Page", "Person"))

    # ------------------------------------------------------ object builders

    def _embedded_link(self, rng, typ, href, index) -> dict:
        # Only url and tag use this builder, so preview and attributedTo cannot recurse.
        link = {"type": typ, "href": href}
        if typ == "Mention":
            link["name"] = values.display_name(rng)
        for prop in properties_for(typ):
            if prop not in link and rng.random() < 0.5:
                self._attach(rng, link, typ, prop, index)
        return link

    def _collection_obj(self, rng, typ, iri, page, index) -> dict:
        target = "CollectionPage" if page else "Collection"
        if typ.startswith("Ordered"):
            target = "Ordered" + target
        obj = {"type": target, "id": iri}
        if page:
            obj["partOf"] = ids.identifier(rng, "collection", index)
        return obj

    def _actor_obj(self, rng) -> dict:
        actor: dict = {
            "type": rng.choice(ACTOR_TYPE_LIST),
            "id": values.actor_uri(rng),
            "name": values.display_name(rng),
        }
        if rng.random() < 0.5:
            actor["preferredUsername"] = values.username(rng)
        if rng.random() < 0.4:
            actor["inbox"] = values.actor_collection_uri(rng, "inbox")
        return actor

    def _note_obj(self, rng) -> dict:
        note: dict = {
            "type": rng.choice(NOTEISH),
            "id": ids.identifier(rng, "note", rng.randrange(1, 10_000)),
        }
        if rng.random() < 0.5:
            note["name"] = values.word(rng)
        if rng.random() < 0.5:
            note["content"] = values.sentence(rng)
        return note

    # -------------------------------------------------------------- vCard

    def _inject_vcard(self, rng, doc: dict, typ: str) -> None:
        if typ in VCARD_ACTOR_TYPE_TERMS and rng.random() < 0.6:
            user = values.username(rng)
            domain = rng.choice(values.EXAMPLE_DOMAINS)
            doc.setdefault("vcard:hasFN", values.display_name(rng))
            if rng.random() < 0.7:
                doc["vcard:hasEmail"] = f"mailto:{user}@{domain}"
            if rng.random() < 0.6:
                types = list(rng.choice(values.VCARD_TEL_TYPE_SETS))
                doc["vcard:hasTelephone"] = {
                    "type": types[0] if len(types) == 1 else types,
                    "vcard:hasValue": f"tel:+1-555-010{rng.randrange(0, 10)}",
                }
            if rng.random() < 0.6:
                doc["vcard:hasAddress"] = values.vcard_address(rng)
            if rng.random() < 0.5:
                doc["vcard:hasURL"] = f"https://{domain}/users/{user}"
            if rng.random() < 0.35:
                doc["vcard:hasNickname"] = user
            if rng.random() < 0.3:
                doc["vcard:hasUID"] = ids.uuid_string(rng)
            if rng.random() < 0.4:
                doc["vcard:hasOrganizationName"] = rng.choice(
                    (
                        "Example Co.",
                        "Aggregator Example Inc.",
                        "Objectstorage Cooperative",
                    )
                )
        elif typ in VCARD_TYPED_CONTENT and rng.random() < 0.5:
            doc["vcard:hasAddress"] = values.vcard_address(rng)
        elif typ in VCARD_ACTOR_TYPE_TERMS and rng.random() < 0.2:
            doc["vcard:hasEmail"] = f"mailto:{values.username(rng)}@social.example"
