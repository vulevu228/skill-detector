"""Skill Detector: daily history of German office-job ads and the skills they ask for."""

__version__ = "0.1.0"

# Bump on ANY change to how the collector searches (terms, splits, filters) and log it in
# docs/decisions.md. Stored in every collected row so a change never looks like a trend.
COLLECTOR_VERSION = 1
