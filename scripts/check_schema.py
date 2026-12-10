"""Observer le schéma au travail.

1. Recharge content/projects.json et confirme qu'il est valide.
2. Soumet quelques fiches volontairement fausses, comme pourrait en produire un
   LLM, et affiche ce que Pydantic répond. Aucune n'est écrite.

Usage :
    uv run python scripts/check_schema.py
"""

import sys
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from portfolio import CONTENT_PATH, Portfolio, Project, load_projects  # noqa: E402

portfolio = load_projects()
print(f"OK : {CONTENT_PATH.name} valide, {len(portfolio.projects)} projets.")
print("JSON Schema généré (ce que verra le LLM de l'agent) :", ", ".join(Project.model_json_schema()["properties"]))

base = portfolio.get("tardis").model_dump(mode="json")

cas = {
    "date au mauvais format": {**base, "date": "2026-02"},
    "champ inventé par le LLM": {**base, "difficulty": "hard"},
    "lien hors GitHub": {**base, "github": "https://gitlab.com/tom/tardis"},
    "aucune fonctionnalité": {**base, "details": {**base["details"], "features": []}},
    "projet phare sans pitch": {**base, "featured": True},
}
for nom, fiche in cas.items():
    try:
        Project.model_validate(fiche)
        print(f"\n✗ {nom} : accepté (ne devrait pas)")
    except ValidationError as e:
        premier = e.errors()[0]
        lieu = ".".join(str(x) for x in premier["loc"]) or "(fiche)"
        print(f"\n✓ {nom} : refusé\n    {lieu} → {premier['msg']}")

# Règle sur l'ensemble du fichier : deux projets phares.
deux_phares = portfolio.model_dump(mode="json")
deux_phares["projects"][1] = {**deux_phares["projects"][1], "featured": True, "pitch": "x", "metrics": [{"value": "1", "label": "x"}]}
try:
    Portfolio.model_validate(deux_phares)
    print("\n✗ deux projets phares : accepté (ne devrait pas)")
except ValidationError as e:
    print(f"\n✓ deux projets phares : refusé\n    → {e.errors()[0]['msg']}")
