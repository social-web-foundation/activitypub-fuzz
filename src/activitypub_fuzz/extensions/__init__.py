"""Offline, type-specific choices of JSON-LD extension terms."""

from copy import deepcopy
from functools import cache

from . import actors, fep, schema, social
from .model import ACTORS, Extension, iri

EXTENSIONS = (
    *social.EXTENSIONS,
    *actors.EXTENSIONS,
    *fep.EXTENSIONS,
    *schema.EXTENSIONS,
)

# Only combine profiles whose terms and value constraints are compatible.
PAIRS = (
    ("webfinger", "manuallyApprovesFollowers"),
    ("thread", "sensitive"),
    ("orderType", "followersOf"),
    ("followersOf", "seekItem"),
    ("canReply", "interactionPolicy"),
    ("manuallyApprovesFollowers", "movedTo"),
    ("headline", "sensitive"),
)


@cache
def variants(typ: str) -> tuple[tuple[Extension, ...], ...]:
    eligible = [ext for ext in EXTENSIONS if typ in ext.domains]
    choices = [(ext,) for ext in eligible]
    for first, second in PAIRS:
        for left in eligible:
            if first not in left.fields:
                continue
            for right in eligible:
                if second in right.fields and left.uri != right.uri:
                    choices.append((left, right))

    # Interleave plain AS2 documents, even for types with few extensions.
    return tuple(
        option
        for start in range(0, len(choices), 3)
        for option in [(), *choices[start : start + 3]]
    ) or ((),)


def _namespace(bindings, prefix, namespace, term):
    key = f"{prefix}:{term}"
    bindings[prefix] = namespace
    bindings[key] = {"@id": namespace + term, "@type": "@id"}
    return key


def _disambiguate(fields, contexts):
    bindings = {}
    if fep.FEP + "a427" in contexts:
        bindings["source"] = "as:source"
        bindings["target"] = {"@id": "as:target", "@type": "@id"}
    if actors.IDENTITY in contexts:
        # Identity v1 binds these core AS2 terms to schema.org.
        bindings.update(
            {
                "Person": "as:Person",
                "Organization": "as:Organization",
                "name": "as:name",
                "url": {"@id": "as:url", "@type": "@id"},
                "image": {"@id": "as:image", "@type": "@id"},
            }
        )
    if "canReply" in fields and "interactionPolicy" in fields:
        policy = fields["interactionPolicy"]
        term = _namespace(bindings, "gts", actors.GTS + "#", "canReply")
        policy[term] = policy.pop("canReply")
        term = _namespace(bindings, "fep171b", fep.FEP + "171b/", "canReply")
        fields[term] = fields.pop("canReply")
    if social.MISCELLANY in contexts and fep.FEP + "7628" in contexts:
        target = fields.pop("movedTo")
        fields[
            _namespace(
                bindings, "as", "https://www.w3.org/ns/activitystreams#", "movedTo"
            )
        ] = target
        fields[_namespace(bindings, "fep7628", fep.FEP + "7628#", "movedTo")] = target
    return bindings


def extend(rng, doc: dict, typ: str, profiles: tuple[Extension, ...]) -> None:
    if not profiles:
        return
    if typ in ACTORS and "id" not in doc:
        doc["id"] = iri("actors")(rng, doc)

    fields = {}
    bindings = {}
    contexts = [doc["@context"]]
    for profile in profiles:
        for key in profile.https_fields:
            if not doc.get(key, "").startswith("https://"):
                doc[key] = iri("actors" if key == "id" else key)(rng, doc)
        additions = {
            key: value
            for key, build in profile.fields.items()
            if (value := build(rng, doc)) is not None
        }
        if additions:
            contexts.extend(profile.contexts)
            if profile.bindings:
                bindings.update(deepcopy(profile.bindings))
            else:
                contexts.append(profile.uri)
            fields.update(additions)
    if not fields:
        return

    contexts = list(dict.fromkeys(contexts))
    bindings.update(_disambiguate(fields, contexts))
    if bindings:
        contexts.append(bindings)
    doc["@context"] = contexts
    for key in ("type", "attachment", "tag", "to"):
        if key in fields and key in doc:
            previous = doc[key]
            items = previous if isinstance(previous, list) else [previous]
            fields[key] = [*items, fields[key]]
    for key, ordered in (("attachment", "orderedAttachment"), ("tag", "orderedTag")):
        if ordered in fields:
            doc.pop(key, None)
    doc.update(fields)
