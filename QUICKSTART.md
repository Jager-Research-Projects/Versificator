# 🚀 Quick Start Guide

## German Meter Analyzer - Get Started in 2 Minutes

### Windows Users (Easiest)

**Option 1: One-Click Setup and Launch (Recommended)**
1. Download/Extract the project
2. Double-click: **`setup_and_run.ps1`**
   - If you get an error about execution policies:
     - Right-click `setup_and_run.ps1` → "Run with PowerShell"
     - Or open PowerShell and run: `Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope CurrentUser`
3. Wait for setup to complete (30-60 seconds on first run)
4. Browser opens automatically to GUI

**Option 2: Manual Setup**
1. Open PowerShell in the project folder
2. Run:
   ```powershell
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m spacy download de_core_news_sm
   pip install -e .
   streamlit run app.py
   ```
3. Open browser to: `http://localhost:8501`

**Option 3: Batch File (For those who prefer .bat)**
- Double-click: **`run_gui.bat`**
- Make sure you've run Option 1 or 2 first for initial setup

### macOS/Linux Users

1. Open Terminal in the project folder
2. Run:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python -m spacy download de_core_news_sm
   pip install -e .
   streamlit run app.py
   ```
3. Open browser to: `http://localhost:8501`

---

## Using the GUI

### Step 1: Enter Your Verse
- Type or paste a German verse line in the text area
- Example: `Über allen Gipfeln ist Ruh`

### Step 2: Configure (Optional)
Use the sidebar to:
- **Adjust top candidates**: How many metrical interpretations to show
- **Enable Wiktionary**: Online pronunciation lookup
- **Upload DAD lexicon**: For enhanced lexical data
- **Enable spaCy NLP**: Better linguistic analysis
- **Enable SMOR**: Advanced compound analysis (requires binary)

### Step 3: Analyze
- Click **🔍 Analyze** button
- Results appear in seconds

### Step 4: Explore Results
- **📈 Rankings**: Top metrical candidates with scores
- **🔤 Tokens**: Word-by-word analysis
- **📄 Raw Data**: Complete JSON representation
- **ℹ️ Info**: Metadata and configuration

### Step 5: Export (Optional)
- Click **⬇️ Download JSON** to save results

---

## Command Line (If You Prefer)

```bash
# Activate environment first
.venv\Scripts\Activate.ps1  # Windows
source .venv/bin/activate   # macOS/Linux

# Basic analysis
python -m german_meter.cli "Über allen Gipfeln ist Ruh"

# With options
python -m german_meter.cli "Über allen Gipfeln ist Ruh" --use-spacy --use-wiktionary --json

# Show all options
python -m german_meter.cli --help
```

---

## Testing

```bash
# Activate environment
.venv\Scripts\Activate.ps1

# Run tests (should see 17 passed, 2 skipped)
pytest -v
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Module not found" | Run `pip install -e .` |
| "StreamlitAPIException" | Refresh page or restart with `streamlit run app.py` |
| GUI doesn't open | Try `streamlit run app.py --server.runOnSave true` |
| Port 8501 in use | Use `streamlit run app.py --server.port 8502` |
| spaCy model missing | Run `python -m spacy download de_core_news_sm` |
| Slow on first run | Normal - spaCy model is loading. Subsequent runs are fast. |

---

## Next Steps

- 📚 Read [SETUP.md](./SETUP.md) for detailed configuration
- 📖 Read [README.md](./README.md) for architecture
- 🧪 Try example poetry with the GUI
- 🔧 Customize scoring weights if needed
- 🔌 Integrate into your Python applications

---

## What's Happening Behind the Scenes?

```
Your Input
    ↓
Tokenization (word extraction with punctuation)
    ↓
Optional: spaCy NLP (POS tagging, lemmatization)
    ↓
Syllabification (heuristic vowel grouping)
    ↓
Stress Generation (lexicon + morphological rules)
    ↓
Optional: SMOR (compound analysis)
    ↓
Metrical Schema Matching (iamb, trochee, dactyl, etc.)
    ↓
Constraint-Based Scoring (weighted penalties)
    ↓
Top-K Ranking
    ↓
Results (shown in GUI or CLI)
```

---

## Architecture Highlights

- ✅ **Modular**: Each component is independent and replaceable
- ✅ **Ambiguous**: Returns multiple candidates with confidence scores
- ✅ **Extensible**: Easy to add new lexicon sources, analyzers, or metrics
- ✅ **Graceful Degradation**: Works without optional dependencies
- ✅ **Type-Safe**: Full Python type hints throughout
- ✅ **Tested**: 17 unit tests + integration tests

---

## Questions or Issues?

1. Check [SETUP.md](./SETUP.md) for detailed configuration
2. Review error messages - they include helpful hints
3. Look at [README.md](./README.md) for architecture details
4. Try the CLI for debugging: `python -m german_meter.cli "..." --json`

---

**Happy analyzing! 📖✨**
