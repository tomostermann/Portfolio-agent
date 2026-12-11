"""Client minimal de l'API REST GitHub, en bibliothèque standard (urllib), sans dépendance.

Quatre appels suffisent pour l'agent :
    GET /users/{user}/repos            -> la liste des repos, avec leurs topics
    GET /repos/{user}/{repo}           -> les infos d'un repo
    GET /repos/{user}/{repo}/readme    -> son README (en texte brut grâce à l'en-tête Accept)
    GET /repos/{user}/{repo}/languages -> octets de code par langage

Sans jeton, GitHub accepte 60 requêtes par heure et ne montre que les repos
publics. Avec un jeton dans la variable GITHUB_TOKEN (ex. `export
GITHUB_TOKEN=$(gh auth token)`), c'est 5 000 par heure, repos privés compris.
Le jeton n'est lu que dans l'environnement : il n'est jamais écrit dans le code.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

API = "https://api.github.com"
USER = os.environ.get("GITHUB_USER", "tomostermann")


class GitHubError(Exception):
    """Erreur prévue (repo introuvable, quota atteint...), avec un message lisible."""


@dataclass
class Response:
    status: int
    body: bytes


def _request(path: str, accept: str = "application/vnd.github+json") -> Response:
    headers = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "portfolio-agent"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(API + path, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return Response(r.status, r.read())
    except urllib.error.HTTPError as e:
        if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
            reset = int(e.headers.get("X-RateLimit-Reset", "0"))
            minutes = max(1, round((reset - time.time()) / 60))
            hint = "" if token else " Astuce : export GITHUB_TOKEN=$(gh auth token) pour passer à 5 000/h."
            raise GitHubError(f"Quota de l'API GitHub atteint, réessaie dans {minutes} min.{hint}") from e
        return Response(e.code, e.read())
    except urllib.error.URLError as e:
        raise GitHubError(f"GitHub injoignable : {e.reason}") from e


def _json(path: str):
    r = _request(path)
    if r.status != 200:
        raise GitHubError(f"GitHub a répondu {r.status} pour {path}")
    return json.loads(r.body)


def list_repos(user: str = USER) -> list[dict]:
    """Tous les repos de l'utilisateur (100 par page, on suit les pages)."""
    # Avec un jeton, /user/repos inclut les repos privés ; sans jeton, seulement les publics.
    base = "/user/repos?affiliation=owner&" if os.environ.get("GITHUB_TOKEN") else f"/users/{user}/repos?"
    repos, page = [], 1
    while True:
        batch = _json(f"{base}per_page=100&sort=pushed&page={page}")
        repos.extend(batch)
        if len(batch) < 100:
            return repos
        page += 1


def get_repo(name: str, user: str = USER) -> dict:
    quoted = urllib.parse.quote(name)
    r = _request(f"/repos/{user}/{quoted}")
    if r.status == 404:
        raise GitHubError(f"Repo introuvable : {user}/{name}")
    if r.status != 200:
        raise GitHubError(f"GitHub a répondu {r.status} pour le repo {name}")
    return json.loads(r.body)


def get_readme(name: str, user: str = USER) -> str | None:
    """Le README en texte brut, ou None si le repo n'en a pas."""
    r = _request(f"/repos/{user}/{urllib.parse.quote(name)}/readme", accept="application/vnd.github.raw")
    if r.status == 404:
        return None
    if r.status != 200:
        raise GitHubError(f"GitHub a répondu {r.status} pour le README de {name}")
    return r.body.decode("utf-8", errors="replace")


def get_languages(name: str, user: str = USER) -> dict[str, int]:
    """{langage: nombre d'octets de code}, ex. {'Python': 12000, 'HTML': 800}."""
    return _json(f"/repos/{user}/{urllib.parse.quote(name)}/languages")
