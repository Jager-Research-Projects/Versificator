# Complete Setup Guide for German Meter Analyzer

## 1. Environment Setup

### Windows PowerShell (Recommended)

```powershell
# Navigate to the project directory
cd c:\Users\jaege\OneDrive\Dokumente\Agenten_2\Versificator

# Create virtual environment (venv)
python -m venv .venv

# Activate the virtual environment
.venv\Scripts\Activate.ps1

# Upgrade pip, setuptools, and wheel
python -m pip install --upgrade pip setuptools wheel

# Install all dependencies (including Streamlit for GUI)
pip install -r requirements.txt

# Install spaCy German model (optional but recommended)
python -m spacy download de_core_news_sm

# Install the package in editable mode
pip install -e .

# Run tests to verify installation
pytest -v

# Start the GUI
streamlit run app.py
```

Then open your browser to: **http://localhost:8501**

### macOS/Linux

```bash
# Navigate to the project directory
cd /path/to/Versificator

# Create virtual environment
python3 -m venv .venv

# Activate the virtual environment
source .venv/bin/activate

# Upgrade pip, setuptools, and wheel
python -m pip install --upgrade pip setuptools wheel

# Install all dependencies
pip install -r requirements.txt

# Install spaCy German model (optional but recommended)
python -m spacy download de_core_news_sm

# Install the package in editable mode
pip install -e .

# Run tests to verify installation
pytest -v

# Start the GUI
streamlit run app.py
```

Then open your browser to: **http://localhost:8501**

## 2. What's Installed

### Core Package
- **german-meter**: The main analysis package (installed in editable mode)

### Core Dependencies
- `pytest`: Testing framework
- `regex`: Advanced regex support for patterns
- `streamlit`: Modern web-based GUI framework

### Linguistic Modules (Pre-installed)
- `spacy`: Natural Language Processing
  - Model: `de_core_news_sm` (German NLP model)
  - Provides: POS tagging, lemmatization, NER
- `regex`: Pattern matching

### Optional Packages (Commented in requirements.txt)
You can uncomment and install these for enhanced features:

```bash
# For better compound word analysis
pip install demorphy

# For advanced morphological analysis (requires SMOR binary)
# Download SMOR: https://www.cis.uni-muenchen.de/~schmid/tools/SMOR/
```

## 3. Using the Application

### Option A: Modern GUI (Recommended)

```bash
# Make sure venv is activated
.venv\Scripts\Activate.ps1

# Start the Streamlit app
streamlit run app.py
```

**Features:**
- 📝 Input German verse in an intuitive text area
- ⚙️ Configure all analysis options in the sidebar:
  - Select number of top candidates
  - Enable/disable Wiktionary lookup
  - Upload DAD lexicon files
  - Enable spaCy linguistic enrichment
  - Enable SMOR morphological analysis
- 📊 View results in multiple formats:
  - Rankings tab: Ranked metrical candidates with visual patterns
  - Tokens tab: Detailed token analysis (POS, lemma, function words)
  - Raw Data tab: Complete JSON representation
  - Info tab: Analysis metadata and configuration summary
- 📄 Download analysis results as JSON

### Option B: Command-Line Interface (for automation/scripting)

```bash
# Make sure venv is activated
.venv\Scripts\Activate.ps1

# Basic analysis
python -m german_meter.cli "Über allen Gipfeln ist Ruh"

# With options
python -m german_meter.cli "Über allen Gipfeln ist Ruh" \
  --top-k 10 \
  --use-spacy \
  --use-wiktionary \
  --json

# With DAD lexicon file
python -m german_meter.cli "Über allen Gipfeln ist Ruh" \
  --dad-path ./path/to/dad_export.csv

# Full options
python -m german_meter.cli --help
```

## 4. GUI Sidebar Configuration

### Lexicon Sources
- **Wiktionary**: Online German pronunciation lookup via MediaWiki API
- **DAD Export**: Upload CSV/TSV file from Deutsche Aussprachedatenbank
- **JSON Lexicon**: Built-in manual entries (always active)

### Linguistic Enrichment
- **spaCy NLP**: Enables POS tagging and function-word detection
  - Status: ✓ Installed (`de_core_news_sm` model loaded)
- **SMOR**: Advanced compound splitting and morphological analysis
  - Status: Optional (requires external binary)
  - Installation: https://www.cis.uni-muenchen.de/~schmid/tools/SMOR/

## 5. Testing the Installation

```bash
# Verify all tests pass
pytest -v

# Expected output:
# - 14 passed (core tests)
# - 5 skipped (optional features if not installed)

# Run specific test suites
pytest tests/test_cli.py -v         # CLI tests
pytest tests/test_nlp_integration.py -v  # NLP tests
```

## 6. Deactivating the Environment

When you're done, deactivate the virtual environment:

```powershell
# PowerShell
deactivate

# Bash/macOS/Linux
deactivate
```

## 7. Reactivating Later

```powershell
# PowerShell
.venv\Scripts\Activate.ps1

# Bash/macOS/Linux
source .venv/bin/activate
```

## 8. Troubleshooting

### "StreamlitAPIException: Cannot write to session state outside of a callback"
**Solution**: Refresh the page or restart the Streamlit server with `streamlit run app.py`

### spaCy model not found
```bash
python -m spacy download de_core_news_sm
```

### SMOR binary not found
**Solution**: Install SMOR from https://www.cis.uni-muenchen.de/~schmid/tools/SMOR/ and ensure it's in your system PATH

### Wiktionary API timeout
**Solution**: This is normal for slow connections. The tool will fall back to other lexicon sources.

### Port 8501 already in use
```bash
streamlit run app.py --server.port 8502
```

## 9. Project Structure

```
Versificator/
├── .venv/                          # Virtual environment
├── src/german_meter/               # Main package
│   ├── __init__.py
│   ├── analyzer.py                 # Main pipeline orchestration
│   ├── cli.py                      # Command-line interface
│   ├── models.py                   # Data structures
│   ├── tokenizer.py                # Text tokenization
│   ├── syllables.py                # Syllabification
│   ├── stress/                     # Stress analysis modules
│   ├── morphology/                 # Morphological analysis
│   ├── meter/                      # Metrical analysis
│   └── nlp/                        # NLP integrations (spaCy, SMOR)
├── tests/                          # Test suite
├── app.py                          # Streamlit GUI
├── requirements.txt                # Dependencies
├── pyproject.toml                  # Package configuration
└── README.md                       # Documentation
```

## 10. Next Steps

- 📚 Read [README.md](./README.md) for architecture overview
- 🧪 Explore example poetry with the GUI
- 📊 Analyze your own German verse
- 🔧 Tune scoring weights in `src/german_meter/meter/constraints.py`
- 🔌 Integrate with your applications via the Python API

## Quick Reference

| Task | Command |
|------|---------|
| Activate venv | `.venv\Scripts\Activate.ps1` |
| Start GUI | `streamlit run app.py` |
| Run CLI | `python -m german_meter.cli "verse"` |
| Run tests | `pytest -v` |
| Download spaCy model | `python -m spacy download de_core_news_sm` |
| Deactivate venv | `deactivate` |
