"""Fuzz generator: legal AS2 objects with systematic value coverage.

Rules enforced here (beyond the vocabulary tables):
- ``href`` is mandatory on Link/Mention.
- Relationship reifies the triple: subject + relationship term + object.
- Intransitive family (Arrive, Question, Travel) never carries ``object``.
- ``closed`` takes dateTime, boolean, or Object/Link values.
- ``orderedItems`` is used for Ordered collections/pages, ``items`` otherwise.
- ``startIndex`` appears only on OrderedCollectionPage.
- Non-functional properties rotate value forms via a per-property cursor so
  that long runs cover string/object/array/mixed ranges.
"""

import json
from pathlib import Path

from activitypub_fuzz import ids, values
from activitypub_fuzz.vocabulary import (
    ACTOR_TYPES,
    AP_CONTEXT,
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

LINK_FAMILY = frozenset({"Link", "Mention"})

NOTEISH = ("Note", "Article", "Page", "Document")

ACTOR_TYPE_LIST = sorted(ACTOR_TYPES)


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
        self._rng = ids.make_rng(seed)
        self._cursor = {}
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        closure = sorted(filter_closure(parent_type))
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
        document: dict = {"@context": AP_CONTEXT}
        if rng.random() > 0.1:  # transient objects may omit id (AP 3.1)
            document["id"] = ids.identifier(rng, typ, index)
        document["type"] = self._type_value(rng, typ)

        self._mandatory(rng, document, typ, index)

        for prop in properties_for(typ):
            if prop in document:
                continue
            if typ in INTRANSITIVE and prop == "object":
                continue  # Question/Arrive/Travel carry no object
            if typ == "Question" and prop in ("oneOf", "anyOf", "closed"):
                continue  # already set as a set in _mandatory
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
        if typ in LINK_FAMILY:
            document["href"] = ids.identifier(rng, typ, index)
            if rng.random() < 0.5:
                document["name"] = values.word(rng)
            if rng.random() < 0.5:
                document["hreflang"] = values.language(rng)
            if rng.random() < 0.5:
                document["mediaType"] = values.mime(rng)
            if rng.random() < 0.4:
                document["height"] = rng.randrange(16, 2048)
            if rng.random() < 0.4:
                document["width"] = rng.randrange(16, 2048)
            return
        if typ == "Relationship":
            document["subject"] = self._actor_obj(rng)
            document["relationship"] = rng.choice(values.REL_TERMS)
            document["object"] = (
                self._actor_obj(rng) if rng.random() < 0.5 else values.actor_uri(rng)
            )
            return
        if typ == "Profile":
            document["describes"] = self._actor_obj(rng)
            return
        if typ == "Tombstone":
            document["formerType"] = rng.choice(("Note", "Article", "Page", "Person"))
            if rng.random() < 0.7:
                document["deleted"] = values.datetime_string(rng)
            return
        if typ == "Question":
            options = [self._note_obj(rng) for _ in range(rng.randrange(2, 5))]
            roll = rng.random()
            if roll < 0.75:
                document["oneOf" if roll < 0.45 else "anyOf"] = options
            else:
                document["oneOf"] = options
                document["anyOf"] = self._note_obj(rng)
            if rng.random() < 0.4:
                closed_roll = rng.random()
                if closed_roll < 0.5:
                    document["closed"] = values.datetime_string(rng)
                elif closed_roll < 0.8:
                    document["closed"] = rng.choice([True, False])
                else:
                    document["closed"] = {
                        "type": "Note",
                        "content": values.sentence(rng),
                    }
            return
        if typ in (
            "Collection",
            "OrderedCollection",
            "CollectionPage",
            "OrderedCollectionPage",
        ):
            item_count = self._attach_items(rng, document, typ, "items", index)
            if rng.random() < 0.7:
                document["totalItems"] = item_count
            if typ.endswith("Page"):
                document["partOf"] = ids.identifier(rng, typ, index)
                if rng.random() < 0.5:
                    document["next"] = ids.identifier(rng, typ, index)
                if rng.random() < 0.5:
                    document["prev"] = ids.identifier(rng, typ, index)
                if typ == "OrderedCollectionPage" and rng.random() < 0.7:
                    document["startIndex"] = rng.randrange(0, 10_000)
            return
        if typ in INTRANSITIVE:
            return  # Question handled above; Arrive/Travel rely on actor/object range

    def _type_matches_object(self, typ: str, prop: str) -> dict | str:
        return self._note_obj(self._rng)

    # ------------------------------------------------------------ cursors

    def _cycle(self, key: str, length: int) -> int:
        position = self._cursor.get(key, 0)
        self._cursor[key] = position + 1
        return position % length

    # ------------------------------------------------------ property glue

    def _attach(self, rng, document: dict, typ: str, prop: str, index: int) -> None:
        kind = self._kind(prop)
        if prop == "location":
            handler = self._attach_location
        elif prop == "tag":
            handler = self._attach_tag
        elif prop == "url":
            handler = self._attach_url
        elif prop == "items":
            handler = self._attach_items
        elif prop in ("oneOf", "anyOf", "closed", "source", "endpoints"):
            handler = lambda r, d, t, p, i: None  # handled in _mandatory/skip
        else:
            handler = {
                "ref": self._attach_ref,
                "actor": self._attach_actor,
                "address": self._attach_address,
                "media": self._attach_media,
                "text": self._attach_text,
                "collection": self._attach_collection,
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

    def _kind(self, prop: str) -> str:
        from activitypub_fuzz.vocabulary import PROPERTIES_META

        return PROPERTIES_META[prop]["kind"]

    def _attach_ref(self, rng, doc, typ, prop, index):
        forms = ("uri", "object", "uri-array", "object-array", "mixed-array", "link")
        pick = self._cycle(f"ref:{prop}", len(forms))
        if pick == 0:
            doc[prop] = values.ref(rng, typ, index)
        elif pick == 1:
            doc[prop] = self._context_obj(rng, prop)
        elif pick == 2:
            doc[prop] = [
                values.ref(rng, typ, index) for _ in range(rng.randrange(2, 4))
            ]
        elif pick == 3:
            doc[prop] = [
                self._context_obj(rng, prop) for _ in range(rng.randrange(2, 3))
            ]
        elif pick == 4:
            doc[prop] = [values.ref(rng, typ, index), self._context_obj(rng, prop)]
        else:
            doc[prop] = values.media_link(rng, values.ref(rng, typ, index))

    def _attach_actor(self, rng, doc, typ, prop, index):
        if self._cycle(f"actor:{prop}", 2) == 0:
            doc[prop] = values.actor_uri(rng)
        else:
            doc[prop] = self._actor_obj(rng)

    def _attach_address(self, rng, doc, typ, prop, index):
        forms = ("uri", "public", "object", "uri-array", "mixed")
        pick = self._cycle(f"address:{prop}", len(forms))
        if pick == 0:
            doc[prop] = values.actor_uri(rng)
        elif pick == 1:
            doc[prop] = "https://www.w3.org/ns/activitystreams#Public"
        elif pick == 2:
            doc[prop] = self._actor_obj(rng)
        elif pick == 3:
            doc[prop] = [values.actor_uri(rng), values.actor_uri(rng)]
        else:
            doc[prop] = [values.actor_uri(rng), self._actor_obj(rng)]

    def _attach_media(self, rng, doc, typ, prop, index):
        forms = ("uri", "image", "link", "mixed")
        pick = self._cycle(f"media:{prop}", len(forms))
        if pick == 0:
            doc[prop] = values.image_uri(rng)
        elif pick == 1:
            doc[prop] = {
                "type": "Image",
                "url": values.image_uri(rng),
                "mediaType": rng.choice(values.IMAGE_MEDIA_TYPES),
            }
        elif pick == 2:
            doc[prop] = {"type": "Link", "href": values.image_uri(rng)}
        else:
            doc[prop] = [
                values.image_uri(rng),
                {"type": "Image", "url": values.image_uri(rng)},
            ]

    def _attach_text(self, rng, doc, typ, prop, index):
        forms = ("plain", "markup", "map")
        pick = self._cycle(f"text:{prop}", len(forms))
        if pick == 0:
            doc[prop] = values.sentence(rng)
        elif pick == 1:
            doc[prop] = values.markup(rng)
        else:
            doc[prop + "Map"] = values.language_map(rng, values.sentence(rng))

    def _attach_items(self, rng, doc, typ, prop, index) -> int:
        key = "orderedItems" if typ.startswith("Ordered") else "items"
        forms = ("objects", "uris", "mixed", "links")
        pick = self._cycle(f"items:{typ}", len(forms))
        if pick == 0:
            items = [self._note_obj(rng) for _ in range(rng.randrange(2, 5))]
        elif pick == 1:
            items = [
                ids.identifier(rng, "note", index) for _ in range(rng.randrange(2, 5))
            ]
        elif pick == 2:
            items = [
                ids.identifier(rng, "note", index),
                self._note_obj(rng),
                values.actor_uri(rng),
            ]
        else:
            items = [values.media_link(rng, ids.identifier(rng, "note", index))]
        doc[key] = items[0] if key == "items" and len(items) == 1 else items
        return len(items)

    def _attach_location(self, rng, doc, typ, prop, index):
        if self._cycle("location", 2) == 0:
            doc[prop] = values.place(rng)
        else:
            doc[prop] = ids.identifier(rng, "place", index)

    def _attach_tag(self, rng, doc, typ, prop, index):
        forms = ("mention", "hashtag", "mention-array", "mixed")
        pick = self._cycle(f"tag:{prop}", len(forms))
        if pick == 0:
            doc[prop] = {
                "type": "Mention",
                "href": values.actor_uri(rng),
                "name": values.display_name(rng),
            }
        elif pick == 1:
            doc[prop] = {
                "type": "Note",
                "id": ids.identifier(rng, "hashtag", index),
                "name": "#" + values.word(rng),
            }
        elif pick == 2:
            doc[prop] = [
                {
                    "type": "Mention",
                    "href": values.actor_uri(rng),
                    "name": values.display_name(rng),
                }
                for _ in range(rng.randrange(2, 3))
            ]
        else:
            doc[prop] = [
                {"type": "Mention", "href": values.actor_uri(rng)},
                {"type": "Note", "name": "#" + values.word(rng)},
            ]

    def _attach_url(self, rng, doc, typ, prop, index):
        forms = ("uri", "link", "uri-array", "mixed")
        pick = self._cycle("url", len(forms))
        if pick == 0:
            doc[prop] = ids.identifier(rng, typ, index)
        elif pick == 1:
            doc[prop] = values.media_link(rng, ids.identifier(rng, typ, index))
        elif pick == 2:
            doc[prop] = [
                ids.identifier(rng, typ, index) for _ in range(rng.randrange(2, 3))
            ]
        else:
            doc[prop] = [
                ids.identifier(rng, typ, index),
                values.media_link(rng, ids.identifier(rng, typ, index)),
            ]

    def _attach_collection(self, rng, doc, typ, prop, index):
        forms = ("object", "uri", "link")
        pick = self._cycle(f"coll:{prop}", len(forms))
        if pick == 0:
            page_type = (
                "OrderedCollectionPage"
                if typ.startswith("Ordered")
                else "CollectionPage"
            )
            doc[prop] = {
                "type": page_type,
                "id": ids.identifier(rng, "page", index),
                "partOf": ids.identifier(rng, "collection", index),
            }
        elif pick == 1:
            doc[prop] = ids.identifier(rng, "collection", index)
        else:
            doc[prop] = values.media_link(rng, ids.identifier(rng, "collection", index))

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

    def _context_obj(self, rng, prop: str) -> dict:
        if prop == "location":
            return values.place(rng)
        return self._note_obj(rng)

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
