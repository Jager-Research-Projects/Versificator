"""DEMorphy-backed morphological decomposition for German words."""

from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass


@dataclass(slots=True)
class MorphologicalAnalysis:
    """Morphological structure of a word."""

    word: str
    decompositions: list[list[str]]  # Multiple possible morpheme breakdowns
    stems: list[str]  # Root stems identified
    prefixes: list[str]  # Identified prefixes
    suffixes: list[str]  # Identified suffixes


class DemorpyAnalyzer:
    """Wrapper for DEMorphy morphological analyzer."""

    def __init__(self):
        try:
            demorphy_module = importlib.import_module("demorphy")

            if hasattr(demorphy_module, "DecompoundedWord"):
                self._backend_kind = "decompounded_word"
                self._demorphy = demorphy_module.DecompoundedWord
            elif hasattr(demorphy_module, "Analyzer"):
                self._backend_kind = "analyzer"
                self._demorphy = demorphy_module.Analyzer()
            else:
                raise ImportError("Unsupported DEMorphy API: expected DecompoundedWord or Analyzer")
        except ImportError:
            raise ImportError(
                "DEMorphy is not available in this environment. "
                "The PyPI package 'demorphy' is a security stub, not the real library. "
                "Use the GitHub project instead; on Windows/Python 3.12 the required 'dawg' dependency currently fails to build. "
                f"Current Python: {sys.version.split()[0]}"
            )

    def analyze(self, word: str) -> MorphologicalAnalysis:
        """Decompose a word into morphological components."""

        try:
            if self._backend_kind == "decompounded_word":
                decomposed = self._demorphy(word)
                return self._from_decompounded_word(word, decomposed)

            analyzed = self._demorphy.analyze(word)
            return self._from_analyzer_result(word, analyzed)
        except Exception:
            # Fallback if decomposition fails
            return MorphologicalAnalysis(
                word=word,
                decompositions=[[word]],
                stems=[word],
                prefixes=[],
                suffixes=[],
            )

    @staticmethod
    def _from_decompounded_word(word: str, decomposed) -> MorphologicalAnalysis:
        decompositions: list[list[str]] = []
        stems: set[str] = set()
        prefixes: set[str] = set()
        suffixes: set[str] = set()

        # Extract possible splittings
        if hasattr(decomposed, "compound_splittings"):
            for splitting in decomposed.compound_splittings:
                parts = [part for part in splitting if part]
                if parts:
                    decompositions.append(parts)
                    # Heuristic: first part is often a stem or has stem
                    stems.add(parts[0].lower())
                    if len(parts) > 1:
                        suffixes.add(parts[-1].lower())

        if not decompositions:
            decompositions = [[word]]
            stems.add(word.lower())

        return MorphologicalAnalysis(
            word=word,
            decompositions=decompositions,
            stems=list(stems),
            prefixes=list(prefixes),
            suffixes=list(suffixes),
        )

    @staticmethod
    def _from_analyzer_result(word: str, analyzed) -> MorphologicalAnalysis:
        decompositions: list[list[str]] = []
        stems: set[str] = set()

        try:
            analyses = list(analyzed)
        except TypeError:
            analyses = [analyzed]

        for item in analyses:
            splitting = getattr(item, "compound_splitting", None) or getattr(item, "compound_splittings", None)
            if splitting:
                candidate_lists = splitting if isinstance(splitting, list) else [splitting]
                for candidate in candidate_lists:
                    parts = [str(part) for part in candidate if part]
                    if parts:
                        decompositions.append(parts)
                        stems.update(part.lower() for part in parts)

        if not decompositions:
            decompositions = [[word]]
            stems.add(word.lower())

        return MorphologicalAnalysis(
            word=word,
            decompositions=decompositions,
            stems=list(stems),
            prefixes=[],
            suffixes=[],
        )
