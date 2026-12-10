"""Extrait les projets de src/data.js du portfolio vers content/projects.json.

Étape ponctuelle du volet A : aujourd'hui les projets sont écrits en dur dans un
module JavaScript. On les sort dans un JSON validé, qui deviendra la source que
l'agent lit et modifie (via le futur serveur MCP Portfolio).

Plutôt que de parser du JavaScript à la main (fragile), on demande à Node
d'importer le module et de l'afficher en JSON : c'est Node qui lit le JS.

Le repo du portfolio n'est que lu, jamais modifié.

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

DEFAULT_PORTFOLIO = Path.home() / "PORTFOLIO" / "tom-ostermann"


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
    parser.add_argument("--portfolio", type=Path, default=DEFAULT_PORTFOLIO, help="dossier du repo portfolio")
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
    print(f"\nÉcrit : {CONTENT_PATH.relative_to(Path.cwd()) if CONTENT_PATH.is_relative_to(Path.cwd()) else CONTENT_PATH}")


if __name__ == "__main__":
    main()
