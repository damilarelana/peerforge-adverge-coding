#!/usr/bin/env python3
"""MCP server — 11 pure-query stdio-only (Type B), zero network listener. Per Part 213 §B."""
import sys
TOOLS = ["get_blast_radius","get_downstream_dependencies","get_upstream_callers","get_change_frequency","get_code_age","get_complexity_hotspots","get_coupling_metrics","continuity_preflight","continuity_declare","continuity_postflight","continuity_validate"]
print(f"MCP server skeleton: {len(TOOLS)} tools (11 pure-query)")
