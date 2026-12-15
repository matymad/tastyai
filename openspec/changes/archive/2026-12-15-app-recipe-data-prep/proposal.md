# Add recipe dataset prep

## Why
The search agent must use a provided dataset from RecipeNLG which needs some cleanup before use. The most important thing to fix about the dataset is most of the recipes does not include any cook time, cousine type and nutrition facts. The dataset needs some preparation before embeed it into Pinecone.

## What Changes
- Download the RecipeNLG dataset into `data/raw/`.
- Profile the dataset with pandas and NumPy (distributions, nulls, duplicates, length stats, reject examples) and save quality signals.
- Clean and prefilter with pandas and NumPy.
- Post-filter, dedupe, extract free signals, and write a diverse 30k sub-dataset for LLM enrichment.

## Capabilities
### New Capabilities
- `recipe-dataset`: download, pandas/NumPy profiling and cleanup, filtering, diversity sampling, and the 30k sub-dataset catalog schema.

## Impact
- New code: `src/tastyai/data/` (download, pandas/NumPy profile and cleanup helpers, filters), `scripts/prepare_dataset.py`, `notebooks/01_profile_recipenlg.ipynb`, `tests/data/`.
- New dependencies: `pandas`, `numpy`, `pyarrow`, `ftfy`.
- External: Hugging Face (dataset download) https://huggingface.co/datasets/Mahimas/recipenlg.
- Disk: ~1 GB total file size.