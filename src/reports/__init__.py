"""EMR Gossip Network - Reports Module.

This module generates gossip-style reports from detected EMR contradictions.
"""

from .gossip import GossipReportGenerator, GossipTone
from .output import output_json, output_markdown, output_html, output_console, output_gexf

__all__ = [
    "GossipReportGenerator",
    "GossipTone",
    "output_json",
    "output_markdown",
    "output_html",
    "output_console",
    "output_gexf",
]
