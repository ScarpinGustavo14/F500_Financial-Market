# F500_Financial-Market

Motor de **value betting** para ações e FIIs (B3), com expansão futura planejada
para bolsas europeias e norte-americanas.

A ideia é a mesma usada em apostas esportivas de valor: comparar o "preço" que o
mercado está cobrando por um ativo com uma estimativa de "valor justo" calculada
a partir dos fundamentos, e ranquear pelo desconto (edge) — ponderado pela
confiança dos dados disponíveis, análogo a apostar menos numa linha com pouca
informação.

## Como funciona

1. **Providers** (`src/f500/providers`) buscam cotações e fundamentos e os
   normalizam num formato comum (`AssetQuote`), independente da fonte:
   - `sample`: dados fictícios locais (`data/sample_assets.json`), para uso
     offline/demonstração — **não são cotações reais**.
   - `brapi`: API pública [brapi.dev](https://brapi.dev) (mercado B3). Aceita um
     token opcional via `BRAPI_TOKEN` (necessário para módulos de fundamentos
     mais completos e limites maiores de requisição).
2. **Valuation** (`src/f500/valuation`) estima o valor justo por método:
   - Ações: Número de Graham (`sqrt(22.5 × LPA × VPA)`) e método Bazin
     (`dividendos 12m ÷ yield-alvo`).
   - FIIs: valor patrimonial por cota (P/VP) e valor justo implícito pelo
     dividend yield (`dividendos 12m ÷ yield-alvo`).
3. **Scoring** (`src/f500/scoring.py`) combina as estimativas disponíveis num
   `edge` composto e numa `confidence` (cobertura de dados), gerando um score
   final usado para ranquear os ativos.
4. **Dashboard** (`src/f500/dashboard/app.py`) é uma interface Streamlit que
   busca cotações, roda o scoring e mostra o ranking com filtros.

## Rodando localmente

\`\`\`bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Dashboard
streamlit run src/f500/dashboard/app.py

# Testes
pip install pytest
pytest
\`\`\`

Para usar a fonte de dados ao vivo (`brapi`), copie `.env.example` para `.env`
e preencha `BRAPI_TOKEN` se tiver um (veja https://brapi.dev/dashboard).

## Limitações conhecidas

- O plano gratuito da brapi.dev só libera os módulos pagos
  (`defaultKeyStatistics`, usado para VPA/Graham, e `dividends`) para um
  pequeno conjunto de tickers de demonstração — validado em produção, apenas
  PETR4, VALE3, ITUB4 e MGLU3 retornam esses campos com um token free; os
  demais ativos (ações e FIIs) só trazem preço, LPA (quando disponível na
  raiz do JSON) e setor. `BrapiProvider` já degrada graciosamente nesse caso
  (mantém preço/setor em vez de descartar o ativo), mas o Número de Graham e
  o valor justo por dividendos (Bazin/DY) ficam indisponíveis para a maioria
  dos ativos sem um plano pago.
- O bucket "fund" da brapi.dev (usado para achar os "150 FIIs mais
  negociados") inclui não só FIIs imobiliários mas também ETFs de índice,
  renda fixa e cripto (ex: BOVA11, HASH11, GOLD11) — eles não têm setor
  "Fundos Imobiliários" e não fazem sentido nas fórmulas de P/VP/DY para FIIs.
  Vale revisitar o filtro em `providers/universe.py` se isso for um problema.
- O parsing do `BrapiProvider` foi validado contra respostas reais da API
  (preço, LPA, VPA, setor e proventos, com filtro correto por
  `paymentDate` dos últimos 12 meses).
- As fórmulas de valuation (Graham, Bazin, P/VP, DY) são heurísticas clássicas
  de value investing — não são recomendação de investimento, e não substituem
  análise fundamentalista completa.

## Próximos passos possíveis

- Providers para outros mercados (EUA, Europa) implementando a mesma interface
  `AssetProvider`.
- Backtesting histórico das estratégias de valuation.
- Alertas automáticos quando um ativo cruza um threshold de edge/score.