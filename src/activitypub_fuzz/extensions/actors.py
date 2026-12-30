"""Actor identities, public verification methods, and interaction policies."""

from activitypub_fuzz import values

from .model import ACTORS, POSTS, Extension, boolean, iri

IDENTITY = "https://w3id.org/identity/v1"
SECURITY = "https://w3id.org/security/v1"
DID = "https://www.w3.org/ns/did/v1"
CID = "https://www.w3.org/ns/cid/v1"
MULTIKEY = "https://w3id.org/security/multikey/v1"
GTS = "https://gotosocial.org/ns"

# Public fixtures generated once with OpenSSL. No signing keys are retained.
RSA_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA27m1U/5sUq0pJ+cEfoSS
/p8bCAQ5ZINdazH2h1zEJaHVkynVHsVTccOU6jGJ/jHfhnLvHm+zlsWV9avvIaly
H5ZfYtieozf8ePJ06pJGovcvoOdN9hBNtjH8SU+CLNKklKnZFucWP4eFNRjFxTGK
Ax9+Y02g5BmvZU43IvHkqWlJn8hlUsJiBW9paByq6tefH3ZVHeaKWX/+r1jbYwtq
EAdBuk7/bZA04EVHQXLBnF5cJJxHRR7sBunU2DwQuadrkFw2mq0njH8FUxMHfoex
gpNXbPZvYi6dC/D6MNrjxZ4xlg/Dkz+04Ldvr6T28EFIACaIjtJMAE9twDRiJVDV
4QIDAQAB
-----END PUBLIC KEY-----
"""
ED25519_PUBLIC_KEY = "z6Mkp2uQYTmoBwpxsYooD766gQuT6QBPXJzjNuSvdXkcAXsq"


def _public_key(rng, doc):
    return {
        "id": doc["id"] + "#main-key",
        "type": "CryptographicKey",
        "owner": doc["id"],
        "publicKeyPem": RSA_PUBLIC_KEY,
    }


def _assertion_method(rng, doc):
    return [
        {
            "id": doc["id"] + "#assertion-key",
            "type": "Multikey",
            "controller": doc["id"],
            "publicKeyMultibase": ED25519_PUBLIC_KEY,
        }
    ]


def _policy(rng, doc):
    return {
        "canReply": {
            "automaticApproval": iri("followers")(rng, doc),
            "manualApproval": "as:Public",
        },
        "canLike": {"automaticApproval": "as:Public"},
    }


EXTENSIONS = (
    Extension(SECURITY, ACTORS, {"publicKey": _public_key}),
    Extension(CID, ACTORS, {"verificationMethod": iri("keys")}),
    Extension(MULTIKEY, ACTORS, {"assertionMethod": _assertion_method}, (DID,)),
    Extension(
        IDENTITY,
        frozenset({"Person"}),
        {
            "givenName": lambda rng, doc: values.username(rng).capitalize(),
            "familyName": lambda rng, doc: rng.choice(values.SURNAMES),
        },
    ),
    Extension(GTS, POSTS | {"Question"}, {"interactionPolicy": _policy}),
    Extension(
        GTS,
        ACTORS,
        {
            "hidesToPublicFromUnauthedWeb": boolean,
            "hidesCcPublicFromUnauthedWeb": boolean,
        },
    ),
)
