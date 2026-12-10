"""Contenu du portfolio : schéma des fiches projet, lecture et écriture de content/projects.json."""

from portfolio.schema import Metric, Portfolio, Project, ProjectDetails
from portfolio.store import CONTENT_PATH, load_projects, save_projects

__all__ = [
    "CONTENT_PATH",
    "Metric",
    "Portfolio",
    "Project",
    "ProjectDetails",
    "load_projects",
    "save_projects",
]
