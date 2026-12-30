# activitypub-fuzz

Generate legal [Activity Streams 2.0](https://www.w3.org/TR/activitystreams-core/)
documents for fuzz testing ActivityPub servers and clients.

## Usage

```sh
uv run activitypub-fuzz --count 100 --directory /tmp/fuzz \
  --parent-type Object --seed 42
```

Flags:

- `--count N` — positive integer; generates exactly N documents.
- `--directory DIR` — output directory, created if missing.
- `--parent-type T` — one of `Object`, `Link`, `Activity`, `Collection`,
  `Actor`, `Content`. `Actor` covers the five actor types; `Content` covers
  the content-bearing object types. Other families include all subtypes.
- `--seed N` — optional; identical reruns produce byte-identical output.

Files are named `${type}-${index}.jsonld`, where *index* is the position in
the run (one-based), and *type* is the lowercase primary AS2 type.

## What's generated

Every document is a legal, compacted AS2 document — `@context` is always the
official `https://www.w3.org/ns/activitystreams` IRI, so all property terms
are compact (plus `vcard:` terms from the same context's prefix mapping).
Each property that accepts both Objects and Links rotates through IRI strings,
embedded Objects, and Links. For multi-valued properties the rotation also
includes arrays of each kind, each pair of kinds, and all three together.
Single values stand alone except in `orderedItems`, which is always an array.
Text properties also vary between plain text, markup, and language maps.

ActivityPub extensions are included where the spec defines them: `source`,
`preferredUsername`, `inbox`, `outbox`, `followers`, `following`, `liked`,
`likes`, `shares`, `streams`, and `endpoints` on the five actor types.
Actors and Places may carry vCard typed nodes (`vcard:Individual`,
`vcard:Location`) and `vcard:has*` properties, also under the same context.

Every `Link` and `Mention` has an `href`. A `Relationship` always includes
`subject`, `relationship`, and `object`. A `Question` never carries `object` and
has at most one of `oneOf` and `anyOf`. Open-ended questions omit both.
Only ordered collections and pages use `orderedItems`, and only
`OrderedCollectionPage` uses `startIndex`. Functional properties stay
single-valued. Dates and durations use XML Schema lexical forms.

## Development

```sh
uv sync          # install dev environment
uv run pytest    # run test suite
uvx black .      # format
```

## License

[CC0-1.0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt) —
to the extent possible under law, the author has waived all copyright.
