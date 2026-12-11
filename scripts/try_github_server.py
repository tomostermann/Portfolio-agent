"""Observer le serveur MCP GitHub (lecture seule, aucun risque).

Joue le rôle du client : liste les outils, liste les repos, filtre par topic,
lit un repo, puis provoque deux erreurs prévues (repo inconnu, repo d'un autre compte).

Usage :
    uv run python scripts/try_github_server.py              # lit le repo Dr-CVRIE
    uv run python scripts/try_github_server.py Tardis       # un autre repo
    uv run python scripts/try_github_server.py --topic ai   # filtre sur un autre topic

Sans GITHUB_TOKEN : 60 requêtes/heure, repos publics seulement (ce script en fait ~6).
"""

import argparse
import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent


def titre(t: str) -> None:
    print(f"\n── {t} " + "─" * (60 - len(t)))


async def main(args) -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "servers" / "github_server.py")])
    async with Client(params) as client:
        titre("1. Outils exposés")
        for t in (await client.list_tools()).tools:
            a = t.annotations
            print(f"  {t.name:<11} lecture={a.read_only_hint}  internet={a.open_world_hint}")

        titre("2. list_repos()")
        res = await client.call_tool("list_repos", {})
        if res.is_error:
            print("  erreur :", res.content[0].text)
            return
        for r in res.structured_content["result"]:
            topics = ", ".join(r["topics"]) or "aucun topic"
            print(f"  {r['name']:<18} {r['pushed_at'][:10]}  {r['language'] or '-':<17} [{topics}]")

        titre(f"3. list_repos(topic='{args.topic}')")
        res = await client.call_tool("list_repos", {"topic": args.topic})
        names = [r["name"] for r in res.structured_content["result"]]
        print("  " + (", ".join(names) or f"aucun repo avec le topic « {args.topic} »"))

        titre(f"4. get_repo('{args.repo}')")
        res = await client.call_tool("get_repo", {"name": args.repo})
        if res.is_error:
            print("  erreur :", res.content[0].text)
        else:
            d = res.structured_content
            print(f"  description : {d['description']}")
            print(f"  topics      : {', '.join(d['topics'])}")
            print(f"  langages    : {d['languages']}")
            readme = d["readme"] or ""
            print(f"  README      : {len(readme)} caractères (tronqué : {d['readme_truncated']})")
            print("    " + readme[:300].replace("\n", "\n    "))

        titre("5. Erreurs prévues")
        for name in ["repo-qui-nexiste-pas", "torvalds/linux"]:
            res = await client.call_tool("get_repo", {"name": name})
            print(f"  get_repo('{name}') → {res.content[0].text}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", nargs="?", default="Dr-CVRIE")
    ap.add_argument("--topic", default="portfolio")
    asyncio.run(main(ap.parse_args()))
