"""Identifier generation: HTTPS-favoured URIs in varied formats.

Domains follow RFC 6761 special-use names with Evan's preference for
descriptive ``*.example`` hosts; ``did:``, ``urn:uuid:`` and ``tag:`` URIs
round out the scheme mix.
"""

import random
import uuid as uuidlib

CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
NANO_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"

EXAMPLE_DOMAINS = (
    "social.example",
    "objectstorage.example",
    "aggregator.example",
    "microblog.example",
    "files.example",
    "calendar.example",
    "relay.example",
    "gateway.example",
    "chat.example",
    "photos.example",
)

USERNAMES = ("nova", "rio", "sam", "mika", "lin", "kai", "ana", "xu", "quinn", "dev")


def make_rng(seed: int | None = None) -> random.Random:
    return random.Random(seed)


def uuid_string(rng: random.Random) -> str:
    return str(uuidlib.UUID(int=rng.getrandbits(128), version=4))


def ulid(rng: random.Random) -> str:
    """48-bit plausible-ms timestamp + 80-bit randomness, Crockford base32."""
    ms = rng.randrange(1_600_000_000_000, 1_900_000_000_000)
    value = (ms << 80) | rng.getrandbits(80)
    return "".join(CROCKFORD[(value >> shift) & 0x1F] for shift in range(125, -1, -5))


def nanoid(rng: random.Random) -> str:
    return "".join(rng.choice(NANO_ALPHABET) for _ in range(21))


def identifier(rng: random.Random, typ: str, index: int | None = None) -> str:
    typ = typ.lower()
    n = index if index is not None else rng.randrange(1, 10_000)
    domain = rng.choice(EXAMPLE_DOMAINS)
    user = rng.choice(USERNAMES)
    scheme_roll = rng.random()
    if scheme_roll < 0.70:  # HTTPS dominate, six path shapes
        form = rng.randrange(6)
        if form == 0:
            return f"https://{domain}/user/{user}/{typ}/{n}"
        if form == 1:
            return f"https://{domain}/{typ}/{n}"
        if form == 2:
            return f"https://{domain}/{typ}/{ulid(rng)}"
        if form == 3:
            return f"https://{domain}/{typ}/{nanoid(rng)}"
        if form == 4:
            return f"https://{domain}/user/{user}/{typ}/{uuid_string(rng)}"
        return f"https://{domain}/objects/{uuid_string(rng)}"
    if scheme_roll < 0.80:
        method = rng.choice(("web", "plc", "key"))
        if method == "web":
            return f"did:web:{domain}:users:{user}"
        if method == "plc":
            return f"did:plc:{nanoid(rng).replace('_', 'a').replace('-', 'b')[:22]}"
        return "did:key:z" + nanoid(rng).replace("_", "A").replace("-", "B")
    if scheme_roll < 0.90:
        return f"urn:uuid:{uuid_string(rng)}"
    year = rng.randrange(2024, 2027)
    return f"tag:{domain},{year}:{typ}/{n}"
