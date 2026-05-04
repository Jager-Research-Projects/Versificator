"""Modern Streamlit GUI for German meter analysis and word-level inspection."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from typing import Any

import streamlit as st

from german_meter.analyzer import analyze_line, build_token_analyses_for_tokens
from german_meter.meter.scorer import explain_score_line, score_line
from german_meter.models import Token
from german_meter.stress.ipa import analyze_ipa
from german_meter.stress.lexicon import WiktionaryLexicon, build_default_lexicon
from german_meter.syllables import syllabify
from german_meter.tokenizer import tokenize


def init_session_state():
    """Initialize session state variables."""
    if "analysis_result" not in st.session_state:
        st.session_state.analysis_result = None
    if "word_detail_result" not in st.session_state:
        st.session_state.word_detail_result = None
    if "use_spacy" not in st.session_state:
        st.session_state.use_spacy = False
    if "use_demorphy" not in st.session_state:
        st.session_state.use_demorphy = True
    if "use_wiktionary" not in st.session_state:
        st.session_state.use_wiktionary = False
    if "use_smor" not in st.session_state:
        st.session_state.use_smor = False
    if "dad_path" not in st.session_state:
        st.session_state.dad_path = None
    if "top_k" not in st.session_state:
        st.session_state.top_k = 5
    if "detail_spacy_match_index" not in st.session_state:
        st.session_state.detail_spacy_match_index = 0


def load_optional_analyzers(use_spacy, use_demorphy, use_wiktionary, use_smor, dad_path):
    """Load optional NLP analyzers with error handling."""
    spacy_analyzer = None
    demorphy_analyzer = None
    smor_analyzer = None

    if use_spacy:
        try:
            from german_meter.nlp.spacy_analyzer import SpacyAnalyzer

            spacy_analyzer = SpacyAnalyzer()
        except (ImportError, OSError) as error:
            st.warning(f"⚠️ spaCy not available: {str(error)}")

    if use_demorphy:
        try:
            from german_meter.nlp.demorphy_analyzer import DemorpyAnalyzer

            demorphy_analyzer = DemorpyAnalyzer()
        except ImportError as error:
            st.warning(f"⚠️ DEMorphy unavailable: {str(error)}")

    if use_smor:
        try:
            from german_meter.nlp.smor_analyzer import SmorAnalyzer

            smor_analyzer = SmorAnalyzer()
        except OSError as error:
            st.warning(f"⚠️ SMOR binary not found: {str(error)}")

    return spacy_analyzer, demorphy_analyzer, smor_analyzer, dad_path, use_wiktionary


def _to_stress_symbols(pattern: list[int]) -> str:
    return "".join("/" if value > 0 else "∪" for value in pattern)



def _token_stress_map(tokens, pattern: list[int]) -> list[tuple[str, str]]:
    offset = 0
    token_map: list[tuple[str, str]] = []
    for token in tokens:
        syllable_count = len(syllabify(token.text))
        if syllable_count <= 0:
            token_map.append((token.text, "—"))
            continue
        token_pattern = pattern[offset : offset + syllable_count]
        if len(token_pattern) < syllable_count:
            break
        token_map.append((token.text, _to_stress_symbols(token_pattern)))
        offset += syllable_count
    return token_map



def _hebungsprall_positions(pattern: list[int]) -> list[int]:
    positions: list[int] = []
    for i in range(len(pattern) - 1):
        if pattern[i] > 0 and pattern[i + 1] > 0:
            positions.append(i + 1)
    return positions


def _build_ipa_debug_rows(
    ipa_entries: list[dict[str, Any]],
    expected_syllables: list[str],
    accepted_patterns: set[tuple[int, ...]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    expected_count = len(expected_syllables)
    for entry in ipa_entries:
        ipa_analysis = analyze_ipa(entry["IPA"])
        pattern_tuple = tuple(ipa_analysis.pattern)
        if not ipa_analysis.pattern:
            status = "Keine prosodische Struktur aus IPA erkannt"
        elif len(ipa_analysis.pattern) != expected_count:
            status = f"Verworfen: {len(ipa_analysis.pattern)} IPA-Silben != {expected_count} Wort-Silben"
        elif pattern_tuple in accepted_patterns:
            status = "Als Kandidat übernommen"
        else:
            status = "Metrisch kompatibel, aber nicht im Top-Kandidatenraum sichtbar"

        rows.append(
            {
                **entry,
                "IPA-Silben": ipa_analysis.syllables or ["—"],
                "IPA-Muster": _to_stress_symbols(ipa_analysis.pattern) if ipa_analysis.pattern else "—",
                "IPA-Rohmuster": ipa_analysis.pattern,
                "Status": status,
            }
        )
    return rows


def _build_lexicon_derivation_rows(stress_candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for candidate in stress_candidates:
        source = candidate.get("Source")
        notes_text = candidate.get("Notes") or ""
        notes = [note.strip() for note in notes_text.split(",") if note.strip() and note.strip() != "—"]
        if source not in {"wiktionary", "json", "dad"}:
            continue

        expanded_form = next((note.split(":", 1)[1] for note in notes if note.startswith("expanded_form:")), None)
        if "contracted_variant" in notes and expanded_form:
            rows.append(
                {
                    "Typ": "Kontrahierte Vollform",
                    "Ausgangsform": expanded_form,
                    "Abgeleitetes Muster": candidate["Pattern"],
                    "Rohmuster": candidate["Raw Pattern"],
                    "Quelle": source,
                    "Notizen": notes_text,
                }
            )
            continue

        if "lemma_inherited" in notes:
            rows.append(
                {
                    "Typ": "Lemma-Vererbung",
                    "Ausgangsform": "Lemma aus Kontext",
                    "Abgeleitetes Muster": candidate["Pattern"],
                    "Rohmuster": candidate["Raw Pattern"],
                    "Quelle": source,
                    "Notizen": notes_text,
                }
            )

    return rows


def _build_compound_ipa_rows(
    compound_splits: list[list[str]],
    lexicon,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for compound in compound_splits:
        lexical_parts = [part for part in compound if part.lower() not in {"s", "es", "n", "en", "er"}]
        if len(lexical_parts) < 2:
            continue

        split_label = " + ".join(compound)
        for part in lexical_parts:
            lookup_form, entries = _resolve_compound_part_entries(part, lexicon)
            if not entries:
                rows.append(
                    {
                        "Kompositum": split_label,
                        "Teilwort": part,
                        "Lookup-Form": lookup_form or "—",
                        "IPA": "—",
                        "IPA-Muster": "—",
                        "Rohmuster": [],
                        "Status": "Kein IPA-Beleg gefunden",
                    }
                )
                continue

            for entry in entries:
                ipa_analysis = analyze_ipa(entry.ipa)
                rows.append(
                    {
                        "Kompositum": split_label,
                        "Teilwort": part,
                        "Lookup-Form": lookup_form,
                        "IPA": entry.ipa,
                        "IPA-Muster": _to_stress_symbols(ipa_analysis.pattern) if ipa_analysis.pattern else "—",
                        "Rohmuster": ipa_analysis.pattern,
                        "Status": "IPA-Beleg vorhanden",
                    }
                )
    return rows


def _resolve_compound_part_entries(part: str, lexicon) -> tuple[str | None, list[Any]]:
    for candidate in _compound_lookup_forms(part):
        entries = lexicon.lookup(candidate)
        if entries:
            return candidate, entries
    return None, []


def _compound_lookup_forms(part: str) -> list[str]:
    variants = [part, part.lower(), part.capitalize()]
    lower = part.lower()
    if lower.endswith("en") and len(part) > 3:
        variants.extend([part[:-1], part[:-1].lower(), part[:-1].capitalize()])
    if lower.endswith("es") and len(part) > 3:
        base1 = part[:-1]
        base2 = part[:-2]
        variants.extend([base1, base1.lower(), base1.capitalize(), base2, base2.lower(), base2.capitalize()])
    if lower.endswith("s") and len(part) > 3:
        base = part[:-1]
        variants.extend([base, base.lower(), base.capitalize()])

    seen: set[str] = set()
    unique: list[str] = []
    for variant in variants:
        if variant and variant not in seen:
            seen.add(variant)
            unique.append(variant)
    return unique



def _serialize_node(value: Any) -> Any:
    if is_dataclass(value):
        return {key: _serialize_node(val) for key, val in asdict(value).items()}
    if isinstance(value, dict):
        return {key: _serialize_node(val) for key, val in value.items()}
    if isinstance(value, list):
        return [_serialize_node(item) for item in value]
    if isinstance(value, tuple):
        return [_serialize_node(item) for item in value]
    return value


def _get_wiktionary_cooldown_message() -> str | None:
    remaining_seconds = WiktionaryLexicon.get_rate_limit_cooldown_remaining("de")
    if remaining_seconds <= 0:
        return None
    return (
        "Wiktionary ist gerade im Cooldown nach zu vielen Anfragen. "
        f"Neue Online-Abfragen werden fuer etwa {int(remaining_seconds + 0.999)} s ausgesetzt; "
        "die Analyse laeuft mit lokalen Quellen und Regeln weiter."
    )


def _get_wiktionary_sidebar_status() -> tuple[str, str]:
    remaining_seconds = WiktionaryLexicon.get_rate_limit_cooldown_remaining("de")
    if remaining_seconds > 0:
        return "Wiktionary: Cooldown", f"{int(remaining_seconds + 0.999)} s"
    if st.session_state.use_wiktionary:
        return "Wiktionary: aktiv", "online"
    return "Wiktionary: deaktiviert", "offline"



def _build_tree_lines(label: str, value: Any, prefix: str = "", is_last: bool = True) -> list[str]:
    connector = "└─ " if is_last else "├─ "
    line = f"{prefix}{connector}{label}"

    if isinstance(value, dict):
        lines = [line]
        child_prefix = prefix + ("   " if is_last else "│  ")
        items = list(value.items())
        if not items:
            lines[-1] += ": {}"
            return lines
        for index, (key, child) in enumerate(items):
            lines.extend(_build_tree_lines(str(key), child, child_prefix, index == len(items) - 1))
        return lines

    if isinstance(value, list):
        lines = [line]
        child_prefix = prefix + ("   " if is_last else "│  ")
        if not value:
            lines[-1] += ": []"
            return lines
        for index, child in enumerate(value):
            lines.extend(_build_tree_lines(f"[{index}]", child, child_prefix, index == len(value) - 1))
        return lines

    return [f"{line}: {value}"]



def _render_tree(title: str, data: Any) -> None:
    tree_lines = _build_tree_lines(title, _serialize_node(data))
    st.code("\n".join(tree_lines), language="text")



def _find_context_token_matches(context: str, word: str, spacy_analyzer):
    if spacy_analyzer is None:
        return [], [], "spaCy deaktiviert"
    if not context.strip():
        return [], [], "Kein Kontext angegeben"

    spacy_tokens = spacy_analyzer.analyze(context)
    if not spacy_tokens:
        return [], [], "spaCy lieferte keine Tokens"

    lowered_word = word.casefold()
    matches: list[dict[str, Any]] = []
    for index, token in enumerate(spacy_tokens):
        if token.text.casefold() == lowered_word:
            matches.append(
                {
                    "token_index": index,
                    "match_type": "surface",
                    "token": token,
                    "label": f"#{index + 1}: {token.text} | lemma={token.lemma} | pos={token.pos} | exact",
                }
            )
    for index, token in enumerate(spacy_tokens):
        if token.lemma.casefold() == lowered_word:
            if any(match["token_index"] == index for match in matches):
                continue
            matches.append(
                {
                    "token_index": index,
                    "match_type": "lemma",
                    "token": token,
                    "label": f"#{index + 1}: {token.text} | lemma={token.lemma} | pos={token.pos} | lemma",
                }
            )

    if matches:
        status = f"{len(matches)} spaCy-Treffer im Kontext gefunden"
    else:
        status = "Wort im Kontext nicht gefunden"
    return matches, spacy_tokens, status



def _build_word_token(word: str, context_spacy_token, spacy_analyzer) -> Token:
    token_candidates = tokenize(word)
    if len(token_candidates) != 1:
        raise ValueError("Bitte genau ein einzelnes Wort eingeben.")

    token = token_candidates[0]
    if context_spacy_token is not None and spacy_analyzer is not None:
        token.lemma = context_spacy_token.lemma
        token.pos = context_spacy_token.pos
        token.is_function_word = token.is_function_word or spacy_analyzer.is_function_word_by_pos(
            context_spacy_token.pos
        )
    return token



def _build_word_detail_result(
    context_input: str,
    word_input: str,
    spacy_analyzer,
    demorphy_analyzer,
    smor_analyzer,
    dad_path,
    top_k: int,
    selected_match_index: int = 0,
) -> dict[str, Any]:
    word = word_input.strip()
    if not word:
        raise ValueError("Bitte ein Wort eingeben.")

    spacy_matches, spacy_tokens, spacy_status = _find_context_token_matches(
        context_input,
        word,
        spacy_analyzer,
    )
    safe_match_index = min(max(selected_match_index, 0), max(len(spacy_matches) - 1, 0))
    context_token = spacy_matches[safe_match_index]["token"] if spacy_matches else None
    inspected_token = _build_word_token(word, context_token, spacy_analyzer)

    detail_lexicon = build_default_lexicon(
        dad_path=dad_path,
        use_wiktionary=True,
    )
    wiktionary_source = next(
        (source for source in detail_lexicon._sources if source.__class__.__name__ == "WiktionaryLexicon"),
        None,
    )
    wiktionary_entries = []
    wiktionary_status = "not_requested"
    if wiktionary_source is not None:
        source_entries, wiktionary_status = wiktionary_source.lookup_with_status(word)
        wiktionary_entries = [
            {
                "IPA": entry.ipa,
                "Source": entry.source,
                "Confidence": entry.confidence,
            }
            for entry in source_entries
        ]

    token_analyses = build_token_analyses_for_tokens(
        tokens=[inspected_token],
        lexicon=detail_lexicon,
        demorphy_analyzer=demorphy_analyzer,
        smor_analyzer=smor_analyzer,
    )
    token_analysis = token_analyses[0]
    ranked_candidate_debug = explain_score_line(token_analyses, top_k=top_k)
    ranked_candidates = [item["candidate"] for item in ranked_candidate_debug]
    accepted_patterns = {tuple(candidate.pattern) for candidate in token_analysis.stress_candidates}
    wiktionary_ipa_rows = _build_ipa_debug_rows(
        ipa_entries=wiktionary_entries,
        expected_syllables=token_analysis.syllables,
        accepted_patterns=accepted_patterns,
    )

    demorphy_result = demorphy_analyzer.analyze(word) if demorphy_analyzer is not None else None
    smor_result = smor_analyzer.analyze(word) if smor_analyzer is not None else None

    stress_candidates = [
        {
            "Pattern": _to_stress_symbols(candidate.pattern),
            "Raw Pattern": candidate.pattern,
            "Confidence": round(candidate.confidence, 4),
            "Source": candidate.source,
            "Notes": ", ".join(candidate.notes) if candidate.notes else "—",
        }
        for candidate in token_analysis.stress_candidates
    ]
    lexicon_derivation_rows = _build_lexicon_derivation_rows(stress_candidates)
    compound_ipa_rows = _build_compound_ipa_rows(token_analysis.compound_splits, detail_lexicon)

    ranked_candidate_rows = [
        {
            "Schema": candidate.schema,
            "Pattern": _to_stress_symbols(candidate.pattern),
            "Raw Pattern": candidate.pattern,
            "Score": round(candidate.score, 4),
            "Cadence": candidate.cadence,
            "Sources": ", ".join(candidate.source_notes) if candidate.source_notes else "—",
            "Debug": {
                "schema_pattern": item["schema_pattern"],
                "alignment_penalty": item["alignment_penalty"],
                "token_penalty": item["token_penalty"],
                "confidence_penalty": item["confidence_penalty"],
                "confidence_product": item["confidence_product"],
                "token_choices": item["token_choices"],
                "exclusion_reasons": item["exclusion_reasons"],
            },
        }
        for candidate, item in zip(ranked_candidates, ranked_candidate_debug)
    ]

    tree_data = {
        "inputs": {
            "context": context_input,
            "word": word,
            "selected_match_index": safe_match_index,
        },
        "lexicon_lookup": {
            "wiktionary_entries": wiktionary_ipa_rows,
            "derived_entries": lexicon_derivation_rows,
            "compound_part_entries": compound_ipa_rows,
            "wiktionary_status": wiktionary_status,
        },
        "context_resolution": {
            "status": spacy_status,
            "available_matches": [
                {
                    "token_index": match["token_index"],
                    "match_type": match["match_type"],
                    "label": match["label"],
                    "token": _serialize_node(match["token"]),
                }
                for match in spacy_matches
            ],
            "selected_match": _serialize_node(context_token) if context_token is not None else None,
            "context_tokens": _serialize_node(spacy_tokens),
        },
        "morphology": {
            "demorphy": _serialize_node(demorphy_result)
            if demorphy_result is not None
            else {"status": "DEMorphy nicht verfügbar"},
            "smor": _serialize_node(smor_result)
            if smor_result is not None
            else {"status": "SMOR nicht verfügbar"},
        },
        "meter_pipeline": {
            "token": _serialize_node(inspected_token),
            "candidate_generation": {
                "syllables": token_analysis.syllables,
                "compound_splits": token_analysis.compound_splits,
                "inflectional_ending_syllables": token_analysis.inflectional_ending_syllables,
                "stress_candidates": stress_candidates,
            },
            "ranking": ranked_candidate_rows,
        },
    }

    return {
        "word": word,
        "context": context_input,
        "wiktionary_entries": wiktionary_entries,
        "wiktionary_ipa_entries": wiktionary_ipa_rows,
        "lexicon_derivations": lexicon_derivation_rows,
        "compound_ipa_checks": compound_ipa_rows,
        "wiktionary_status": wiktionary_status,
        "spacy_status": spacy_status,
        "spacy_matches": [
            {
                "token_index": match["token_index"],
                "match_type": match["match_type"],
                "label": match["label"],
                "token": _serialize_node(match["token"]),
            }
            for match in spacy_matches
        ],
        "selected_match_index": safe_match_index,
        "spacy_match": _serialize_node(context_token) if context_token is not None else None,
        "spacy_context_tokens": _serialize_node(spacy_tokens),
        "demorphy": _serialize_node(demorphy_result) if demorphy_result is not None else None,
        "smor": _serialize_node(smor_result) if smor_result is not None else None,
        "meter": {
            "token": _serialize_node(inspected_token),
            "syllables": token_analysis.syllables,
            "compound_splits": token_analysis.compound_splits,
            "inflectional_ending_syllables": token_analysis.inflectional_ending_syllables,
            "stress_candidates": stress_candidates,
            "ranked_candidates": ranked_candidate_rows,
        },
        "tree": tree_data,
    }



def _render_verse_form_matches(result) -> None:
    """Display verse form (Versmaß) matches for the analysed line."""
    st.markdown("### Versmaß-Zuordnung")

    # ── Alternation badge ───────────────────────────────────
    if result.alternation_type:
        st.info(
            f"🔁 **{result.alternation_type}** — jede Silbe wechselt regelmäßig zwischen "
            "betont und unbetont, unabhängig von der konkreten Versmaß-Zuordnung."
        )

    if not result.verse_form_matches:
        st.info(
            "Kein bekanntes Versmaß konnte mit ausreichender Übereinstimmung zugeordnet werden. "
            "Möglicherweise handelt es sich um ein freies oder unregelmäßiges Metrum."
        )
        return

    best_pattern = result.candidates[0].pattern if result.candidates else []
    pattern_symbols = " ".join("/" if v > 0 else "∪" for v in best_pattern)
    st.caption(f"Analysiertes Betonungsmuster (bester Kandidat): **{pattern_symbols}**")

    # Group forms by foot_pattern_str so identical patterns are visually clustered
    seen_patterns: dict[str, int] = {}  # pattern_str -> rank of first occurrence

    for rank, match in enumerate(result.verse_form_matches, 1):
        fit_pct = max(0.0, 1.0 - match.score) * 100
        fp = match.foot_pattern_str
        is_duplicate = fp and fp in seen_patterns
        if fp:
            seen_patterns.setdefault(fp, rank)

        # ── Colour-coded Übereinstimmung + Kadenz-Ampel ──────────
        if match.cadence_ok is False:
            fit_label = f"🔴 {fit_pct:.0f} %"
        elif fit_pct >= 90:
            fit_label = f"✅ {fit_pct:.0f} %"
        elif fit_pct >= 70:
            fit_label = f"🟡 {fit_pct:.0f} %"
        else:
            fit_label = f"🔴 {fit_pct:.0f} %"

        with st.container(border=True):
            col1, col2, col3 = st.columns([4, 1, 1])
            with col1:
                # Form name + optional Auftakt badge
                auftakt_badge = " *(mit Auftakt)*" if match.anacrusis else ""
                st.markdown(f"**{rank}. {match.form_name}**{auftakt_badge}")

                # Foot pattern — st.code for clear visibility of | and ‖
                if fp:
                    st.code(fp, language=None)
                    if is_duplicate:
                        st.caption(
                            f"Selbe Taktstruktur wie Nr. {seen_patterns[fp]} "
                            "— unterschiedliche Namen, gleiche metrische Einteilung."
                        )

                # Observed pattern with detected caesura marker
                if match.caesura_position is not None and best_pattern:
                    syms = ["/" if v > 0 else "∪" for v in best_pattern]
                    cp = match.caesura_position
                    if 0 <= cp < len(syms) - 1:
                        syms.insert(cp + 1, "‖")
                    st.code(" ".join(syms), language=None)
                    st.caption("Beobachtetes Muster mit erkannter Zäsurposition")

                # Observed pattern with detected caesura marker
                if match.caesura_position is not None and best_pattern:
                    syms = ["/" if v > 0 else "∪" for v in best_pattern]
                    cp = match.caesura_position
                    if 0 <= cp < len(syms) - 1:
                        syms.insert(cp + 1, "‖")
                    st.code(" ".join(syms), language=None)
                    st.caption("Beobachtetes Muster mit erkannter Zäsurposition")

                # Cadence violation note
                if match.cadence_ok is False:
                    st.error(
                        "⛔ **Kadenzverletzung:** Das Versende stimmt nicht mit dem "
                        "erwarteten Kadenztyp des Versmaßes überein "
                        "(z. B. männlich statt weiblich). "
                        "Diese Zuordnung ist daher fraglich."
                    )

                if match.notes:
                    st.caption(match.notes)

            with col2:
                st.metric("Übereinstimmung", fit_label)

            with col3:
                if match.caesura_valid is None:
                    caesura_label = "—"
                elif match.caesura_valid:
                    caesura_label = "✓ Zäsur OK"
                else:
                    caesura_label = "✗ Zäsur im Wort"
                st.metric("Zäsur", caesura_label)

    st.caption(
        "**Hinweis:** Gleiche Silbenstrukturen können mehreren Versmaßen zugeordnet werden. "
        "Die Übereinstimmung misst nur die metrische Passung, nicht Reim oder Strophenbau. "
        "Eine Zäsur gilt als ungültig, wenn sie innerhalb eines Wortes fiele. "
        "Freie Füllungen sind mit `x` gekennzeichnet. "
        "🔴 signalisiert Kadenzverletzung oder schlechte Passung."
    )

def _render_ranked_candidates(result, output_format: str):
    st.markdown("### Top Metrical Candidates")

    if output_format == "JSON":
        st.json(result.to_dict()["candidates"])
        return

    for index, candidate in enumerate(result.candidates, 1):
        with st.container(border=True):
            col1, col2, col3 = st.columns([2, 1, 1])

            with col1:
                schema_emoji = {
                    "iamb": "∪—",
                    "trochee": "—∪",
                    "dactyl": "—∪∪",
                    "anapest": "∪∪—",
                    "amphibrach": "∪—∪",
                }.get(candidate.schema, "?")
                st.markdown(f"### {index}. {schema_emoji} **{candidate.schema}**")

            with col2:
                st.metric("Score", f"{candidate.score:.4f}")

            with col3:
                st.metric("Cadence", candidate.cadence)

            pattern_visual = " ".join(["**/**" if value > 0 else "∪" for value in candidate.pattern])
            st.markdown(f"**Pattern:** {pattern_visual}")

            if candidate.verse_form_names:
                names_str = ", ".join(candidate.verse_form_names)
                st.markdown(f"**Versmaß:** {names_str}")

            token_stress = _token_stress_map(result.tokens, candidate.pattern)
            token_stress_text = ", ".join(f"{token}={stress}" for token, stress in token_stress)
            st.markdown(f"**Token-Stress:** {token_stress_text}")

            hebungsprall = _hebungsprall_positions(candidate.pattern)
            if hebungsprall:
                st.warning(
                    "Hebungsprall erkannt an Silbenposition(en): "
                    + ", ".join(str(position) for position in hebungsprall)
                )

            st.caption(f"**Sources:** {', '.join(candidate.source_notes)}")



def _render_verse_analysis_tab():
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("📝 Input Verse Line")
        verse_input = st.text_area(
            "Enter a German verse line:",
            placeholder="e.g., Über allen Gipfeln ist Ruh",
            height=100,
            key="verse_input",
            label_visibility="collapsed",
        )

    with col2:
        st.subheader("📋 Output Format")
        output_format = st.radio(
            "Select output format:",
            ["Human-Readable", "JSON"],
            key="verse_output_format",
            label_visibility="collapsed",
        )

    st.divider()

    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        analyze_button = st.button("🔍 Analyze", use_container_width=True, type="primary", key="analyze_verse")
    with col2:
        clear_button = st.button("🔄 Clear", use_container_width=True, key="clear_verse")

    if clear_button:
        st.session_state.analysis_result = None
        st.rerun()

    if analyze_button:
        if not verse_input.strip():
            st.error("❌ Please enter a verse line")
        else:
            with st.spinner("🔄 Analyzing..."):
                try:
                    spacy_analyzer, demorphy_analyzer, smor_analyzer, dad_path, use_wiktionary = load_optional_analyzers(
                        st.session_state.use_spacy,
                        st.session_state.use_demorphy,
                        st.session_state.use_wiktionary,
                        st.session_state.use_smor,
                        st.session_state.dad_path,
                    )

                    result = analyze_line(
                        verse_input,
                        top_k=st.session_state.top_k,
                        dad_path=dad_path,
                        use_wiktionary=use_wiktionary,
                        spacy_analyzer=spacy_analyzer,
                        demorphy_analyzer=demorphy_analyzer,
                        smor_analyzer=smor_analyzer,
                    )

                    st.session_state.analysis_result = result
                    st.success("✓ Analysis complete")
                except Exception as error:
                    st.error(f"❌ Error during analysis: {str(error)}")

    if st.session_state.analysis_result:
        st.divider()
        st.subheader("📊 Results")
        result = st.session_state.analysis_result

        cooldown_message = _get_wiktionary_cooldown_message()
        if cooldown_message is not None:
            st.warning(cooldown_message)

        if not st.session_state.use_wiktionary:
            st.warning(
                "Die Gesamtversanalyse läuft derzeit ohne Wiktionary. Der Wort-Inspektor fragt die Wiktionary-Lautschrift dagegen weiterhin zusätzlich ab. "
                "Dadurch können dort IPA-gestützte Wortlesarten sichtbar sein, die in der Versanalyse nicht auftauchen. "
                "Für Fälle wie 'Titanen' oder 'Übermut' aktiviere in der Seitenleiste 'Use Wiktionary online lookup'."
            )

        tab1, tab2, tab3, tab4, tab5 = st.tabs(["📈 Rankings", "🎼 Versmaße", "🔤 Tokens", "📄 Raw Data", "ℹ️ Info"])

        with tab1:
            _render_ranked_candidates(result, output_format)

        with tab2:
            _render_verse_form_matches(result)

        with tab3:
            st.markdown("### Token Analysis")
            top_pattern = result.candidates[0].pattern if result.candidates else []
            top_token_stress = dict(_token_stress_map(result.tokens, top_pattern))
            token_data = [
                {
                    "Word": token.text,
                    "Normalized": token.normalized,
                    "Top Candidate Stress": top_token_stress.get(token.text, "—"),
                    "Function Word": "✓" if token.is_function_word else "✗",
                    "POS": token.pos or "—",
                    "Lemma": token.lemma or "—",
                }
                for token in result.tokens
            ]
            st.dataframe(token_data, use_container_width=True)

        with tab4:
            st.markdown("### JSON Output")
            output_json = json.dumps(result.to_dict(), indent=2, ensure_ascii=False)
            st.code(output_json, language="json")
            col1, col2 = st.columns([4, 1])
            with col2:
                st.download_button(
                    "⬇️ Download JSON",
                    output_json,
                    f"analysis_{result.line[:20]}.json",
                    "application/json",
                )

        with tab5:
            st.markdown("### Analysis Information")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Verse Line", result.line)
                st.metric("Tokens", len(result.tokens))
            with col2:
                st.metric("Candidates", len(result.candidates))
                st.metric("Configuration", "Shown in sidebar")

            config_summary = f"""
            **Active Features:**
            - spaCy NLP: {'✓' if st.session_state.use_spacy else '✗'}
            - DEMorphy: {'✓' if st.session_state.use_demorphy else '✗'}
            - Wiktionary: {'✓' if st.session_state.use_wiktionary else '✗'}
            - SMOR: {'✓' if st.session_state.use_smor else '✗'}
            - DAD Lexicon: {'✓' if st.session_state.dad_path else '✗'}
            """
            st.markdown(config_summary)



def _render_word_inspector_tab():
    st.markdown(
        """
        Diese Ansicht fokussiert ein einzelnes Wort. Der Kontext wird nur verwendet,
        um spaCy eine bessere Analysegrundlage zu geben.
        """
    )
    st.caption("Im Wort-Inspektor wird die Wiktionary-Lautschrift immer zusätzlich abgefragt, falls online verfügbar.")
    cooldown_message = _get_wiktionary_cooldown_message()
    if cooldown_message is not None:
        st.warning(cooldown_message)
    if not st.session_state.use_wiktionary:
        st.info(
            "Hinweis: Die Gesamtversanalyse hat Wiktionary derzeit deaktiviert. Der Wort-Inspektor kann deshalb IPA-gestützte Wortkandidaten zeigen, die in der Versanalyse fehlen."
        )

    col1, col2 = st.columns([2, 1])
    with col1:
        context_input = st.text_area(
            "Kontextvers oder Satz",
            placeholder="z. B. Über die Dinge ziehn",
            height=100,
            key="detail_context_input",
        )
    with col2:
        word_input = st.text_input(
            "Einzelwort",
            placeholder="z. B. Dinge",
            key="detail_word_input",
        )

    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        inspect_button = st.button(
            "🧪 Wort analysieren",
            use_container_width=True,
            type="primary",
            key="analyze_word_detail",
        )
    with col2:
        clear_button = st.button(
            "🔄 Wortansicht leeren",
            use_container_width=True,
            key="clear_word_detail",
        )

    if clear_button:
        st.session_state.word_detail_result = None
        st.session_state.detail_spacy_match_index = 0
        st.rerun()

    if inspect_button:
        with st.spinner("🔄 Wortdetails werden analysiert..."):
            try:
                spacy_analyzer, demorphy_analyzer, smor_analyzer, dad_path, _ = load_optional_analyzers(
                    st.session_state.use_spacy,
                    st.session_state.use_demorphy,
                    st.session_state.use_wiktionary,
                    st.session_state.use_smor,
                    st.session_state.dad_path,
                )
                st.session_state.word_detail_result = _build_word_detail_result(
                    context_input=context_input,
                    word_input=word_input,
                    spacy_analyzer=spacy_analyzer,
                    demorphy_analyzer=demorphy_analyzer,
                    smor_analyzer=smor_analyzer,
                    dad_path=dad_path,
                    top_k=st.session_state.top_k,
                    selected_match_index=st.session_state.detail_spacy_match_index,
                )
                st.success("✓ Wortanalyse komplett")
            except Exception as error:
                st.error(f"❌ Fehler in der Wortanalyse: {str(error)}")

    result = st.session_state.word_detail_result
    if not result:
        return

    detail_tab, tree_tab = st.tabs(["🔬 Detailanalyse", "🌳 Baumansicht"])

    with detail_tab:
        st.subheader(f"Wort: {result['word']}")

        st.markdown("### Wiktionary-Lautschrift")
        if result["wiktionary_ipa_entries"]:
            st.caption("Die IPA-Anzeige zeigt jetzt direkt die daraus gelesenen prosodischen Einheiten und das abgeleitete metrische Muster.")
            st.dataframe(result["wiktionary_ipa_entries"], use_container_width=True)
        else:
            status_messages = {
                "no_entry": "Kein Wiktionary-Eintrag gefunden.",
                "no_ipa_found": "Wiktionary-Eintrag gefunden, aber keine Lautschrift extrahiert.",
                "network_error": "Wiktionary konnte wegen eines Netzwerkfehlers nicht erreicht werden.",
                "api_blocked": "Wiktionary hat die Anfrage blockiert.",
                "rate_limited": _get_wiktionary_cooldown_message() or "Wiktionary ist wegen zu vieler Anfragen voruebergehend im Cooldown.",
                "fetch_error": "Wiktionary-Antwort konnte nicht verarbeitet werden.",
                "not_requested": "Wiktionary wurde nicht abgefragt.",
            }
            st.info(status_messages.get(result["wiktionary_status"], f"Wiktionary-Status: {result['wiktionary_status']}"))

        if result["lexicon_derivations"]:
            st.markdown("**Abgeleitete lexikalische Kandidaten**")
            st.caption("Hier erscheinen Kandidaten, die nicht aus einem direkten Treffer stammen, sondern kontrolliert aus Lemma- oder Vollform-Belegen abgeleitet wurden.")
            st.dataframe(result["lexicon_derivations"], use_container_width=True)

        if result["compound_ipa_checks"]:
            st.markdown("**Kompositum-IPA-Check**")
            st.caption("Für erkannte Kompositum-Splits werden die Teilwörter separat im Lexikon geprüft. So wird sichtbar, ob etwa Wolke(n) und Dunst jeweils einen eigenen IPA-Beleg mit der erwarteten Betonung haben.")
            st.dataframe(result["compound_ipa_checks"], use_container_width=True)

        st.markdown("### spaCy-Analyse")
        st.caption(result["spacy_status"])
        spacy_matches = result["spacy_matches"]
        if spacy_matches:
            selected_label = st.selectbox(
                "Kontext-Treffer für dieses Wort",
                options=[match["label"] for match in spacy_matches],
                index=min(result["selected_match_index"], len(spacy_matches) - 1),
                key="detail_spacy_match_index_selector",
            )
            selected_index = next(
                index for index, match in enumerate(spacy_matches) if match["label"] == selected_label
            )
            if selected_index != result["selected_match_index"]:
                st.session_state.detail_spacy_match_index = selected_index
                spacy_analyzer, demorphy_analyzer, smor_analyzer, dad_path, _ = load_optional_analyzers(
                    st.session_state.use_spacy,
                    st.session_state.use_demorphy,
                    st.session_state.use_wiktionary,
                    st.session_state.use_smor,
                    st.session_state.dad_path,
                )
                st.session_state.word_detail_result = _build_word_detail_result(
                    context_input=result["context"],
                    word_input=result["word"],
                    spacy_analyzer=spacy_analyzer,
                    demorphy_analyzer=demorphy_analyzer,
                    smor_analyzer=smor_analyzer,
                    dad_path=dad_path,
                    top_k=st.session_state.top_k,
                    selected_match_index=selected_index,
                )
                st.rerun()
        if result["spacy_match"] is not None:
            st.json(result["spacy_match"])
        else:
            st.info("Keine passende spaCy-Tokenanalyse für das Wort im Kontext gefunden.")
        with st.expander("Kontext-Tokens aus spaCy anzeigen"):
            st.json(result["spacy_context_tokens"])

        st.markdown("### DEMorphy-Analyse")
        if result["demorphy"] is not None:
            st.json(result["demorphy"])
        else:
            st.info("DEMorphy ist nicht verfügbar oder wurde deaktiviert.")

        st.markdown("### SMOR-Ausgabe")
        if result["smor"] is not None:
            smor_columns = st.columns(2)
            with smor_columns[0]:
                st.markdown("**Rohausgabe**")
                st.code("\n".join(result["smor"].get("analyses", [])) or "Keine SMOR-Zeilen", language="text")
            with smor_columns[1]:
                st.markdown("**Compound-Segmente**")
                st.json(result["smor"].get("compounds", []))
        else:
            st.info("SMOR ist nicht verfügbar oder wurde deaktiviert.")

        st.markdown("### Metrische Einordnung")
        meter = result["meter"]
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Silben", len(meter["syllables"]))
        with col2:
            st.metric("Stress-Kandidaten", len(meter["stress_candidates"]))
        with col3:
            st.metric("Rankings", len(meter["ranked_candidates"]))

        st.markdown("**Token-Metadaten**")
        st.json(meter["token"])
        st.markdown("**Silben**")
        st.write(meter["syllables"])
        st.markdown("**Compound-Splits**")
        st.write(meter["compound_splits"] or [[result["word"]]])
        st.markdown("**Inflektions-Endsilben**")
        st.write(meter["inflectional_ending_syllables"] or [])

        st.markdown("**Stresskandidaten des Worts**")
        st.dataframe(meter["stress_candidates"], use_container_width=True)

        st.markdown("**Gerankte metrische Einordnungen**")
        for index, candidate in enumerate(meter["ranked_candidates"], 1):
            with st.container(border=True):
                st.markdown(f"### {index}. **{candidate['Schema']}**")
                st.write(f"Pattern: {candidate['Pattern']}")
                st.write(f"Score: {candidate['Score']}")
                st.write(f"Cadence: {candidate['Cadence']}")
                st.caption(f"Sources: {candidate['Sources']}")
                debug = candidate["Debug"]
                score_cols = st.columns(4)
                with score_cols[0]:
                    st.metric("Alignment", f"{debug['alignment_penalty']:.4f}")
                with score_cols[1]:
                    st.metric("Token-Penalty", f"{debug['token_penalty']:.4f}")
                with score_cols[2]:
                    st.metric("Confidence-Loss", f"{debug['confidence_penalty']:.4f}")
                with score_cols[3]:
                    st.metric("Confidence", f"{debug['confidence_product']:.4f}")
                st.markdown("**Token-Auswahl für dieses Ranking**")
                st.json(debug["token_choices"])
                st.markdown("**Ausschlussgründe / Abwertungen**")
                if debug["exclusion_reasons"]:
                    for reason in debug["exclusion_reasons"]:
                        st.write(f"- {reason}")
                else:
                    st.write("Keine expliziten Ausschlussgründe; Kandidat wurde nur relativ schlechter als Alternativen bewertet.")

    with tree_tab:
        st.subheader("Baumansicht")
        st.caption(
            "Dieser Bereich ist für mehrstufige, gekoppelte Analysen gedacht, etwa für spätere rekursive Decomposition-Schritte."
        )
        stage_names = list(result["tree"].keys())
        selected_stage = st.radio(
            "Baum-Abschnitt",
            options=stage_names,
            horizontal=True,
            key="detail_tree_stage",
        )
        _render_tree(selected_stage, result["tree"][selected_stage])



def main():
    """Main Streamlit application."""
    st.set_page_config(
        page_title="German Meter Analyzer",
        page_icon="📖",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
        .main {
            padding: 0rem 0rem;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 2rem;
        }
        .stMetric {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 0.5rem;
            padding: 1rem;
            color: white;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    init_session_state()

    col1, col2 = st.columns([1, 3])
    with col1:
        st.image("https://via.placeholder.com/100/667eea/ffffff?text=📖", use_container_width=True)
    with col2:
        st.title("📖 German Meter Analyzer")
        st.markdown("*Ambiguous metrical analysis for German verse with confidence scoring*")

    st.divider()

    with st.sidebar:
        st.header("⚙️ Configuration")
        st.subheader("Input Settings")
        st.session_state.top_k = st.slider(
            "Number of ranked candidates",
            min_value=1,
            max_value=20,
            value=st.session_state.top_k,
            help="Display top-k metrical interpretations",
        )

        st.subheader("Lexicon Sources")
        st.session_state.use_wiktionary = st.checkbox(
            "🌐 Enable Wiktionary",
            value=st.session_state.use_wiktionary,
            help="Look up pronunciations from German Wiktionary (online API)",
        )
        wiktionary_status_label, wiktionary_status_value = _get_wiktionary_sidebar_status()
        st.caption("Status")
        st.metric(wiktionary_status_label, wiktionary_status_value)

        dad_file = st.file_uploader(
            "📄 DAD Lexicon (CSV/TSV)",
            type=["csv", "tsv", "txt"],
            help="Upload DAD Deutsche Aussprachedatenbank export",
        )
        if dad_file is not None:
            import tempfile

            with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
                tmp.write(dad_file.getvalue())
                st.session_state.dad_path = tmp.name
                st.success(f"✓ Loaded: {dad_file.name}")
        else:
            st.session_state.dad_path = None

        st.subheader("Linguistic Enrichment")
        st.session_state.use_spacy = st.checkbox(
            "🔤 Enable spaCy NLP",
            value=st.session_state.use_spacy,
            help="POS tagging, lemmatization, improved function-word detection",
        )
        st.session_state.use_demorphy = st.checkbox(
            "🧬 Enable DEMorphy",
            value=st.session_state.use_demorphy,
            help="Morphological decomposition for stress debugging",
        )
        st.session_state.use_smor = st.checkbox(
            "🔧 Enable SMOR",
            value=st.session_state.use_smor,
            help="Advanced compound splitting (requires SMOR binary in PATH)",
        )

        st.divider()
        st.caption("💡 Tip: Use the word inspector to understand failed analyses in detail")

    verse_tab, inspector_tab = st.tabs(["📖 Verse Analysis", "🔬 Word Inspector"])

    with verse_tab:
        _render_verse_analysis_tab()

    with inspector_tab:
        _render_word_inspector_tab()

    st.divider()
    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        st.markdown("[📚 GitHub](https://github.com/)")
    with col2:
        st.markdown("[📖 Documentation](./README.md)")
    with col3:
        st.markdown("[💬 Feedback](mailto:user@example.com)")


if __name__ == "__main__":
    main()
