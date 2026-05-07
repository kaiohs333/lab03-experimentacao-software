# Lab03 — Code Review Analysis

Análise de atividade de code review em repositórios populares do GitHub.

## Estrutura

```
lab03/
├── config.py           # Configurações globais (token, limites, paths)
├── collect_repos.py    # Sprint 01 — coleta dos 200 repositórios
├── collect_prs.py      # Sprint 01 — coleta e filtragem dos PRs + métricas
├── data/
│   ├── repos.csv       # Lista dos repositórios selecionados
│   └── prs.csv         # Dataset final dos PRs com métricas
├── .env                # Variáveis de ambiente (NÃO versionar)
├── .env.example        # Exemplo de .env
└── requirements.txt
```

## Setup

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Edite .env e insira seu GitHub PAT
```

## Execução

### Sprint 01 — Passo 1: Coletar repositórios
```bash
python collect_repos.py
```
Gera `data/repos.csv` com os 200 repositórios mais populares que possuem ≥ 100 PRs.

### Sprint 01 — Passo 2: Coletar PRs e métricas
```bash
python collect_prs.py
```
Gera `data/prs.csv` com todos os PRs que passam pelos filtros da metodologia.

## Filtros aplicados na coleta

| Critério | Valor |
|---|---|
| Status do PR | `MERGED` ou `CLOSED` |
| Mínimo de revisões | ≥ 1 |
| Tempo mínimo de análise | ≥ 1 hora |

## Métricas coletadas

| Dimensão | Coluna(s) |
|---|---|
| Tamanho | `changed_files`, `additions`, `deletions` |
| Tempo | `analysis_hours` |
| Descrição | `description_length` |
| Interações | `participants`, `comments` |
| Resultado | `status` (MERGED/CLOSED), `review_count` |
