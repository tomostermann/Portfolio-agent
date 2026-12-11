"""Observer le serveur MCP Portfolio, sans toucher au vrai portfolio.

Le script clone le portfolio dans un dossier temporaire, lance le serveur dessus
(variable PORTFOLIO_DIR), puis joue le rôle du client :
  1. liste les outils et leurs annotations (lecture / écriture) ;
  2. lit les fiches ;
  3. tente d'ajouter une fiche mal formée -> refus du schéma ;
  4. ajoute une fiche correcte -> commit sur agent/<slug> ;
  5. retouche cette fiche -> second commit sur la même branche ;
  6. montre le diff que Tom relirait, et vérifie que dev n'a pas bougé.
Le clone est supprimé à la fin.

Usage :
    uv run python scripts/try_portfolio_server.py
    uv run python scripts/try_portfolio_server.py --keep   # garde le clone pour fouiller
"""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent
REAL_PORTFOLIO = Path(os.environ.get("PORTFOLIO_DIR", Path.home() / "PORTFOLIO" / "tom-ostermann")).expanduser()


def titre(t: str) -> None:
    print(f"\n── {t} " + "─" * (60 - len(t)))


async def scenario(sandbox: Path) -> None:
    env = {**os.environ, "PORTFOLIO_DIR": str(sandbox)}
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "servers" / "portfolio_server.py")], env=env)

    async with Client(params) as client:
        titre("1. Outils exposés")
        for t in (await client.list_tools()).tools:
            a = t.annotations
            genre = "lecture" if a and a.read_only_hint else "ÉCRITURE"
            print(f"  {t.name:<15} [{genre}]  {(t.description or '').strip().splitlines()[0]}")

        titre("2. list_projects")
        res = await client.call_tool("list_projects", {})
        for p in res.structured_content["result"]:
            print(f"  {p['slug']:<16} {p['date']}  {'★' if p['featured'] else ' '} {p['title']}")

        fiche = (await client.call_tool("get_project", {"slug": "tardis"})).structured_content
        print(f"\n  get_project('tardis') -> {len(fiche)} champs : {', '.join(fiche)}")

        titre("3. add_project avec une fiche mal formée")
        mauvaise = {**fiche, "slug": "demo-agent", "date": "2026-12", "difficulty": "facile"}
        res = await client.call_tool("add_project", {"project": mauvaise})
        print("  erreur :", res.is_error)
        print("  " + res.content[0].text[:400])

        titre("4. add_project avec une fiche correcte")
        bonne = {**fiche, "slug": "demo-agent", "title": "DEMO AGENT", "date": "12/2026",
                 "desc": "Fiche de démonstration ajoutée par le serveur MCP."}
        res = await client.call_tool("add_project", {"project": bonne})
        print(json.dumps(res.structured_content, indent=2, ensure_ascii=False))

        titre("5. update_project sur la même fiche")
        retouche = {**bonne, "tags": ["Python", "MCP", "Pydantic"]}
        res = await client.call_tool("update_project", {"project": retouche})
        print("  " + res.structured_content["status"], "commit", res.structured_content["commit"])

        titre("5b. add_project avec un slug existant")
        res = await client.call_tool("add_project", {"project": {**fiche}})
        print("  erreur :", res.is_error, "→", res.content[0].text)

    titre("6. Ce que Tom relirait")
    git = lambda *a: subprocess.run(["git", "-C", str(sandbox), *a], capture_output=True, text=True).stdout
    print(git("log", "--oneline", "dev..agent/demo-agent"))
    print(git("diff", "--stat", "dev...agent/demo-agent"))
    print("  branche courante du dossier :", git("branch", "--show-current").strip())
    print("  fichiers modifiés dans le dossier :", git("status", "--porcelain").strip() or "aucun")
    print("  worktrees restants :", git("worktree", "list").count("\n"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    sandbox = Path(tempfile.mkdtemp(prefix="portfolio-sandbox-")) / "tom-ostermann"
    subprocess.run(["git", "clone", "-q", "--branch", "dev", str(REAL_PORTFOLIO), str(sandbox)], check=True)
    print(f"Clone jetable : {sandbox}")
    try:
        asyncio.run(scenario(sandbox))
    finally:
        if args.keep:
            print(f"\nClone gardé : {sandbox}")
        else:
            shutil.rmtree(sandbox.parent)


if __name__ == "__main__":
    main()
