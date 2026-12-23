# Asia Music Intel (KR · JP · TH)

Plataforma de inteligência musical e econômica focada no mercado asiático (**Coreia do Sul, Japão e Tailândia**), combinando coleta de charts regionais, sinais de mídia (GDELT) e indicadores macroeconômicos (World Bank + câmbio) com **Machine Learning explicável (LightGBM + SHAP)** e design **Editorial Broadsheet**.

## Pilares do Projeto
1. **Normalização Cross-Market:** Charts do Japão (Billboard Japan / Apple RSS / Kworb JP), Coreia do Sul (Kworb KR / Apple RSS / Circle-Melon) e Tailândia (Kworb TH / Apple RSS) normalizados por país (*Z-score* e decaimento).
2. **Sistema Duplo de Níveis:**
   - **Nível do Artista (1 a 4):** *Radar Emergente → Tração Nacional → Expansão Regional → Mainstream/Exportação*.
   - **Nível do Analista (Scout Score):** Pontuação baseada em descobrir artistas no Nível 1 antes de subirem de patamar.
3. **Economia & Notícias no ML:** Cruzamento de séries temporais de charts com sentimento/volume de notícias (GDELT) e poder de compra/conectividade (World Bank + câmbio).

## Estrutura
```text
asia-music-intel/
├── data/
│   ├── raw/                 # Snapshots brutos em Parquet
│   └── processed/           # Features consolidadas e banco DuckDB local
├── src/
│   ├── collectors/          # Coletores (Charts, Economia, GDELT News)
│   ├── db/                  # Schema SQL (DuckDB / PostgreSQL)
│   ├── etl/                 # Normalização de entidades e carga
│   ├── ml/                  # Engenharia de features, LightGBM + SHAP
│   └── api/                 # Backend FastAPI
└── frontend/                # Painel Next.js (Editorial Broadsheet + visx)
```

## Setup Rápido (Python)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
