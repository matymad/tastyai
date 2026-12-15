"""Pinecone recipe index: document mapping, ingest, and search."""

from tastyai.index.client import ensure_index, open_index
from tastyai.index.ingest import ingest_frame
from tastyai.index.mapping import recipe_to_document
from tastyai.index.search import search_recipes

__all__ = [
    "ensure_index",
    "ingest_frame",
    "open_index",
    "recipe_to_document",
    "search_recipes",
]
