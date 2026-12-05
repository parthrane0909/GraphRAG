#!/usr/bin/env bash
# Install SciSpacy models + spaCy fallback model (not published as pinned PyPI wheels).
# Requires the backend venv to be activated.
set -euo pipefail

SCISPACY_BASE="https://s3-us-west-2.amazonaws.com/ai2-s2-scispacy/releases/v0.5.4"

# Sentence segmentation + generic scientific NER
pip install "${SCISPACY_BASE}/en_core_sci_sm-0.5.4.tar.gz"
# Typed scientific NER (GENE_OR_GENE_PRODUCT, DISEASE, SIMPLE_CHEMICAL, ORGANISM, ...)
pip install "${SCISPACY_BASE}/en_ner_bionlp13cg_md-0.5.4.tar.gz"
# spaCy fallback (also used if SciSpacy models are unavailable)
pip install "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"

echo "Models installed."
