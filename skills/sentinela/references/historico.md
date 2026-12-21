# Histórico: `.sentinela/auditorias/`

Referência do formato salvo (para quem lê o histórico, a CI ou o `sarif.py`); o agente não precisa dela para auditar.

Ao fim de cada auditoria, o relatório é gerado pelo `relatorio.py montar` (nunca escrito à mão) em `.sentinela/auditorias/AAAA-MM-DD-HHMM.md`, começando por:
```yaml
---
data: 2026-11-12T10:40
modo: completo        # completo | diff
base: main            # só no modo diff
commit: abc1234       # git rev-parse --short HEAD
papeis: [backend, qa]  # áreas escolhidas (papeis.py)
nota_geral: 7.5
notas: {regressao: 8, bugs: 7, seguranca: 6, api: 7, testes: 5, performance: 8, observabilidade: 6, simplicidade: 8, arquitetura: 7, frontend: null, seo: null, ux: null, devops: null}
achados: {critical: 0, high: 2, medium: 5, low: 3, aceitos: 1, descartados: 4}
niveis: {arquitetura: 2, engenharia: 3, codigo: 5}
---
```
O mesmo comando grava `.sentinela/auditorias/AAAA-MM-DD-HHMM.achados.json` (lista de `{"id", "sev", "nivel", "arquivo", "linha", "mensagem"}` com os achados confirmados, entrada do `sarif.py`) e calcula a evolução contra o relatório anterior do mesmo modo (`Nota 6.5 → 7.5 (+1.0) · HIGH 4 → 2`, ids resolvidos e recorrentes; áreas diferentes: só as notas em comum). Id de achado: o do catálogo; fora do catálogo, `<área>-extra`. Nunca coloque valor de segredo na mensagem.
