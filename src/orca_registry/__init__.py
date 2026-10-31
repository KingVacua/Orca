"""Orca engine registry — Apollyon's capability map, made executable."""

from .validator import BOUNDARY_TIERS, STATUS_TAXONOMY, validate_registry, summarize

__all__ = [
    "BOUNDARY_TIERS",
    "STATUS_TAXONOMY",
    "validate_registry",
    "summarize",
]
