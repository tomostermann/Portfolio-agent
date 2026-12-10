"""Extrait les projets de src/data.js du portfolio vers content/projects.json.

Étape ponctuelle du volet A, déjà faite : les projets étaient écrits en dur
dans src/data.js ; ils sont maintenant dans content/projects.json du portfolio,
que le site lit directement. Ce script reste comme trace de la migration (il ne
marche plus tel quel, data.js n'exporte plus PROJECTS).

Plutôt que de parser du JavaScript à la main (fragile), on demande à Node
d'importer le module et de l'afficher en JSON : c'est Node qui lit le JS.

Il lit data.js et écrit content/projects.json dans le repo du portfolio.

Usage :
    uv run python scripts/extract_projects.py [--portfolio ~/PORTFOLIO/tom-ostermann] [--dry-run]
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from portfolio import CONTENT_PATH, Portfolio, save_projects  # noqa: E402
from portfolio.schema import slugify  # noqa: E402
from portfolio.store import PORTFOLIO_DIR  # noqa: E402


def read_js_projects(data_js: Path) -> list[dict]:
    """Importe PROJECTS depuis data.js avec Node et renvoie la liste brute."""
    code = (
        f"const m = await import({json.dumps(data_js.as_uri())});"
        "process.stdout.write(JSON.stringify(m.PROJECTS));"
    )
    out = subprocess.run(
        ["node", "--input-type=module", "-e", code],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--portfolio", type=Path, default=PORTFOLIO_DIR, help="dossier du repo portfolio")
    parser.add_argument("--dry-run", action="store_true", help="valide et affiche, sans écrire le fichier")
    args = parser.parse_args()

    data_js = args.portfolio.expanduser() / "src" / "data.js"
    raw = read_js_projects(data_js)
    print(f"{len(raw)} projets lus dans {data_js}")

    # Seul ajout par rapport au JS : un slug stable, déduit du titre.
    for p in raw:
        p["slug"] = slugify(p["title"])

    try:
        portfolio = Portfolio.model_validate({"projects": raw})
    except ValidationError as e:
        print("\nLe contenu extrait ne respecte pas le schéma, rien n'est écrit :\n")
        print(e)
        sys.exit(1)

    for p in portfolio.projects:
        star = "★" if p.featured else " "
        gh = "github" if p.github else "privé "
        print(f"  {star} {p.slug:<16} {p.date}  {gh}  {len(p.details.features)} features, {len(p.tags)} tags")

    if args.dry_run:
        print("\n--dry-run : fichier non écrit.")
        return
    save_projects(portfolio)
    print(f"\nÉcrit : {CONTENT_PATH}")


if __name__ == "__main__":
    main()
