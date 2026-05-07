"""
Para cada repositório em repos.csv, coleta os PRs (MERGED + CLOSED) que:
  - Possuem pelo menos 1 revisão
  - Tiveram tempo de análise >= MIN_REVIEW_HOURS

Para cada PR, extrai as métricas:
  Tamanho    → changed_files, additions, deletions
  Tempo      → created_at → closed_at/merged_at (em horas)
  Descrição  → len(body) em caracteres
  Interações → participants_count, comments (issue + review)

"""

import os
import time
import requests
import pandas as pd
from datetime import datetime, timezone
from tqdm import tqdm
from config import HEADERS, MIN_REVIEW_HOURS, PER_PAGE, DATA_DIR, REPOS_CSV, PRS_CSV


# ---------------------------------------------------------------------------
# Helpers de API
# ---------------------------------------------------------------------------

def safe_get(url: str, params: dict = None) -> requests.Response | None:
    """GET com retry automático em caso de rate limit (403 / 429)."""
    while True:
        response = requests.get(url, headers=HEADERS, params=params or {})

        if response.status_code in (403, 429):
            reset = int(response.headers.get("X-RateLimit-Reset", time.time() + 60))
            wait = max(reset - int(time.time()), 5)
            print(f"\n  ⏳ Rate limit. Aguardando {wait}s...")
            time.sleep(wait)
            continue

        return response


def paginate(url: str, params: dict = None) -> list:
    """Percorre todas as páginas de um endpoint e retorna lista de itens."""
    items = []
    page = 1
    base_params = {**(params or {}), "per_page": PER_PAGE}

    while True:
        base_params["page"] = page
        resp = safe_get(url, base_params)

        if resp is None or resp.status_code != 200:
            break

        data = resp.json()
        if not data:
            break

        items.extend(data)
        page += 1

    return items


# ---------------------------------------------------------------------------
# Coleta de PRs de um repositório
# ---------------------------------------------------------------------------

def get_prs(owner: str, repo: str) -> list[dict]:
    """Retorna todos os PRs closed (merged + rejected) de um repositório."""
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
    return paginate(url, {"state": "closed"})


def parse_datetime(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))


def hours_between(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    return (end - start).total_seconds() / 3600


# ---------------------------------------------------------------------------
# Métricas de um PR individual (requer chamada extra à API)
# ---------------------------------------------------------------------------

def get_pr_details(owner: str, repo: str, pr_number: int) -> dict | None:
    """Busca os detalhes completos de um PR (inclui additions, deletions, changed_files)."""
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}"
    resp = safe_get(url)
    if resp and resp.status_code == 200:
        return resp.json()
    return None


def get_review_count(owner: str, repo: str, pr_number: int) -> int:
    """Retorna o número de reviews de um PR."""
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}/reviews"
    reviews = paginate(url)
    return len(reviews)


def get_participants(owner: str, repo: str, pr_number: int) -> int:
    """
    Conta participantes únicos: autor + revisores + comentaristas.
    Usa a timeline do PR para evitar múltiplas chamadas.
    """
    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{pr_number}/comments"
    comments = paginate(url)
    participants = set()
    for c in comments:
        if c.get("user"):
            participants.add(c["user"]["login"])
    return len(participants)


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------

def extract_metrics(owner: str, repo: str, pr: dict) -> dict | None:
    """
    A partir de um PR (listagem), busca detalhes e calcula todas as métricas.
    Retorna None se o PR não passa nos filtros da metodologia.
    """
    pr_number = pr["number"]

    # --- Tempo de análise ---
    created_at  = parse_datetime(pr.get("created_at"))
    closed_at   = parse_datetime(pr.get("closed_at"))
    merged_at   = parse_datetime(pr.get("merged_at"))
    end_time    = merged_at or closed_at
    analysis_hours = hours_between(created_at, end_time)

    if analysis_hours is None or analysis_hours < MIN_REVIEW_HOURS:
        return None   # Filtro: menos de 1 hora → provavelmente automatizado

    # --- Status ---
    status = "MERGED" if merged_at else "CLOSED"

    # --- Revisões ---
    review_count = get_review_count(owner, repo, pr_number)
    if review_count < 1:
        return None   # Filtro: sem revisão humana

    # --- Detalhes (tamanho) ---
    details = get_pr_details(owner, repo, pr_number)
    if details is None:
        return None

    changed_files = details.get("changed_files", 0)
    additions     = details.get("additions", 0)
    deletions     = details.get("deletions", 0)

    # --- Descrição ---
    body = pr.get("body") or ""
    description_length = len(body)

    # --- Interações ---
    comments_count = (
        (pr.get("comments") or 0) +          # comentários de issue
        (pr.get("review_comments") or 0)     # comentários de revisão inline
    )
    participants = get_participants(owner, repo, pr_number)

    return {
        "repo":                f"{owner}/{repo}",
        "pr_number":           pr_number,
        "status":              status,
        # Tamanho
        "changed_files":       changed_files,
        "additions":           additions,
        "deletions":           deletions,
        # Tempo
        "created_at":          created_at.isoformat() if created_at else None,
        "closed_at":           end_time.isoformat()   if end_time   else None,
        "analysis_hours":      round(analysis_hours, 2),
        # Descrição
        "description_length":  description_length,
        # Interações
        "participants":        participants,
        "comments":            comments_count,
        # Revisões
        "review_count":        review_count,
    }


def collect_prs_for_repo(owner: str, repo: str) -> list[dict]:
    """Coleta e filtra todos os PRs válidos de um repositório."""
    prs = get_prs(owner, repo)
    results = []

    for pr in prs:
        metrics = extract_metrics(owner, repo, pr)
        if metrics:
            results.append(metrics)
        time.sleep(0.3)  # evita burst no rate limit

    return results


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    if not os.path.exists(REPOS_CSV):
        print(f"❌ '{REPOS_CSV}' não encontrado. Execute collect_repos.py primeiro.")
        return

    os.makedirs(DATA_DIR, exist_ok=True)
    repos_df = pd.read_csv(REPOS_CSV)

    all_prs: list[dict] = []

    print(f"Coletando PRs de {len(repos_df)} repositórios...\n")

    for _, row in tqdm(repos_df.iterrows(), total=len(repos_df), desc="Repositórios"):
        owner, repo = row["owner"], row["name"]
        prs = collect_prs_for_repo(owner, repo)
        all_prs.extend(prs)
        print(f"  {owner}/{repo}: {len(prs)} PRs válidos coletados")

    df = pd.DataFrame(all_prs)
    df.to_csv(PRS_CSV, index=False)
    print(f"\n✅ {len(df)} PRs salvos em '{PRS_CSV}'")


if __name__ == "__main__":
    main()
