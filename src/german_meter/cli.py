"""CLI entrypoint for line-level meter analysis."""

from __future__ import annotations

import argparse
import json

from german_meter.analyzer import analyze_line


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze possible metrical scansions of a German verse line.")
    parser.add_argument("line", help="German verse line to analyze")
    parser.add_argument("--top-k", type=int, default=5, help="Number of ranked candidates to print")
    parser.add_argument(
        "--dad-path",
        type=str,
        default=None,
        help="Path to a DAD-style CSV/TSV export containing word,ipa,(optional source/confidence).",
    )
    parser.add_argument(
        "--use-wiktionary",
        action="store_true",
        help="Enable online IPA lookup via German Wiktionary.",
    )
    parser.add_argument(
        "--use-spacy",
        action="store_true",
        help="Enable spaCy for POS tagging and lemmatization (requires de_core_news_sm).",
    )
    parser.add_argument(
        "--use-demorphy",
        action="store_true",
        help="Enable DEMorphy for morphological decomposition.",
    )
    parser.add_argument(
        "--use-smor",
        action="store_true",
        help="Enable SMOR for advanced compound splitting and morphological analysis.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output instead of the human-readable list.",
    )
    args = parser.parse_args()

    # Optional NLP analyzers
    spacy_analyzer = None
    demorphy_analyzer = None
    smor_analyzer = None

    if args.use_spacy:
        try:
            from german_meter.nlp.spacy_analyzer import SpacyAnalyzer

            spacy_analyzer = SpacyAnalyzer()
        except (ImportError, OSError) as e:
            print(f"Error loading spaCy: {e}", file=__import__("sys").stderr)
            return

    if args.use_demorphy:
        try:
            from german_meter.nlp.demorphy_analyzer import DemorpyAnalyzer

            demorphy_analyzer = DemorpyAnalyzer()
        except ImportError as e:
            print(f"Error loading DEMorphy: {e}", file=__import__("sys").stderr)
            return

    if args.use_smor:
        try:
            from german_meter.nlp.smor_analyzer import SmorAnalyzer

            smor_analyzer = SmorAnalyzer()
        except OSError as e:
            print(f"Error loading SMOR: {e}", file=__import__("sys").stderr)
            return

    result = analyze_line(
        args.line,
        top_k=args.top_k,
        dad_path=args.dad_path,
        use_wiktionary=args.use_wiktionary,
        spacy_analyzer=spacy_analyzer,
        demorphy_analyzer=demorphy_analyzer,
        smor_analyzer=smor_analyzer,
    )

    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return

    print(f"Line: {result.line}")
    print()
    for idx, candidate in enumerate(result.candidates, start=1):
        print(f"{idx}. {candidate.schema}, score={candidate.score}")
        print(f"   pattern: {_render_pattern(candidate.pattern)}")


def _render_pattern(pattern: list[int]) -> str:
    marks = []
    for value in pattern:
        marks.append("/" if value > 0 else "x")
    return " ".join(marks)


if __name__ == "__main__":
    main()
