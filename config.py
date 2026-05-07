import os
from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

# Coleta
TOP_REPOS = 200          # Número de repositórios mais populares a buscar
MIN_PRS   = 100          # Mínimo de PRs (MERGED + CLOSED) por repositório
MIN_REVIEW_HOURS = 1     # Tempo mínimo de análise do PR (em horas)

# Paginação
PER_PAGE  = 100          # Máximo permitido pela API do GitHub

# Paths de saída
DATA_DIR  = "data"
REPOS_CSV = f"{DATA_DIR}/repos.csv"
PRS_CSV   = f"{DATA_DIR}/prs.csv"
