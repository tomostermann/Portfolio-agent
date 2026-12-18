"""Schéma d'une fiche projet du portfolio.

C'est le « contrat » entre l'agent et le site : tout ce qui sera écrit dans
content/projects.json passe d'abord par ces modèles. Si l'agent (un LLM) produit
une fiche mal formée, Pydantic la refuse avec un message précis, avant que le
fichier soit touché.

Les noms de champs reprennent ceux du JS du portfolio (title, desc, tags,
details...) pour que le site puisse lire le JSON sans conversion.
"""

import re
import unicodedata
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

# Texte non vide, espaces de début/fin retirés.
Text = Annotated[str, Field(min_length=1)]
# Une liste de textes non vide (au moins un élément).
TextList = Annotated[list[Text], Field(min_length=1)]


class Strict(BaseModel):
    # extra="forbid" : un champ inconnu (faute de frappe, champ inventé par le LLM)
    # est une erreur, pas un champ ignoré en silence.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Metric(Strict):
    """Un chiffre clé affiché sous le projet phare (ex. « 0.98 » / « Score F2 »)."""

    value: Text
    label: Text


class ProjectDetails(Strict):
    """Contenu de la fenêtre qui s'ouvre au clic sur un projet."""

    description: Text = Field(description="Ce qu'est le projet, en une ou deux phrases.")
    context: Text = Field(description="Cadre du projet : scolaire/perso, équipe, objectif, rôle de Tom.")
    features: TextList = Field(description="Fonctionnalités ou étapes clés, une par ligne.")
    stack: dict[Text, TextList] = Field(
        min_length=1,
        description="Technologies regroupées par catégorie, ex. {'Data': ['Python', 'Pandas']}.",
    )


class ProjectTranslation(Strict):
    """Les textes d'une fiche dans une autre langue (aujourd'hui : l'anglais).

    Seuls les textes changent : slug, titre, date, lien, tags restent ceux de la fiche.
    """

    desc: Text
    pitch: Text | None = None
    metrics: list[Metric] = Field(default_factory=list)
    details: ProjectDetails


class Project(Strict):
    """Une fiche projet du portfolio."""

    slug: Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")] = Field(
        description="Identifiant stable, en minuscules avec tirets (ex. 'dr-cvrie'). Sert aux outils MCP get/update."
    )
    title: Text = Field(description="Nom affiché, en majuscules sur le site (ex. 'DR CVRIE').")
    github: HttpUrl | None = Field(default=None, description="URL du repo GitHub, absente si le repo est privé.")
    date: Annotated[str, Field(pattern=r"^(0[1-9]|1[0-2])/\d{4}$")] = Field(
        description="Mois de fin du projet, au format MM/AAAA."
    )
    featured: bool = Field(default=False, description="Projet phare, mis en avant en haut de la section.")
    pitch: Text | None = Field(default=None, description="Accroche longue, obligatoire pour le projet phare.")
    metrics: list[Metric] = Field(default_factory=list, description="Chiffres clés, obligatoires pour le projet phare.")
    desc: Text = Field(description="Résumé d'une phrase affiché sur la carte du projet.")
    tags: TextList = Field(description="Technos principales ; le site affiche les 3 premières (5 pour le phare).")
    details: ProjectDetails
    en: ProjectTranslation | None = Field(
        default=None, description="Version anglaise des textes. Absente : le site anglais affiche le français."
    )

    @field_validator("github")
    @classmethod
    def github_only(cls, url: HttpUrl | None) -> HttpUrl | None:
        if url is not None and url.host != "github.com":
            raise ValueError("l'URL doit pointer vers github.com")
        return url

    @model_validator(mode="after")
    def featured_needs_pitch(self) -> "Project":
        # Le JS du site lit featured.pitch et featured.metrics sans vérifier :
        # un projet phare sans eux casserait l'affichage.
        if self.featured and (not self.pitch or not self.metrics):
            raise ValueError("un projet phare (featured) doit avoir un pitch et au moins une métrique")
        if self.featured and self.en and (not self.en.pitch or len(self.en.metrics) != len(self.metrics)):
            raise ValueError("la version anglaise d'un projet phare doit avoir un pitch et autant de métriques")
        return self


class Portfolio(Strict):
    """Le fichier content/projects.json en entier."""

    projects: list[Project]

    @model_validator(mode="after")
    def check_collection(self) -> "Portfolio":
        slugs = [p.slug for p in self.projects]
        doublons = sorted({s for s in slugs if slugs.count(s) > 1})
        if doublons:
            raise ValueError(f"slugs en double : {', '.join(doublons)}")
        # Le site fait PROJECTS.find(p => p.featured) puis lit featured.date :
        # il faut exactement un projet phare.
        phares = [p.slug for p in self.projects if p.featured]
        if len(phares) != 1:
            raise ValueError(f"il faut exactement un projet phare, trouvé {len(phares)} : {phares}")
        return self

    def get(self, slug: str) -> Project | None:
        return next((p for p in self.projects if p.slug == slug), None)


def slugify(title: str) -> str:
    """'JOB AGGREGATOR' -> 'job-aggregator'. Les accents sont retirés."""
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")
