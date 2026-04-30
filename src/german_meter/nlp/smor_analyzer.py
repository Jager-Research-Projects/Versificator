"""SMOR (Stuttgart Morphological Analyzer) integration for advanced morphological analysis."""

from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class SmorAnalysis:
    """SMOR morphological analysis result."""

    word: str
    analyses: list[str]  # Raw SMOR output lines
    compounds: list[list[str]]  # Parsed compound segmentations


class SmorAnalyzer:
    """Wrapper for SMOR German morphological analyzer."""

    def __init__(self, smor_path: str | Path | None = None):
        """Initialize SMOR analyzer.

        Args:
            smor_path: Path to SMOR binary. If None, searches PATH for 'smor' or 'smor-decode'.
        """

        self._smor_path = self._find_smor(smor_path)
        self._cache: dict[str, SmorAnalysis] = {}

    @staticmethod
    def _find_smor(custom_path: str | Path | None) -> str:
        """Locate SMOR binary in PATH or custom location."""

        if custom_path:
            path = Path(custom_path)
            if path.exists():
                return str(path)
            raise FileNotFoundError(f"SMOR binary not found at {custom_path}")

        # Project-local WSL distribution (Windows host + Linux SMOR package).
        project_root = Path(__file__).resolve().parents[3]
        local_smor_script = project_root / "tools" / "smor" / "dist" / "SMOR" / "smor-infl"
        if local_smor_script.exists():
            try:
                converted = subprocess.run(
                    ["wsl", "wslpath", "-a", str(local_smor_script).replace("\\", "/")],
                    capture_output=True,
                    text=True,
                    timeout=10.0,
                )
                if converted.returncode == 0:
                    return f"wsl-bash::{converted.stdout.strip()}"
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass

        # Try common SMOR binary names
        for cmd in ["smor", "smor-decode", "smor-segment"]:
            try:
                result = subprocess.run(
                    ["which", cmd],
                    capture_output=True,
                    text=True,
                    timeout=2.0,
                )
                if result.returncode == 0:
                    return cmd
            except (subprocess.TimeoutExpired, FileNotFoundError):
                continue

        # Windows-specific search
        try:
            result = subprocess.run(
                ["where", "smor"],
                capture_output=True,
                text=True,
                timeout=2.0,
            )
            if result.returncode == 0:
                return result.stdout.strip().split("\n")[0]
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

        raise OSError(
            "SMOR binary not found. Install SMOR and ensure it is in PATH, "
            "or pass smor_path explicitly. "
            "See: https://www.cis.uni-muenchen.de/~schmid/tools/SMOR/"
        )

    def analyze(self, word: str) -> SmorAnalysis:
        """Run SMOR morphological analysis on a word.

        Returns raw SMOR output and parsed compound segmentations.
        """

        cached = self._cache.get(word)
        if cached is not None:
            return cached

        try:
            if self._smor_path.startswith("wsl-bash::"):
                script_path = self._smor_path.split("::", 1)[1]
                script_dir = script_path.rsplit("/", 1)[0]
                escaped_word = shlex.quote(word)
                smor_cmd = (
                    f"cd '{script_dir}' && "
                    f"printf '%s\\n' {escaped_word} | "
                    "bin/fst-infl2 -d "
                    "-t lib/smor.ca "
                    "-t lib/smor-cap.ca "
                    "-t lib/smor-uc.ca "
                    "-t lib/smor-ss.ca "
                    "-t lib/smor-ascii.ca "
                    "lib/smor-guesser.ca"
                )
                result = subprocess.run(
                    ["wsl", "bash", "-lc", smor_cmd],
                    capture_output=True,
                    text=True,
                    timeout=120.0,
                )
                lines = result.stdout.strip().split("\n") if result.stdout.strip() else []
            else:
                result = subprocess.run(
                    [self._smor_path],
                    input=f"{word}\n",
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                )
                lines = result.stdout.strip().split("\n") if result.stdout.strip() else []
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
            # Fallback: return empty analysis
            return SmorAnalysis(word=word, analyses=[], compounds=[[word]])

        compounds = self._parse_compounds(lines)

        analysis = SmorAnalysis(word=word, analyses=lines, compounds=compounds or [[word]])
        self._cache[word] = analysis
        return analysis

    @staticmethod
    def _parse_compounds(analyses: list[str]) -> list[list[str]]:
        """Parse SMOR output to extract compound segmentations.

        SMOR typically outputs lines like:
          lieben<V><Inf> = lieb+en
          Lebensversicherung<N> = Leben<N>+s+Versicherung<N>
        We extract the right-hand side and split on + to get segments.
        """

        compounds: list[list[str]] = []
        seen: set[tuple[str, ...]] = set()

        for line in analyses:
            if line.startswith("analyze>") or line.startswith("generate>"):
                continue

            if "=" not in line:
                # Parse native SMOR(-infl) format, e.g. Haus<NN>Block<+NN><Masc><Nom><Pl>
                segments = re.findall(r"([A-Za-zÄÖÜäöüß]+)<", line)
                if len(segments) >= 2:
                    key = tuple(segments)
                    if key not in seen:
                        seen.add(key)
                        compounds.append(segments)
                continue

            # Split on = and extract the morphological segmentation
            parts = line.split("=", 1)
            if len(parts) != 2:
                continue

            segmentation = parts[1].strip()
            # Remove morphological tags like <V>, <N>, <Inf>
            cleaned = segmentation
            for tag in ["<V>", "<N>", "<Adj>", "<Adv>", "<Inf>", "<Imp>", "<2sg>", "<3sg>"]:
                cleaned = cleaned.replace(tag, "")

            # Split on + to get segments
            segments = [s.strip() for s in cleaned.split("+") if s.strip()]
            if segments:
                key = tuple(segments)
                if key not in seen:
                    seen.add(key)
                    compounds.append(segments)

        return compounds
