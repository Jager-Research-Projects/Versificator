from pathlib import Path
from urllib.error import HTTPError
import json

from german_meter.stress.lexicon import CompositeLexicon, DadLexicon, JsonLexicon, WiktionaryLexicon


def test_dad_csv_lookup(tmp_path: Path):
    csv_file = tmp_path / "dad_export.csv"
    csv_file.write_text(
        "word,ipa,source,confidence\n"
        "Gipfel,ˈɡɪpfl,dad,0.99\n"
        "Ruh,ʁuː,dad,0.98\n",
        encoding="utf-8",
    )

    dad = DadLexicon(csv_file)
    entries = dad.lookup("Gipfel")

    assert len(entries) == 1
    assert entries[0].ipa == "ˈɡɪpfl"
    assert entries[0].source == "dad"


def test_wiktionary_ipa_extraction_from_template():
    wikitext = """
== Haus (Deutsch) ==
{{Lautschrift|haʊ̯s}}
"""
    result = WiktionaryLexicon._extract_ipa_candidates(wikitext)
    assert "haʊ̯s" in result


def test_wiktionary_fetch_wikitext_uses_user_agent(monkeypatch):
    captured = {}
    WiktionaryLexicon.clear_shared_cache()

    class DummyResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            payload = {
                "query": {
                    "pages": {
                        "1": {
                            "revisions": [
                                {
                                    "slots": {
                                        "main": {
                                            "content": "{{Lautschrift|haʊ̯s}}",
                                        }
                                    }
                                }
                            ]
                        }
                    }
                }
            }
            return json.dumps(payload).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["user_agent"] = request.headers.get("User-agent")
        captured["timeout"] = timeout
        return DummyResponse()

    monkeypatch.setattr("german_meter.stress.lexicon.urlopen", fake_urlopen)

    lexicon = WiktionaryLexicon("de")
    entries, status = lexicon.lookup_with_status("Haus")

    assert status == "ok"
    assert entries
    assert entries[0].ipa == "haʊ̯s"
    assert captured["user_agent"]
    assert "Versificator" in captured["user_agent"]


def test_wiktionary_user_agent_uses_env_configuration(monkeypatch):
    WiktionaryLexicon.clear_shared_cache()
    monkeypatch.setenv("WIKTIONARY_APP_NAME", "Versificator")
    monkeypatch.setenv("WIKTIONARY_APP_VERSION", "2.1")
    monkeypatch.setenv("WIKTIONARY_PROJECT_URL", "https://github.com/Jager-Research-Projects/Versificator")
    monkeypatch.setenv("WIKTIONARY_CONTACT_EMAIL", "thomas.ralf.jaeger@univie.ac.at")
    monkeypatch.setenv("WIKTIONARY_APP_DESCRIPTION", "German verse meter analysis")

    user_agent = WiktionaryLexicon._build_user_agent()

    assert user_agent.startswith("Versificator/2.1")
    assert "https://github.com/Jager-Research-Projects/Versificator" in user_agent
    assert "thomas.ralf.jaeger@univie.ac.at" in user_agent
    assert "German verse meter analysis" in user_agent


def test_wiktionary_cache_is_shared_across_instances(monkeypatch):
    captured = {"calls": 0}
    WiktionaryLexicon.clear_shared_cache()

    class DummyResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            payload = {
                "query": {
                    "pages": {
                        "1": {
                            "revisions": [
                                {
                                    "slots": {
                                        "main": {
                                            "content": "{{Lautschrift|tiˈtaːnən}}",
                                        }
                                    }
                                }
                            ]
                        }
                    }
                }
            }
            return json.dumps(payload).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["calls"] += 1
        return DummyResponse()

    monkeypatch.setattr("german_meter.stress.lexicon.urlopen", fake_urlopen)

    first = WiktionaryLexicon("de")
    second = WiktionaryLexicon("de")

    entries1, status1 = first.lookup_with_status("Titanen")
    entries2, status2 = second.lookup_with_status("Titanen")

    assert status1 == "ok"
    assert status2 == "ok"
    assert entries1[0].ipa == "tiˈtaːnən"
    assert entries2[0].ipa == "tiˈtaːnən"
    assert captured["calls"] == 1


def test_wiktionary_rate_limit_starts_cooldown_and_retries_after_expiry(monkeypatch):
    captured = {"calls": 0}
    current_time = {"value": 100.0}
    WiktionaryLexicon.clear_shared_cache()

    class DummyResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            payload = {
                "query": {
                    "pages": {
                        "1": {
                            "revisions": [
                                {
                                    "slots": {
                                        "main": {
                                            "content": "{{Lautschrift|ˈyːbɐˌmuːt}}",
                                        }
                                    }
                                }
                            ]
                        }
                    }
                }
            }
            return json.dumps(payload).encode("utf-8")

    def fake_monotonic():
        return current_time["value"]

    def fake_urlopen(request, timeout):
        captured["calls"] += 1
        if captured["calls"] == 1:
            raise HTTPError(
                request.full_url,
                429,
                "Too Many Requests",
                {"Retry-After": "5"},
                None,
            )
        return DummyResponse()

    monkeypatch.setattr("german_meter.stress.lexicon.time.monotonic", fake_monotonic)
    monkeypatch.setattr("german_meter.stress.lexicon.urlopen", fake_urlopen)

    lexicon = WiktionaryLexicon("de")

    entries1, status1 = lexicon.lookup_with_status("Übermut")
    entries2, status2 = lexicon.lookup_with_status("Titanen")

    assert entries1 == []
    assert status1 == "rate_limited"
    assert entries2 == []
    assert status2 == "rate_limited"
    assert captured["calls"] == 1

    current_time["value"] = 106.0
    entries3, status3 = lexicon.lookup_with_status("Übermut")

    assert status3 == "ok"
    assert entries3[0].ipa == "ˈyːbɐˌmuːt"
    assert captured["calls"] == 2


def test_wiktionary_reports_remaining_rate_limit_cooldown(monkeypatch):
    current_time = {"value": 200.0}
    WiktionaryLexicon.clear_shared_cache()

    def fake_monotonic():
        return current_time["value"]

    monkeypatch.setattr("german_meter.stress.lexicon.time.monotonic", fake_monotonic)

    WiktionaryLexicon._COOLDOWN_UNTIL["de"] = 212.5

    assert WiktionaryLexicon.get_rate_limit_cooldown_remaining("de") == 12.5

    current_time["value"] = 213.0

    assert WiktionaryLexicon.get_rate_limit_cooldown_remaining("de") == 0.0


def test_composite_lexicon_merges_sources(tmp_path: Path):
    csv_file = tmp_path / "dad_export.csv"
    csv_file.write_text(
        "word,ipa,source,confidence\n"
        "Liebe,ˈliːbə,dad,0.99\n",
        encoding="utf-8",
    )

    composite = CompositeLexicon([JsonLexicon(), DadLexicon(csv_file)])
    entries = composite.lookup("Liebe")

    assert entries
    assert any(entry.source in {"manual", "dad"} for entry in entries)
