"""CLI contract tests."""

import json

import pytest

from activitypub_fuzz.cli import build_parser, main


def test_parser_accepts_three_flags(tmp_path):
    parser = build_parser()
    args = parser.parse_args(
        ["--count", "5", "--directory", str(tmp_path), "--parent-type", "Actor"]
    )
    assert args.count == 5
    assert args.parent_type == "Actor"


def test_reject_nonpositive_count(tmp_path):
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(
            ["--count", "0", "--directory", str(tmp_path), "--parent-type", "Object"]
        )
    with pytest.raises(SystemExit):
        parser.parse_args(
            ["--count", "-3", "--directory", str(tmp_path), "--parent-type", "Object"]
        )


@pytest.mark.parametrize("parent", ["Note", "Link", "Mention"])
def test_reject_bad_parent_type(tmp_path, parent):
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(
            ["--count", "5", "--directory", str(tmp_path), "--parent-type", parent]
        )


def test_main_creates_directory_and_files(tmp_path):
    target = tmp_path / "deep" / "nested"
    rc = main(
        [
            "--count",
            "5",
            "--directory",
            str(target),
            "--parent-type",
            "Collection",
            "--seed",
            "11",
        ]
    )
    assert rc == 0
    files = sorted(target.glob("*.jsonld"))
    assert len(files) == 5
    for f in files:
        obj = json.loads(f.read_text())
        context = obj["@context"]
        first = context[0] if isinstance(context, list) else context
        assert first == "https://www.w3.org/ns/activitystreams"


def test_main_reproducible_with_seed(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    main(
        [
            "--count",
            "10",
            "--directory",
            str(a),
            "--parent-type",
            "Object",
            "--seed",
            "77",
        ]
    )
    main(
        [
            "--count",
            "10",
            "--directory",
            str(b),
            "--parent-type",
            "Object",
            "--seed",
            "77",
        ]
    )
    fa = sorted(a.glob("*.jsonld"))
    fb = sorted(b.glob("*.jsonld"))
    assert [f.name for f in fa] == [f.name for f in fb]
    assert [f.read_bytes() for f in fa] == [f.read_bytes() for f in fb]
