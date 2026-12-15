"""OpenRouter enrichment, validation, and the processed recipe catalog."""

from tastyai.enrichment.catalog import build_catalog, catalog_progress
from tastyai.enrichment.client import EnrichmentClient
from tastyai.enrichment.schema import RecipeEnrichment

__all__ = [
    "EnrichmentClient",
    "RecipeEnrichment",
    "build_catalog",
    "catalog_progress",
]
