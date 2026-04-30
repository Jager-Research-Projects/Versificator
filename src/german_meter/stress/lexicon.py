"""Lexicon abstractions with JSON, DAD-export, and Wiktionary sources."""

from __future__ import annotations

import csv
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from typing import Protocol
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from german_meter.models import LexiconEntry


class LexiconSource(Protocol):
    """Protocol for lexical sources used in stress lookup."""

    def lookup(self, word: str) -> list[LexiconEntry]:
        """Return lexical entries for a token."""

    def known_words(self) -> set[str]:
        """Return words known by the source (can be empty for remote sources)."""


class JsonLexicon:
    """Simple lexical source loading entries from a local JSON file."""

    def __init__(self, path: str | Path | None = None):
        default = Path(__file__).with_name("lexicon_data.json")
        self._path = Path(path) if path is not None else default
        self._data = self._load_data(self._path)

    def lookup(self, word: str) -> list[LexiconEntry]:
        raw = self._data.get(word) or self._data.get(word.lower()) or self._data.get(word.capitalize())
        if not raw:
            return []
        return [
            LexiconEntry(
                ipa=raw["ipa"],
                source=raw.get("source", "json"),
                confidence=float(raw.get("confidence", 1.0)),
            )
        ]

    def known_words(self) -> set[str]:
        return set(self._data.keys())

    @staticmethod
    def _load_data(path: Path) -> dict[str, dict]:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError("Lexicon JSON must contain an object at the top level.")
        return data


class DadLexicon:
    """Load DAD-like pronunciation exports from CSV/TSV files."""

    def __init__(self, path: str | Path):
        self._path = Path(path)
        self._data = self._load_data(self._path)

    def lookup(self, word: str) -> list[LexiconEntry]:
        rows = self._data.get(word) or self._data.get(word.lower()) or self._data.get(word.capitalize())
        if not rows:
            return []
        return rows

    def known_words(self) -> set[str]:
        return set(self._data.keys())

    @staticmethod
    def _load_data(path: Path) -> dict[str, list[LexiconEntry]]:
        if not path.exists():
            raise FileNotFoundError(f"DAD file does not exist: {path}")

        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
        data: dict[str, list[LexiconEntry]] = {}
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            for row in reader:
                word = (row.get("word") or row.get("token") or "").strip()
                ipa = (row.get("ipa") or row.get("pronunciation") or "").strip()
                if not word or not ipa:
                    continue
                source = (row.get("source") or "dad").strip() or "dad"
                confidence_raw = (row.get("confidence") or "0.98").strip()
                try:
                    confidence = float(confidence_raw)
                except ValueError:
                    confidence = 0.98
                data.setdefault(word, []).append(
                    LexiconEntry(ipa=ipa, source=source, confidence=confidence)
                )
        return data


