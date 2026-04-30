# Task: Build a modular German meter analysis prototype in Python

Build a clean, modular Python prototype for analyzing possible metrical scansions of German verse lines.

The codebase should be written in Python, with English comments and docstrings. It should include a `venv`-friendly setup, a `requirements.txt`, and a clear `README.md`.

## Goal

The tool should take a German verse line as input and return possible metrical interpretations. It should not force a single result. Instead, it should generate multiple stress candidates and rank them against common verse schemas.

## Core pipeline

Implement the system as a modular pipeline:


verse line
→ tokenization
→ linguistic analysis
→ syllabification
→ lexical stress lookup
→ morphological fallback rules
→ compound handling
→ stress candidate generation
→ metrical schema matching
→ constraint-based scoring
→ ranked output

## required modules

suggested project structure
german_meter/
├── __init__.py
├── analyzer.py
├── tokenizer.py
├── syllables.py
├── stress/
│   ├── __init__.py
│   ├── ipa.py
│   ├── lexicon.py
│   ├── rules.py
│   └── candidates.py
├── morphology/
│   ├── __init__.py
│   ├── prefixes.py
│   ├── suffixes.py
│   ├── compounds.py
│   └── inflection.py
├── meter/
│   ├── __init__.py
│   ├── schemas.py
│   ├── constraints.py
│   └── scorer.py
├── models.py
└── cli.py
tests/
├── test_ipa.py
├── test_rules.py
├── test_scorer.py
requirements.txt
README.md

## Functional requirements
1. Tokenization

Provide a tokenizer for German verse lines.

It should:

preserve word order
ignore punctuation for stress purposes
retain punctuation metadata if useful later
2. Syllabification

Implement a simple German syllabification fallback.

It does not need to be perfect yet, but it should return plausible syllable units.

Example:
syllabify("gehen") == ["geh", "en"]
syllabify("Liebe") == ["Lie", "be"]

3. IPA stress extraction

Implement an IPA parser that extracts stress from IPA strings.

Use:

ˈ = primary stress
ˌ = secondary stress

Represent stress as:

0 = unstressed
1 = secondary stress
2 = primary stress

Example:

ipa_to_stress("ˈliːbə") == [2, 0]

The parser should be robust enough for common German IPA strings.

4. Lexicon abstraction

Create a lexicon interface.

It should support multiple sources later:

DAD / Deutsche Aussprachedatenbank
Wiktionary
local CSV or JSON lexicon
fallback rule-based stress

For now, implement a simple local lexicon loader from JSON:

{
  "Liebe": {
    "ipa": "ˈliːbə",
    "source": "manual",
    "confidence": 1.0
  }
}
5. Morphological fallback rules

Implement German-specific fallback rules for:

unstressed prefixes: be-, ver-, er-, zer-, ge-
potentially stressed separable prefixes: an-, auf-, ein-, aus-, vor-, zu-
unstressed inflectional endings: -e, -en, -er, -es, -st, -t, -te, -ten
common unstressed derivational suffixes: -ung, -heit, -keit, -lich, -isch
stress-attracting suffixes: -ion, -ität, -ei

These rules should generate candidates, not hard decisions.

6. Compound handling

Implement a basic compound splitter abstraction.

For now:

use dictionary-based candidate splitting
detect common linking elements such as s, es, n, en, er
return multiple possible compound analyses

Example:

split_compound("Lebensversicherung")

Possible output:

[
  ["Leben", "s", "Versicherung"],
  ["Lebensversicherung"]
]

Do not assume compound splitting is always unambiguous.

7. Stress candidate generation

For each token, generate one or more stress patterns.

Example:

"Liebe" -> [[2, 0]]
"verstehen" -> [[0, 2, 0]]
"Lebensversicherung" -> [[2, 0, 0, 1, 0, 0]]

The system should preserve confidence and source metadata.

8. Meter schemas

Implement common meter schemas:

iamb      x /
trochee   / x
dactyl    / x x
anapest   x x /

Represent target schemas as binary patterns:

0 = weak position
1 = strong position

Support repeated schemas up to the length of the syllable sequence.

9. Constraint-based scoring

Implement a weighted constraint scorer.

Initial constraints:

primary stress on weak position: high penalty
unstressed syllable on strong position: medium penalty
secondary stress flexible: low penalty
function words are preferably weak
inflectional endings are preferably weak
allow optional anacrusis
detect masculine and feminine cadence

The scorer should return ranked candidates, not only the best match.

10. Output format

Return structured results.

Example:

{
  "line": "Über allen Gipfeln ist Ruh",
  "tokens": [...],
  "candidates": [
    {
      "schema": "trochee",
      "pattern": [2, 0, 2, 0, 2, 0, 2],
      "score": 1.5,
      "cadence": "masculine",
      "source_notes": ["lexicon", "rule_fallback"]
    }
  ]
}
# Code quality requirements

Use type hints.
Use dataclasses or Pydantic models for structured data.
Keep modules small and testable.
Avoid large monolithic functions.
Add English comments where logic is linguistically non-obvious.
Write unit tests for:
IPA stress extraction
suffix/prefix fallback rules
compound splitting
schema generation
scoring

# CLI

Add a minimal CLI:

python -m german_meter.cli "Über allen Gipfeln ist Ruh"

Expected output:

Line: Über allen Gipfeln ist Ruh

1. trochee, score=1.5
   pattern: / x / x / x /

# README requirements

The README should explain:

project goal
setup with virtual environment
installation steps
example usage
architecture overview
limitations
planned future integrations:
DAD
Wiktionary
spaCy
DEMorphy
SMOR
advanced compound splitting

# Environment

Provide:

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

requirements.txt should initially include only lightweight dependencies unless clearly needed.

Suggested initial dependencies:

pytest
regex

Optional future dependencies can be documented in the README, but should not be mandatory yet.

# Important design principle

The tool must treat German metrical analysis as an ambiguous, weighted optimization problem.

Do not implement the system as a deterministic rule engine.

Every linguistic module should be allowed to return multiple candidates with confidence scores.