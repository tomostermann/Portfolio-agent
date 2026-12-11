"""Serveur MCP Portfolio : lire les fiches projet du site, et en PROPOSER de nouvelles.

Même principe que servers/docs_server.py d'Epitech-copilot : le client (Claude
desktop, l'agent admin, MCP Inspector...) demande la liste des outils puis les
appelle. Il ne sait rien de Pydantic, de git ni du JSON du site.

Deux familles d'outils :
- lecture (list_projects, get_project) : readOnlyHint, sans risque ;
- écriture (add_project, update_project) : la fiche est validée par le schéma
  Pydantic, puis commitée sur une branche `agent/<slug>` du portfolio. Le site
  (branche dev) ne change pas tant que Tom n'a pas relu et fusionné.

Transport stdio : jamais de print sur stdout, il transporte le protocole.

    uv run python servers/portfolio_server.py     # se lance, puis attend un client
"""

import sys
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from portfolio import Portfolio, Project
from portfolio.drafts import BASE_BRANCH, current, propose

server = MCPServer(
    name="portfolio",
    instructions=(
        "Fiches projet du portfolio de Tom. Utilise list_projects puis get_project "
        "pour lire. Pour ajouter ou modifier une fiche, envoie la fiche COMPLÈTE "
        "(lis d'abord la fiche existante avec get_project). Les écritures ne "
        "publient rien : elles créent une proposition sur une branche git que Tom relira."
    ),
)

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
# Écriture : pas de readOnlyHint, le client doit demander confirmation.
# destructiveHint=False : on n'efface rien, une proposition s'ajoute sur une branche.
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)


class Summary(BaseModel):
    """Ce qu'il faut pour repérer une fiche sans tout charger."""

    slug: str
    title: str
    date: str
    featured: bool
    desc: str


class ProposalResult(BaseModel):
    """Où trouver la proposition et comment la relire."""

    status: str
    branch: str
    commit: str
    review_command: str


def _errors(e: ValidationError) -> str:
    # Message court et précis : le LLM client s'en sert pour corriger sa fiche.
    return "; ".join(f"{'.'.join(map(str, err['loc'])) or 'fiche'} : {err['msg']}" for err in e.errors())


def _propose(slug: str, change, message: str) -> ProposalResult:
    try:
        p = propose(f"agent/{slug}", change, message)
    except ValidationError as e:
        raise ToolError(f"Fiche refusée par le schéma : {_errors(e)}") from e
    except (ValueError, RuntimeError) as e:
        raise ToolError(str(e)) from e
    return ProposalResult(
        status=f"Proposition commitée sur {p.branch}. Le site ({p.base}) n'a pas changé : Tom doit relire puis fusionner.",
        branch=p.branch,
        commit=p.commit,
        review_command=p.review,
    )


@server.tool(annotations=READ_ONLY)
def list_projects() -> list[Summary]:
    """Liste les projets affichés sur le portfolio (slug, titre, date, résumé)."""
    return [Summary(**p.model_dump(include=set(Summary.model_fields))) for p in current().projects]


@server.tool(annotations=READ_ONLY)
def get_project(
    slug: Annotated[str, Field(description="Identifiant de la fiche, ex. 'dr-cvrie' (voir list_projects).")],
) -> Project:
    """Renvoie la fiche complète d'un projet, au format exact du schéma."""
    project = current().get(slug)
    if project is None:
        known = ", ".join(p.slug for p in current().projects)
        raise ToolError(f"Projet inconnu : {slug}. Slugs disponibles : {known}")
    return project


@server.tool(annotations=WRITE)
def add_project(
    project: Annotated[Project, Field(description="La nouvelle fiche, complète et conforme au schéma.")],
) -> ProposalResult:
    """Propose une NOUVELLE fiche projet (commit sur la branche agent/<slug>, rien n'est publié).

    Refusé si le slug existe déjà : utiliser update_project dans ce cas.
    Une nouvelle fiche ne doit pas être featured (il n'y a qu'un projet phare).
    """

    def change(portfolio: Portfolio) -> Portfolio:
        if portfolio.get(project.slug):
            raise ValueError(f"le slug {project.slug} existe déjà : utilise update_project")
        portfolio.projects.insert(0, project)  # le plus récent en premier, comme sur le site
        return portfolio

    return _propose(project.slug, change, f"feat(content): ajoute le projet {project.slug}")


@server.tool(annotations=WRITE)
def update_project(
    project: Annotated[Project, Field(
        description="La fiche complète, modifiée. Son slug désigne la fiche à remplacer.")],
) -> ProposalResult:
    """Propose une nouvelle version d'une fiche EXISTANTE (commit sur agent/<slug>, rien n'est publié).

    La fiche envoyée remplace l'ancienne en entier : partir de get_project et ne
    changer que les champs voulus.
    """

    def change(portfolio: Portfolio) -> Portfolio:
        for i, p in enumerate(portfolio.projects):
            if p.slug == project.slug:
                portfolio.projects[i] = project
                return portfolio
        raise ValueError(f"le slug {project.slug} n'existe pas sur {BASE_BRANCH} : utilise add_project")

    return _propose(project.slug, change, f"feat(content): met à jour le projet {project.slug}")


if __name__ == "__main__":
    server.run()
