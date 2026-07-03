"""Thin Anthropic-format wrapper. Wraps the `anthropic` SDK.

Header comment: minimal, since this is original code; no upstream reuse.
"""
from __future__ import annotations
from typing import Optional
import anthropic


def make_client(base_url: Optional[str], api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(base_url=base_url, api_key=api_key)
