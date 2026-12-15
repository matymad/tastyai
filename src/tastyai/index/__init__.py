"""Pinecone recipe index: document mapping, ingest, search, and fetch."""

from tastyai.index.client import ensure_index, open_index
from tastyai.index.ingest import ingest_frame
from tastyai.index.mapping import recipe_to_document
from tastyai.index.records import fetch_recipe, list_facets
from tastyai.index.search import search_recipes

__all__ = [
    "ensure_index",
    "fetch_recipe",
    "ingest_frame",
    "list_facets",
    "open_index",
    "recipe_to_document",
    "search_recipes",
]
