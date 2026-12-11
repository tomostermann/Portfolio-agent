"""Propositions de l'agent : chaque écriture devient un commit sur une branche à part du portfolio.

Pourquoi une branche ? C'est le « human-in-the-loop » : l'agent ne touche jamais
directement au site. Il propose, Tom relit le diff, puis fusionne (ou jette la branche).

Pourquoi un « git worktree » ? Un worktree est un deuxième dossier de travail
branché sur le MÊME dépôt git. L'agent y bascule sur sa branche, écrit et commite,
puis supprime ce dossier. Le dossier du portfolio où Tom travaille ne change donc
jamais de branche ni de fichiers pendant ce temps : seul l'historique git gagne
une branche `agent/<slug>`.
"""

import os
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from portfolio.schema import Portfolio
from portfolio.store import PORTFOLIO_DIR, load_projects, save_projects

# Branche du portfolio sur laquelle partent les propositions.
BASE_BRANCH = os.environ.get("PORTFOLIO_BASE_BRANCH", "dev")
RELATIVE_CONTENT = Path("content") / "projects.json"


@dataclass
class Proposal:
    branch: str
    commit: str
    base: str
    review: str  # commande à lancer pour relire le diff


def _git(*args: str, cwd: Path) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} : {done.stderr.strip()}")
    return done.stdout.strip()


def _branch_exists(branch: str, repo: Path) -> bool:
    return subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=repo, capture_output=True
    ).returncode == 0


def load_from_branch(branch: str, repo: Path = PORTFOLIO_DIR) -> Portfolio:
    """Lit projects.json tel qu'il est sur une branche, sans la checkout."""
    raw = _git("show", f"{branch}:{RELATIVE_CONTENT.as_posix()}", cwd=repo)
    return Portfolio.model_validate_json(raw)


def propose(
    branch: str,
    change: Callable[[Portfolio], Portfolio],
    message: str,
    repo: Path = PORTFOLIO_DIR,
) -> Proposal:
    """Applique `change` au portfolio de la branche, valide, commite sur `branch`.

    Si la branche existe déjà (Tom n'a pas encore relu la proposition précédente),
    on repart d'elle : les retouches s'empilent au lieu de s'écraser.
    Rien n'est commité si la validation échoue.
    """
    start = branch if _branch_exists(branch, repo) else BASE_BRANCH
    # Le portfolio validé AVANT de créer quoi que ce soit : une erreur de schéma
    # ne laisse ni branche ni dossier derrière elle.
    before = load_from_branch(start, repo)
    updated = change(before.model_copy(deep=True))
    updated = Portfolio.model_validate(updated.model_dump())
    if updated == before:
        raise ValueError("aucun changement par rapport à la version actuelle de la fiche")

    _git("worktree", "prune", cwd=repo)  # nettoie un worktree laissé par un plantage
    workdir = Path(tempfile.mkdtemp(prefix="portfolio-agent-"))
    if start == branch:
        _git("worktree", "add", str(workdir), branch, cwd=repo)
    else:
        _git("worktree", "add", "-b", branch, str(workdir), BASE_BRANCH, cwd=repo)
    try:
        save_projects(updated, workdir / RELATIVE_CONTENT)
        _git("add", RELATIVE_CONTENT.as_posix(), cwd=workdir)
        _git("commit", "-m", message, cwd=workdir)
        commit = _git("rev-parse", "--short", "HEAD", cwd=workdir)
    finally:
        _git("worktree", "remove", "--force", str(workdir), cwd=repo)
    return Proposal(
        branch=branch,
        commit=commit,
        base=BASE_BRANCH,
        review=f"git -C {repo} diff {BASE_BRANCH}...{branch}",
    )


def current() -> Portfolio:
    """Le portfolio tel que le site l'affiche (dossier de travail de Tom)."""
    return load_projects()
