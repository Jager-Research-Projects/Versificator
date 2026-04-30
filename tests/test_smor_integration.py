"""Tests for SMOR morphological analyzer integration."""

import pytest


def test_smor_analyzer_initialization():
    """Test SMOR analyzer can handle missing binary gracefully."""

    pytest.importorskip("smor")

    from german_meter.nlp.smor_analyzer import SmorAnalyzer

    # This will raise OSError if SMOR is not installed
    try:
        analyzer = SmorAnalyzer()
        assert analyzer is not None
    except OSError as e:
        # Expected if SMOR is not installed
        assert "SMOR binary not found" in str(e)


def test_smor_compound_parsing():
    """Test SMOR compound segmentation parsing."""

    from german_meter.nlp.smor_analyzer import SmorAnalyzer

    # Test the static parsing method without needing SMOR binary
    analyses = [
        "lieben<V><Inf> = lieb+en",
        "Lebensversicherung<N> = Leben<N>+s+Versicherung<N>",
    ]

    compounds = SmorAnalyzer._parse_compounds(analyses)

    assert len(compounds) >= 2
    # Check that parsing extracts segments
    compound_strs = ["+".join(c) for c in compounds]
    assert any("lieb" in s for s in compound_strs)
