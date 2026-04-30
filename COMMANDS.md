# Command Reference - German Meter Analyzer

## Quick Commands

### Start GUI (Windows - Easiest)
```powershell
setup_and_run.ps1
```
Or double-click the file.

### Start GUI (Any OS - Manual)
```bash
.venv\Scripts\Activate.ps1       # Windows
source .venv/bin/activate         # macOS/Linux

streamlit run app.py
```
Then open: http://localhost:8501

### Command-Line Analysis
```bash
# Activate first
.venv\Scripts\Activate.ps1

# Basic
python -m german_meter.cli "Über allen Gipfeln ist Ruh"

# With options
python -m german_meter.cli "Line" \
  --top-k 10 \
  --use-spacy \
  --use-wiktionary \
  --use-smor \
  --json

# Show all CLI options
python -m german_meter.cli --help
```

### Run Tests
```bash
.venv\Scripts\Activate.ps1
pytest -v
```

### Install spaCy Model
```bash
.venv\Scripts\Activate.ps1
python -m spacy download de_core_news_sm
```

### Manage Virtual Environment

#### Activate
```powershell
.venv\Scripts\Activate.ps1       # Windows PowerShell
.venv\Scripts\activate.bat        # Windows CMD
source .venv/bin/activate         # macOS/Linux
```

#### Deactivate
```bash
deactivate
```

#### Update Pip
```bash
python -m pip install --upgrade pip
```

### Dependency Management

#### Install All Dependencies
```bash
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

#### Install Optional Features
```bash
# Morphological analysis (alternative to SMOR)
pip install demorphy

# SMOR requires binary installation from:
# https://www.cis.uni-muenchen.de/~schmid/tools/SMOR/
```

#### List Installed Packages
```bash
pip list
```

#### Update All Packages
```bash
pip install --upgrade -r requirements.txt
```

### Python API Usage

#### In Python Script
```python
from german_meter.analyzer import analyze_line

# Basic
result = analyze_line("Über allen Gipfeln ist Ruh")
print(result.line)
for candidate in result.candidates:
    print(f"{candidate.schema}: {candidate.score}")

# With options
from german_meter.nlp.spacy_analyzer import SpacyAnalyzer
spacy = SpacyAnalyzer()

result = analyze_line(
    "Über allen Gipfeln ist Ruh",
    top_k=10,
    use_wiktionary=True,
    spacy_analyzer=spacy
)

# Export as JSON
import json
print(json.dumps(result.to_dict(), indent=2))
```

#### In Jupyter/IPython
```python
%pip install -e /path/to/Versificator
from german_meter.analyzer import analyze_line
result = analyze_line("Your verse here")
```

### Streamlit-Specific Commands

#### Run with Custom Port
```bash
streamlit run app.py --server.port 8502
```

#### Run in Development Mode
```bash
streamlit run app.py --logger.level=debug
```

#### Clear Streamlit Cache
```bash
streamlit cache clear
```

#### Show Streamlit Config
```bash
streamlit config show
```

### Docker (If Available)

```bash
# Build image
docker build -t german-meter .

# Run container
docker run -p 8501:8501 german-meter
```

### Version & Debug Info

```bash
.venv\Scripts\Activate.ps1

# Check Python version
python --version

# Check package version
python -c "import german_meter; print(german_meter.__version__)"

# List all packages
pip list | grep -i "streamlit\|spacy\|german"

# Check spaCy model
python -m spacy info de_core_news_sm
```

## Environment Variables

### Set Custom spaCy Model Cache
```bash
$env:SPACY_MODEL_PATH = "C:\custom\path"  # Windows PowerShell
export SPACY_MODEL_PATH=/custom/path       # macOS/Linux
```

### Set Streamlit Config Directory
```bash
$env:STREAMLIT_CONFIG_DIR = "C:\path"      # Windows
export STREAMLIT_CONFIG_DIR=/path          # macOS/Linux
```

## File Locations

### Virtual Environment
- **Windows**: `.venv\Scripts\Activate.ps1`
- **Unix**: `.venv/bin/activate`
- **Python Executable**: `.venv/Scripts/python.exe` (Windows) or `.venv/bin/python` (Unix)

### Configuration Files
- **Streamlit**: `~/.streamlit/config.toml`
- **spaCy Models**: `~/.cache/spacy/` or environment variable
- **Project Config**: `pyproject.toml`
- **Dependencies**: `requirements.txt`

### Key Application Files
- **GUI**: `app.py`
- **CLI**: `src/german_meter/cli.py`
- **Core Module**: `src/german_meter/analyzer.py`
- **Tests**: `tests/test_*.py`

## Troubleshooting Commands

### Verify Installation
```bash
.venv\Scripts\Activate.ps1
python -c "import streamlit; import spacy; import german_meter; print('✓ All OK')"
```

### Test spaCy Model
```bash
.venv\Scripts\Activate.ps1
python -m spacy info de_core_news_sm
python -c "import spacy; nlp = spacy.load('de_core_news_sm'); print(nlp('Test'))"
```

### Test Streamlit
```bash
.venv\Scripts\Activate.ps1
python -c "import streamlit as st; print(f'Streamlit {st.__version__}')"
```

### View Package Dependencies
```bash
.venv\Scripts\Activate.ps1
pip show german-meter
pip show streamlit
```

### Run Specific Tests
```bash
.venv\Scripts\Activate.ps1
pytest tests/test_cli.py -v                 # CLI tests
pytest tests/test_nlp_integration.py -v     # NLP tests
pytest tests/test_scorer.py -v              # Scoring tests
pytest -k "spacy" -v                        # Specific feature
```

## Performance Monitoring

### Monitor Streamlit Server
```bash
# In another terminal while server is running
streamlit show
```

### Check System Resources
```bash
# Windows
Get-Process python | Select-Object Name, WorkingSet

# macOS/Linux
ps aux | grep python
```

## Useful Files to Edit

### Add Custom Lexicon Entries
- File: `lexicon_data.json`
- Format: `{"word": [{"ipa": "...", "stress": [1, 0]}]}`

### Adjust Scoring Weights
- File: `src/german_meter/meter/constraints.py`
- Find `ConstraintWeights` dataclass

### Configure Default CLI Behavior
- File: `src/german_meter/cli.py`
- Find `parser.set_defaults()`

### Customize spaCy Function Words
- File: `src/german_meter/nlp/spacy_analyzer.py`
- Find `is_function_word_by_pos()`

## Package Development

### Install in Development Mode
```bash
pip install -e .
```

### Build Package
```bash
pip install build
python -m build
```

### Upload to PyPI (Advanced)
```bash
pip install twine
python -m twine upload dist/*
```

---

## Quick Reference Table

| Task | Command |
|------|---------|
| Start GUI | `setup_and_run.ps1` or `streamlit run app.py` |
| Analyze verse | `python -m german_meter.cli "verse"` |
| Run tests | `pytest -v` |
| Activate venv | `.venv\Scripts\Activate.ps1` |
| Deactivate venv | `deactivate` |
| Install deps | `pip install -r requirements.txt` |
| Show CLI help | `python -m german_meter.cli --help` |
| Download spaCy | `python -m spacy download de_core_news_sm` |
| List packages | `pip list` |
| Show Python ver | `python --version` |

---

**For more details, see SETUP.md and README.md**
