"""The leak guard must block data, big files and secrets - and let normal code through."""

from pathlib import PurePosixPath as P

from guard_no_data import MAX_AD_MARKERS, check_file


def blocked(path, size=100, head=b""):
    return bool(check_file(P(path), size, head))


def test_normal_code_and_docs_pass():
    assert not blocked("src/skill_detector/collector/__init__.py")
    assert not blocked("src/skill_detector/bronze/__init__.py")  # code folder named like a layer
    assert not blocked("docs/premortem.md")
    assert not blocked("tests/fixtures/one_fake_ad.json", size=2_000)


def test_data_files_are_blocked():
    for path in [
        "landing/date=2026-12-18/search_001.json.gz",
        "x.parquet",
        "runs.csv",
        "ads.jsonl",
        "data/anything.txt",
        "gold/skills.txt",
        "notes.xlsx",
    ]:
        assert blocked(path), path


def test_raw_json_outside_fixtures_is_blocked():
    assert blocked("src/skill_detector/sample.json")


def test_secrets_are_blocked():
    assert blocked(".env")
    assert blocked(".env.local")
    fake_key = b"-----BEGIN OPENSSH" + b" PRIVATE KEY-----\n"  # split: see guard_no_data.py
    assert blocked("key.txt", head=fake_key)


def test_size_limits():
    assert blocked("docs/huge.md", size=1_500_000)
    assert blocked("tests/fixtures/big.json", size=60_000)


def test_ad_dump_pasted_into_code_is_blocked():
    dump = b'{"refnr": "x"}\n' * (MAX_AD_MARKERS + 1)
    assert blocked("src/skill_detector/oops.py", head=dump)
    assert not blocked("src/skill_detector/ok.py", head=b'{"refnr": "x"}\n' * 3)


def test_v6_api_ad_dump_is_blocked():
    # the v6 API names the ad number "referenznummer"; M1 found the guard only knew "refnr"
    dump = b'{"referenznummer": "x"}\n' * (MAX_AD_MARKERS + 1)
    assert blocked("src/skill_detector/oops.py", head=dump)
    assert not blocked("src/skill_detector/ok.py", head=b'{"referenznummer": "x"}\n' * 3)
