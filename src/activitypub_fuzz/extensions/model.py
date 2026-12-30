"""Context contributions to a generated Activity Streams document."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from random import Random

from activitypub_fuzz import ids
from activitypub_fuzz.vocabulary import ACTOR_TYPES, filter_closure

ACTORS = ACTOR_TYPES
POSTS = frozenset({"Note", "Article", "Page"})
COLLECTIONS = filter_closure("Collection")

ValueBuilder = Callable[[Random, dict], object]


@dataclass(frozen=True)
class Extension:
    uri: str
    domains: frozenset[str]
    fields: Mapping[str, ValueBuilder]
    contexts: tuple[str, ...] = ()
    https_fields: tuple[str, ...] = ()
    bindings: Mapping[str, str | dict] | None = None


def iri(path: str) -> ValueBuilder:
    def build(rng, doc):
        return f"https://{rng.choice(ids.EXAMPLE_DOMAINS)}/{path}/{ids.nanoid(rng)}"

    return build


def boolean(rng, doc) -> bool:
    return rng.choice((True, False))
