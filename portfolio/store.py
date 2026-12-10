"""Lecture et écriture de content/projects.json, toujours à travers le schéma."""

import json
from pathlib import Path

from portfolio.schema import Portfolio

CONTENT_PATH = Path(__file__).resolve().parent.parent / "content" / "projects.json"


def load_projects(path: Path = CONTENT_PATH) -> Portfolio:
    """Lit le fichier et le valide. Lève pydantic.ValidationError s'il est invalide."""
    return Portfolio.model_validate_json(path.read_text(encoding="utf-8"))


def save_projects(portfolio: Portfolio, path: Path = CONTENT_PATH) -> None:
    """Revalide puis écrit le fichier.

    On revalide car un objet Pydantic peut avoir été modifié après sa création
    (les affectations ne sont pas vérifiées par défaut). Rien n'est écrit si
    la validation échoue.
    """
    checked = Portfolio.model_validate(portfolio.model_dump())
    data = checked.model_dump(mode="json", exclude_none=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Écriture dans un fichier temporaire puis renommage : le fichier final
    # n'est jamais à moitié écrit, même si le script plante au milieu.
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
