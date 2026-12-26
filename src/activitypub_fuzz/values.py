"""Random AS2 value builders, including value-range coverage.

Non-functional properties rotate through single strings, embedded objects,
arrays of strings/objects, mixed arrays, and language maps. Functional
properties always carry exactly one value.
"""

import random

from activitypub_fuzz.ids import EXAMPLE_DOMAINS, USERNAMES, identifier, nanoid

LANGS = ("en", "fr", "de", "ga", "mi")

SENTENCES = (
    "A rooftop garden feeds the office through the winter.",
    "Rainwater barrels line the north fence by the tool shed.",
    "The collective votes on new plots every equinox.",
    "Compost turning day falls on the first Saturday of May.",
    "Seedlings harden off in the cold frame until June.",
)

MARKUP_SENTENCES = (
    "<p>A rooftop garden feeds the office through the winter.</p>",
    "<p>Rainwater barrels line the <strong>north fence</strong>.</p>",
    "<p>The collective votes on new plots <em>every equinox</em>.</p>",
)

WORDS = (
    "gardening",
    "vermiculture",
    "seedlings",
    "orchard",
    "apiary",
    "greenhouse",
    "perennials",
    "compost",
    "harvest",
    "polytunnel",
)

SURNAMES = ("Okonkwo", "Okafor", "Balogun", "Mbeki", "Dlamini")

LANGS_FOR_MAP = LANGS

REL_TERMS = (
    "http://purl.org/vocab/relationship/acquaintanceOf",
    "http://purl.org/vocab/relationship/colleagueOf",
    "http://purl.org/vocab/relationship/friendOf",
)

MIME_TYPES = (
    "text/html",
    "text/plain",
    "application/ld+json",
    "image/jpeg",
    "image/png",
    "audio/mpeg",
    "video/mp4",
)

IMAGE_MEDIA_TYPES = ("image/jpeg", "image/png")

SOURCE_MEDIA_TYPES = ("text/html", "text/markdown", "text/bbcode")

LINK_RELS = ("alternate", "canonical", "webmention", "preview", "enclosure")

UNITS = ("cm", "feet", "inches", "km", "m", "miles")

VCARD_TEL_TYPE_SETS = (
    ["vcard:Home", "vcard:Cell"],
    ["vcard:Work", "vcard:Text"],
    ["vcard:Home"],
    ["vcard:Fax", "vcard:Work"],
)

VCARD_ADDRESS_TYPE_SETS = (
    ["vcard:Home", "vcard:Postal"],
    ["vcard:Work", "vcard:Pref"],
    ["vcard:Postal"],
)


def sentence(rng: random.Random) -> str:
    return rng.choice(SENTENCES)


def markup(rng: random.Random) -> str:
    return rng.choice(MARKUP_SENTENCES)


def word(rng: random.Random) -> str:
    return rng.choice(WORDS)


def username(rng: random.Random) -> str:
    return rng.choice(USERNAMES)


def display_name(rng: random.Random) -> str:
    return f"{username(rng).capitalize()} {rng.choice(SURNAMES)}"


def language(rng: random.Random) -> str:
    return rng.choice(LANGS)


def mime(rng: random.Random) -> str:
    return rng.choice(MIME_TYPES)


def image_uri(rng: random.Random) -> str:
    return f"https://{rng.choice(EXAMPLE_DOMAINS)}/media/{nanoid(rng)}.jpg"


def actor_uri(rng: random.Random) -> str:
    return identifier(rng, "actor")


def ref(rng: random.Random, typ: str, index: int) -> str:
    return identifier(rng, typ.lower(), index)


def actor_collection_uri(rng: random.Random, kind: str) -> str:
    return f"https://{rng.choice(EXAMPLE_DOMAINS)}/user/{username(rng)}/{kind}"


def datetime_string(rng: random.Random) -> str:
    year = rng.randrange(2019, 2027)
    month = rng.randrange(1, 13)
    day = rng.randrange(1, 29)
    hour = rng.randrange(0, 24)
    minute = rng.randrange(0, 60)
    second = rng.randrange(0, 60)
    return f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}Z"


def duration_string(rng: random.Random) -> str:
    hours = rng.randrange(1, 12)
    minutes = rng.randrange(1, 60)
    seconds = rng.randrange(1, 60)
    return f"PT{hours}H{minutes}M{seconds}S"


def language_map(rng: random.Random, base: str) -> dict:
    langs = rng.sample(LANGS_FOR_MAP, 2)
    return {lang: f"{base} ({lang})" for lang in langs}


def media_link(rng: random.Random, href: str) -> dict:
    link = {"type": "Link", "href": href}
    if rng.random() < 0.7:
        link["mediaType"] = mime(rng)
    if rng.random() < 0.4:
        link["rel"] = rng.choice(LINK_RELS)
    return link


def place(rng: random.Random) -> dict:
    result = {
        "type": "Place",
        "name": f"{username(rng).capitalize()}'s "
        + rng.choice(("garden", "bench", "greenhouse", "allotment")),
    }
    if rng.random() < 0.7:
        result["latitude"] = round(rng.uniform(-60.0, 70.0), 4)
        result["longitude"] = round(rng.uniform(-180.0, 180.0), 4)
    if rng.random() < 0.3:
        result["radius"] = round(rng.uniform(0.5, 500.0), 2)
        result["units"] = rng.choice(UNITS)
    return result


def vcard_address(rng: random.Random) -> dict:
    street = f"{rng.randrange(10, 9999)} {rng.choice(('Maple', 'Cedar', 'Birch', 'Larch'))} Ave"
    return {
        "type": ["vcard:Address", *rng.choice(VCARD_ADDRESS_TYPE_SETS)],
        "vcard:street-address": street,
        "vcard:locality": rng.choice(
            ("Springfield", "Riverton", "Fairview", "Milford")
        ),
        "vcard:region": rng.choice(("ON", "BC", "NY", "CA")),
        "vcard:country-name": rng.choice(("Canada", "United States")),
        "vcard:postal-code": f"{rng.randrange(10000, 99999)}",
    }
