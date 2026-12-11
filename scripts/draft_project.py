"""Observer la rédaction d'une fiche (GitHub + RAG + LLM), sans rien écrire.

Affiche ce que le modèle a reçu (sources), la fiche produite, et, si le repo est
déjà sur le site, la fiche actuelle à côté pour comparer.

Usage (app Ollama ouverte) :
    uv run python scripts/draft_project.py Dr-CVRIE
    uv run python scripts/draft_project.py Tardis --prompt   # affiche aussi le prompt envoyé
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from portfolio import load_projects  # noqa: E402
from portfolio.writer import build_prompt, draft_project  # noqa: E402


def titre(t: str) -> None:
    print(f"\n── {t} " + "─" * (60 - len(t)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--prompt", action="store_true")
    args = ap.parse_args()

    start = time.time()
    result = draft_project(args.repo, load_projects(), progress=lambda m: print("  " + m))
    ctx = result.context

    titre("Sources données au modèle")
    print(f"  README : {len(ctx.readme or '')} caractères · langages : {ctx.languages}")
    for h in ctx.passages:
        page = f" p.{h.metadata['page']}" if h.metadata.get("page") else ""
        print(f"  {h.score:.2f}  {h.metadata['path']}{page}")

    if args.prompt:
        titre("Prompt envoyé")
        print(build_prompt(ctx, None))

    titre(f"Brouillon ({result.attempts} essai(s), {time.time() - start:.0f} s)")
    print(json.dumps(result.project.model_dump(mode="json", exclude_none=True), indent=2, ensure_ascii=False))

    if result.unverified:
        print(f"\n  ⚠ chiffres introuvables dans les sources, à vérifier : {', '.join(result.unverified)}")

    if result.existing:
        titre(f"Déjà sur le site : « {result.existing.slug} » (l'agent ne la recréera pas)")
        e = result.existing
        print(f"  desc actuelle : {e.desc}")
        print(f"  desc rédigée  : {result.project.desc}")
        print(f"  tags actuels  : {', '.join(e.tags)}")
        print(f"  tags rédigés  : {', '.join(result.project.tags)}")


if __name__ == "__main__":
    main()
