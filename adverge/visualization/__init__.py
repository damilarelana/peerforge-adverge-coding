"""Visualization package (Part 216).

Exposes the chart and diagram helpers. Importing has no side effects.
"""
from adverge.subsystems.diagram_design import layer
from adverge.subsystems.graphify_diagram import mermaid
from adverge.subsystems.lieflat_charts import as_text, build

__all__ = ["as_text", "build", "layer", "mermaid"]
