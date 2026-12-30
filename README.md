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
- `--parent-type T` — one of `Object`, `Activity`, `Collection`,
  `Actor`, `Content`. `Actor` covers the five actor types; `Content` covers
  the content-bearing object types. Other families include all subtypes.
- `--seed N` — optional; identical reruns produce byte-identical output.

Files are named `${type}-${index}.jsonld`, where *index* is the position in
the run (one-based), and *type* is the lowercase primary AS2 type.

## What's generated

The generator produces compacted AS2 documents. The official
`https://www.w3.org/ns/activitystreams` context appears on its own or
first in an array of contexts.
The first root type is always `Object` or one of its AS2 subtypes.
`Link` and `Mention` occur only as embedded values.
Each property that accepts both Objects and Links rotates through IRI strings,
embedded Objects, and Links. For multi-valued properties the rotation also
includes arrays of each kind, each pair of kinds, and all three together.
Single values stand alone unless a container such as `@list` or `@set`
preserves the array.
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

## Extension contexts

Generation runs offline. Each primary type cycles through plain AS2 and
applicable extensions, starting at a seed-dependent position. A document
includes an extension URI only when it uses terms from that context.
Short runs may sample only part of the vocabulary.

The [extension registry](src/activitypub_fuzz/extensions/) covers 60 remote
context URIs. It uses one URI per context version. Examples include
`webfinger` on actors, `thread` on posts, `orderType` on ordered collections,
and `eventStatus` on events. Embedded objects can introduce terms too, such
as a `Hashtag` in `tag` or a `Multikey` in `assertionMethod`. Public keys
are fixed examples. The generator does not sign documents.

The generator also uses selected [Schema.org](https://schema.org/) types
and properties. Following [AS2 Core §4.4](https://www.w3.org/TR/activitystreams-core/#activities),
a `Like` can also have the type `LikeAction` and an `actionStatus`.
An inline context maps these names to `https://schema.org/` IRIs.
Only conflicting names use the `schema:` prefix. For example, a `Place`
can also be a `schema:Place` with `geo` coordinates expressed as
`schema:latitude` and `schema:longitude`.

When terms conflict, a final inline context maps qualified names such as
`gts:canReply` and `fep171b:canReply` to their respective IRIs. It also
preserves AS2 mappings when another context defines the same name.
Ordered tags and attachments replace the corresponding unordered property.

The registry uses the [FEP specifications](https://codeberg.org/fediverse/fep),
[Social Web contexts](https://github.com/evanp/socialweb),
[Miscellany](https://purl.archive.org/miscellany),
[GoToSocial](https://gotosocial.org/ns), and the identity and verification
contexts listed in [actors.py](src/activitypub_fuzz/extensions/actors.py).

The following contexts are omitted from generation.

- FEP-3ab2, FEP-a1d1 and FEP-f011 were withdrawn. FEP-d8c8 has malformed JSON.
- FEP-2e40 declares only a prefix. Thread 1.0.0 puts its terms outside
  `@context`, so the generator uses 1.0.1.
- FEP-9967 reserves `Respond` for future work. FEP-c390 identity statements
  and Data Integrity proofs require signing.

## Development

```sh
uv sync          # install dev environment
uv run pytest    # run test suite
uvx black .      # format
```

## License

[CC0-1.0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt) —
to the extent possible under law, the author has waived all copyright.
