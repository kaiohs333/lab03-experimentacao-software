"""
Busca os TOP_REPOS repositórios mais populares do GitHub e filtra
aqueles que possuem pelo menos MIN_PRS pull requests (MERGED + CLOSED).
"""

import os
import time
import requests
import pandas as pd
from tqdm import tqdm
from config import HEADERS, TOP_REPOS, MIN_PRS, PER_PAGE, DATA_DIR, REPOS_CSV


def get_popular_repos(total: int = TOP_REPOS) -> list[dict]:
    """Retorna os `total` repositórios mais populares do GitHub por nº de stars."""
    repos = []
    page = 1

    print(f"[1/2] Buscando os {total} repositórios mais populares...")

    while len(repos) < total:
        url = "https://api.github.com/search/repositories"
        params = {
            "q": "stars:>1",
            "sort": "stars",
            "order": "desc",
            "per_page": PER_PAGE,
            "page": page,
        }
        response = requests.get(url, headers=HEADERS, params=params)

        if response.status_code == 403:
            reset = int(response.headers.get("X-RateLimit-Reset", time.time() + 60))
            wait = max(reset - int(time.time()), 1)
            print(f"  Rate limit atingido. Aguardando {wait}s...")
            time.sleep(wait)
            continue

        response.raise_for_status()
        items = response.json().get("items", [])

        if not items:
            break

        for repo in items:
            repos.append({
                "full_name":        repo["full_name"],
                "owner":            repo["owner"]["login"],
                "name":             repo["name"],
                "stars":            repo["stargazers_count"],
                "forks":            repo["forks_count"],
                "language":         repo.get("language"),
                "created_at":       repo["created_at"],
                "default_branch":   repo["default_branch"],
            })

        page += 1

    return repos[:total]


def count_prs(owner: str, repo: str) -> int:
    """Conta o total de PRs MERGED + CLOSED de um repositório."""
    total = 0
    for state in ("closed",):          # closed já engloba merged + rejected
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
        params = {"state": state, "per_page": 1, "page": 1}
        response = requests.get(url, headers=HEADERS, params=params)

        if response.status_code == 403:
            reset = int(response.headers.get("X-RateLimit-Reset", time.time() + 60))
            wait = max(reset - int(time.time()), 1)
            time.sleep(wait)
            response = requests.get(url, headers=HEADERS, params=params)

        if response.status_code != 200:
            return 0

        # Extrai o número total da header Link, se existir
        link_header = response.headers.get("Link", "")
        if 'rel="last"' in link_header:
            import re
            match = re.search(r'page=(\d+)>; rel="last"', link_header)
            if match:
                total += int(match.group(1))
        else:
            # Só uma página — conta os itens retornados
            total += len(response.json())

    return total


def filter_repos_by_pr_count(repos: list[dict], min_prs: int = MIN_PRS) -> pd.DataFrame:
    """Filtra repositórios com pelo menos `min_prs` PRs e retorna um DataFrame."""
    print(f"\n[2/2] Verificando contagem de PRs (mínimo: {min_prs})...")
    valid = []

    for repo in tqdm(repos, desc="Repositórios verificados"):
        pr_count = count_prs(repo["owner"], repo["name"])
        repo["pr_count"] = pr_count
        if pr_count >= min_prs:
            valid.append(repo)
        time.sleep(0.5)   # respeita o rate limit

    return pd.DataFrame(valid)


def main():
    os.makedirs(DATA_DIR, exist_ok=True)

    repos = get_popular_repos(TOP_REPOS)
    df = filter_repos_by_pr_count(repos, MIN_PRS)

    df.to_csv(REPOS_CSV, index=False)
    print(f"\n✅ {len(df)} repositórios salvos em '{REPOS_CSV}'")


if __name__ == "__main__":
    main()
