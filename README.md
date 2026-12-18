# Portfolio-agent

Agent qui rédige les fiches projet du portfolio à partir de GitHub et du RAG d'[Epitech-copilot](https://github.com/tomostermann/Epitech-copilot), et les propose via un serveur MCP (idée 3).

Pour comprendre le fonctionnement (RAG, MCP, agent, technologies) : [docs/comment-ca-marche.md](docs/comment-ca-marche.md), avec le schéma [docs/architecture.svg](docs/architecture.svg).

```bash
uv sync
uv run python scripts/check_schema.py          # le schéma refuse les fiches mal formées
uv run python scripts/try_portfolio_server.py  # scénario MCP complet sur une copie du portfolio
uv run python scripts/try_github_server.py     # lit mes repos GitHub (lecture seule)
uv run python scripts/draft_project.py Tardis  # rédige un brouillon de fiche (Ollama ouvert)
```
