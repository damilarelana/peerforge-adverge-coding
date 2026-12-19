"""Persistent storage package (Part 73).

Exposes the store manager and thought stream. Importing the package has no side
effects; nothing is created until a store is opened.
"""
from adverge.persistent.manager import StoreManager
from adverge.persistent.pattern_thinker import think
from adverge.persistent.thought_stream import Thought, ThoughtStream

__all__ = ["StoreManager", "Thought", "ThoughtStream", "think"]
