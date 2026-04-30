# German Meter Analysis Prototype

A modular Python prototype for ambiguous metrical analysis of German verse lines.

## Goal

The tool analyzes a German verse line and returns multiple ranked metrical interpretations instead of a single deterministic output.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

On Windows PowerShell activation is:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

## Installation and Usage

### Quick Start (GUI - Recommended)

```bash
streamlit run app.py
```

Then open your browser to `http://localhost:8501` and enjoy the modern, interactive interface!

**GUI Features:**
- 🎨 Modern, intuitive web interface
- 📝 Real-time verse input with syntax highlighting
- ⚙️ Easy configuration of all analysis options
- 📊 Interactive result visualization with multiple tabs
- 📋 Token-level linguistic analysis display
- 📄 JSON export and download capabilities
- 📈 Visual pattern representation
- 🔄 Clear/Reset functionality
- 📱 Responsive design that works on desktop and mobile

### Command Line Interface

Run tests:

```bash
pytest
```

Run the CLI:

```bash
python -m german_meter.cli "Über allen Gipfeln ist Ruh"
```

Use a DAD export file (CSV/TSV with columns `word,ipa,source,confidence`):

```bash
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --dad-path ./data/dad_export.csv
```

Enable Wiktionary lookup as an additional online source:

```bash
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-wiktionary
```

### Wiktionary User-Agent Configuration (recommended)

Wikimedia requires API clients to send an identifiable User-Agent, ideally with project URL and contact address.
This helps prevent stricter anonymous throttling and makes rate-limit handling more predictable.

Create a local `.env` file in the project root:

```dotenv
WIKTIONARY_APP_NAME=Versificator
WIKTIONARY_APP_VERSION=1.0
WIKTIONARY_PROJECT_URL=https://github.com/Jager-Research-Projects/Versificator
WIKTIONARY_CONTACT_EMAIL=your.email@example.com
WIKTIONARY_APP_DESCRIPTION=German verse meter analysis
```

Effective User-Agent format used by the app:

```text
AppName/Version (ProjectURL; ContactEmail; Description)
```

How to keep values safely:

- `.env` is ignored by git and should contain your real contact email.
- `.env.example` is versioned and documents the required keys without exposing personal data.
- You can also set the same keys via OS environment variables; they override values from `.env`.

Without URL/email, the app falls back to a generic project User-Agent and may hit stricter Wikimedia rate limits.

Enable spaCy for POS tagging and better function-word detection (requires spaCy and de_core_news_sm):

```bash
# Install optional dependencies:
pip install spacy
python -m spacy download de_core_news_sm

# Use with CLI:
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-spacy
```

Enable DEMorphy for improved morphological decomposition (requires DEMorphy):

```bash
# Install optional dependency:
pip install demorphy

# Use with CLI:
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-demorphy
```

Enable SMOR for advanced compound splitting and morphological analysis (requires SMOR):

```bash
# Install SMOR (download from https://www.cis.uni-muenchen.de/~schmid/tools/SMOR/)
# Ensure SMOR binary is in PATH or specify path:
# python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-smor

# Use with CLI (if SMOR is in PATH):
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-smor
```

Combine multiple sources for enhanced analysis:

```bash
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-spacy --use-demorphy --use-smor --use-wiktionary
```

Structured JSON output:

```bash
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --json
```

## Architecture

Pipeline:

verse line -> tokenization -> linguistic analysis -> syllabification -> lexical stress lookup -> morphological fallback rules -> compound handling -> stress candidate generation -> metrical schema matching -> constraint-based scoring -> ranked output

Key modules:

- `src/german_meter/tokenizer.py`: tokenization with punctuation metadata
- `src/german_meter/syllables.py`: fallback syllabification
- `src/german_meter/stress/ipa.py`: IPA stress extraction
- `src/german_meter/stress/lexicon.py`: JSON lexicon abstraction
- `src/german_meter/stress/lexicon.py`: DAD and Wiktionary adapters
- `src/german_meter/stress/rules.py`: morphological stress fallback rules
- `src/german_meter/stress/nlp_rules.py`: DEMorphy-based decomposition rules
- `src/german_meter/stress/smor_rules.py`: SMOR-based compound analysis rules
- `src/german_meter/morphology/compounds.py`: dictionary-based compound splitting
- `src/german_meter/meter/schemas.py`: schema pattern generation
- `src/german_meter/meter/scorer.py`: weighted constraint scoring
- `src/german_meter/nlp/spacy_analyzer.py`: optional spaCy integration for POS/lemma
- `src/german_meter/nlp/demorphy_analyzer.py`: optional DEMorphy morphological decomposition
- `src/german_meter/nlp/smor_analyzer.py`: optional SMOR advanced compound splitting
- `src/german_meter/analyzer.py`: pipeline orchestration
- `src/german_meter/cli.py`: command-line interface

## Output Structure

The analyzer returns structured output with line, token list, and ranked candidates containing schema, stress pattern, score, cadence, and source notes.

## Limitations

- Syllabification is heuristic and intentionally lightweight.
- Compound splitting is dictionary-based and ambiguous by design.
- Lexicon coverage is small and currently based on local JSON entries.
- Scoring weights are initial defaults and need empirical tuning.

## Planned Integrations

- ✓ DAD (Deutsche Aussprachedatenbank) - CSV/TSV export adapter available
- ✓ Wiktionary - online IPA lookup via MediaWiki API
- ✓ spaCy - POS tagging, lemmatization for better function-word detection
- ✓ DEMorphy - morphological decomposition for compound analysis
- ✓ SMOR - advanced compound splitting and morphological analysis
- Future: additional morphological tools and model integration

## Design Principle

German metrical analysis is treated as an ambiguous weighted optimization problem. Every module can emit multiple candidates with confidence scores.
