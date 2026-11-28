import os
import re
import time

from assist.cache import ResponseCache, cache_key

VALUE = {"answer": "a", "ids": ["x.md_0"]}


def test_key_stable_and_32_hex():
    k = cache_key("anthropic", "m", 0.0, "hola")
    assert k == cache_key("anthropic", "m", 0.0, "hola") and re.fullmatch(r"[0-9a-f]{32}", k)


def test_key_changes_with_any_part():
    base = cache_key("anthropic", "m", 0.0, "hola", ["c1"])
    assert cache_key("anthropic", "m", 0.0, "hola", ["c2"]) != base
    assert cache_key("openai", "m", 0.0, "hola", ["c1"]) != base


def test_roundtrip_dict(tmp_path):
    cache = ResponseCache(tmp_path, enabled=True)
    cache.set("k", VALUE)
    assert cache.get("k") == VALUE


def test_disabled_cache_never_hits(tmp_path):
    cache = ResponseCache(tmp_path, enabled=False)
    cache.set("k", VALUE)
    assert cache.get("k") is None and not list(tmp_path.iterdir())


def test_corrupt_file_is_miss(tmp_path):
    (tmp_path / "k.json").write_text("{roto", encoding="utf-8")
    assert ResponseCache(tmp_path, enabled=True).get("k") is None


def _aged(tmp_path, seconds):
    ResponseCache(tmp_path, enabled=True).set("k", VALUE)
    old = time.time() - seconds
    os.utime(tmp_path / "k.json", (old, old))
    return tmp_path


def test_ttl_zero_never_expires(tmp_path):
    assert ResponseCache(_aged(tmp_path, 10 * 365 * 86400), enabled=True, ttl_s=0).get("k") == VALUE


def test_entry_older_than_ttl_is_miss(tmp_path):
    assert ResponseCache(_aged(tmp_path, 7200), enabled=True, ttl_s=3600).get("k") is None
