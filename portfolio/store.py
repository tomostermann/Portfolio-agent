"""Lecture et écriture de content/projects.json (dans le repo du portfolio), toujours à travers le schéma."""

import json
import os
from pathlib import Path

from portfolio.schema import Portfolio

# Le fichier vit dans le repo du portfolio : c'est lui que le site affiche.
# L'agent n'en garde pas de copie, il lit et écrit directement là-bas.
# PORTFOLIO_DIR permet de pointer ailleurs (tests, autre version du site).
PORTFOLIO_DIR = Path(os.environ.get("PORTFOLIO_DIR", Path.home() / "PORTFOLIO" / "tom-ostermann")).expanduser()
CONTENT_PATH = PORTFOLIO_DIR / "content" / "projects.json"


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