class WiktionaryLexicon:
    """Fetch IPA from German Wiktionary via MediaWiki API."""

    _DEFAULT_APP_NAME = "Versificator"
    _DEFAULT_APP_VERSION = "1.0"
    _DEFAULT_APP_DESCRIPTION = "German verse meter analysis"
    _DEFAULT_USER_AGENT = "Versificator/1.0 (Wiktionary IPA lookup)"
    _IPA_RE = re.compile(r"/(.+?)/")
    _TEMPLATE_RE = re.compile(r"\{\{(?:Lautschrift|IPA)\|([^}|]+)")
    _SHARED_CACHE: dict[tuple[str, str], list[LexiconEntry]] = {}
    _SHARED_STATUS_CACHE: dict[tuple[str, str], str] = {}
    _COOLDOWN_UNTIL: dict[str, float] = {}
    _DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS = 30.0
    _ENV_FILE_CACHE: dict[str, str] | None = None

    def __init__(self, language: str = "de"):
        self._language = language
        self._cache = self._SHARED_CACHE
        self._status_cache = self._SHARED_STATUS_CACHE

    @classmethod
    def clear_shared_cache(cls) -> None:
        cls._SHARED_CACHE.clear()
        cls._SHARED_STATUS_CACHE.clear()
        cls._COOLDOWN_UNTIL.clear()
        cls._ENV_FILE_CACHE = None

    @classmethod
    def get_rate_limit_cooldown_remaining(cls, language: str = "de") -> float:
        return max(cls._COOLDOWN_UNTIL.get(language, 0.0) - time.monotonic(), 0.0)

    def lookup(self, word: str) -> list[LexiconEntry]:
        entries, _ = self.lookup_with_status(word)
        return entries

    def lookup_with_status(self, word: str) -> tuple[list[LexiconEntry], str]:
        cache_key = (self._language, word)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached, self._status_cache.get(cache_key, "cached")

        if self._is_in_rate_limit_cooldown():
            return [], "rate_limited"

        page_text, fetch_status = self._fetch_wikitext_with_status(word)
        if not page_text:
            if self._should_cache_empty_result(fetch_status):
                self._cache[cache_key] = []
                self._status_cache[cache_key] = fetch_status
            return [], fetch_status

        ipa_values = self._extract_ipa_candidates(page_text)
        entries = [
            LexiconEntry(ipa=ipa, source="wiktionary", confidence=0.75)
            for ipa in ipa_values
        ]
        self._cache[cache_key] = entries
        self._status_cache[cache_key] = "ok" if entries else "no_ipa_found"
        return entries, self._status_cache[cache_key]

    def known_words(self) -> set[str]:
        # Remote source: no practical global lexeme list available.
        return set()

    def _fetch_wikitext(self, word: str) -> str:
        text, _ = self._fetch_wikitext_with_status(word)
        return text

    def _fetch_wikitext_with_status(self, word: str) -> tuple[str, str]:
        params = urlencode(
            {
                "action": "query",
                "format": "json",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
                "titles": word,
            }
        )
        url = f"https://{self._language}.wiktionary.org/w/api.php?{params}"

        try:
            request = Request(url, headers={"User-Agent": self._build_user_agent()})
            with urlopen(request, timeout=4.0) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            if error.code == 429:
                self._start_rate_limit_cooldown(error)
                return "", "rate_limited"
            if error.code == 403:
                return "", "api_blocked"
            return "", f"http_error_{error.code}"
        except URLError:
            return "", "network_error"
        except Exception:
            return "", "fetch_error"

        pages = payload.get("query", {}).get("pages", {})
        for page in pages.values():
            if "missing" in page:
                return "", "no_entry"
            revisions = page.get("revisions", [])
            if not revisions:
                continue
            slots = revisions[0].get("slots", {})
            main_slot = slots.get("main", {})
            content = main_slot.get("*", "") or main_slot.get("content", "")
            if content:
                return content, "ok"
        return "", "no_entry"

    def _is_in_rate_limit_cooldown(self) -> bool:
        return self.get_rate_limit_cooldown_remaining(self._language) > 0.0

    def _start_rate_limit_cooldown(self, error: HTTPError) -> None:
        self._COOLDOWN_UNTIL[self._language] = time.monotonic() + self._cooldown_seconds_from_error(error)

    @classmethod
    def _cooldown_seconds_from_error(cls, error: HTTPError) -> float:
        retry_after = error.headers.get("Retry-After") if getattr(error, "headers", None) else None
        if retry_after:
            try:
                return max(float(retry_after), 1.0)
            except ValueError:
                pass
        return cls._DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS

    @staticmethod
    def _should_cache_empty_result(status: str) -> bool:
        return status in {"no_entry", "no_ipa_found"}

    @classmethod
    def _build_user_agent(cls) -> str:
        app_name = cls._get_config_value("WIKTIONARY_APP_NAME", cls._DEFAULT_APP_NAME)
        app_version = cls._get_config_value("WIKTIONARY_APP_VERSION", cls._DEFAULT_APP_VERSION)
        project_url = cls._get_config_value("WIKTIONARY_PROJECT_URL")
        contact_email = cls._get_config_value("WIKTIONARY_CONTACT_EMAIL")
        description = cls._get_config_value("WIKTIONARY_APP_DESCRIPTION", cls._DEFAULT_APP_DESCRIPTION)

        metadata: list[str] = []
        if project_url:
            metadata.append(project_url)
        if contact_email:
            metadata.append(contact_email)
        if description:
            metadata.append(description)

        if metadata:
            return f"{app_name}/{app_version} ({'; '.join(metadata)})"

        return cls._DEFAULT_USER_AGENT

    @classmethod
    def _get_config_value(cls, key: str, default: str | None = None) -> str | None:
        value = os.getenv(key)
        if value:
            return value.strip()

        if cls._ENV_FILE_CACHE is None:
            cls._ENV_FILE_CACHE = cls._read_env_file(Path.cwd() / ".env")

        file_value = cls._ENV_FILE_CACHE.get(key)
        if file_value:
            return file_value.strip()
        return default

    @staticmethod
    def _read_env_file(path: Path) -> dict[str, str]:
        if not path.exists():
            return {}

        data: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
        return data

    @classmethod
    def _extract_ipa_candidates(cls, wikitext: str) -> list[str]:
        raw_candidates: list[str] = []
        for match in cls._TEMPLATE_RE.finditer(wikitext):
            raw_candidates.append(match.group(1).strip())

        if not raw_candidates:
            for match in cls._IPA_RE.finditer(wikitext):
                candidate = match.group(1).strip()
                if any(char in candidate for char in ("ˈ", "ˌ", "ʁ", "ə", "ʊ", "ɪ")):
                    raw_candidates.append(candidate)

        unique: list[str] = []
        seen: set[str] = set()
        for candidate in raw_candidates:
            cleaned = candidate.strip(" []")
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                unique.append(cleaned)
        return unique


class CompositeLexicon:
    """Chain multiple lexicon sources and merge candidates."""

    def __init__(self, sources: list[LexiconSource]):
        self._sources = sources

    def lookup(self, word: str) -> list[LexiconEntry]:
        entries: list[LexiconEntry] = []
        for source in self._sources:
            entries.extend(source.lookup(word))
        return _deduplicate_entries(entries)

    def known_words(self) -> set[str]:
        words: set[str] = set()
        for source in self._sources:
            words.update(source.known_words())
        return words


def build_default_lexicon(
    dad_path: str | Path | None = None,
    use_wiktionary: bool = False,
    json_path: str | Path | None = None,
) -> CompositeLexicon:
    """Create a default source chain with local, DAD, and optional Wiktionary."""

    sources: list[LexiconSource] = [JsonLexicon(path=json_path)]
    if dad_path is not None:
        sources.append(DadLexicon(dad_path))
    if use_wiktionary:
        sources.append(WiktionaryLexicon(language="de"))
    return CompositeLexicon(sources)


def _deduplicate_entries(entries: list[LexiconEntry]) -> list[LexiconEntry]:
    best: dict[str, LexiconEntry] = {}
    for entry in entries:
        previous = best.get(entry.ipa)
        if previous is None or entry.confidence > previous.confidence:
            best[entry.ipa] = entry
    return list(best.values())
