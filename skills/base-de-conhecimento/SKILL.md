---
name: base-de-conhecimento
user-invocable: false
description: Base de conhecimento persistente do repositório em .sentinela/codekb/ - inventário determinístico (stack, estrutura, dependências entre módulos, rotas, entradas) gerado por script e uma visão de arquitetura escrita uma vez e atualizada só no que mudou, com detecção de deriva arquitetural (dependências novas entre módulos) entre execuções. Use na etapa 0 da auditoria e no diagnóstico do --dev para não reexplorar o projeto do zero, ou quando pedirem para documentar a arquitetura atual de um projeto existente.
argument-hint: "[gerar | atualizar | status]"
---

# Base de conhecimento do repositório

Pedido: $ARGUMENTS. Engenharia reversa feita uma vez e guardada: as próximas execuções leem a base em vez de explorar o projeto inteiro, e a comparação com ela mostra como a arquitetura mudou. Scripts em `../sentinela/scripts/` (`$S`).

## Arquivos (`.sentinela/codekb/`)
- `inventario.md` e `meta.json`: **do script** (`python3 $S/codekb.py gerar`). Não edite à mão.
- `arquitetura.md`: **sua**, escrita a partir do inventário e da leitura do código. Começa com `Base: <commit curto> <data>`.

## Fluxo
1. `python3 $S/codekb.py status`:
   - **ATUAL**: leia `arquitetura.md` e `inventario.md` e use-os como contexto. Não reexplore.
   - **DESATUALIZADA**: rode `codekb.py gerar`; atualize em `arquitetura.md` **só** as seções dos módulos mudados. Cada dependência nova entre módulos ("DERIVA") é candidata a achado de arquitetura: confira se respeita as camadas (`check-imports.sh`) e as decisões registradas (ADRs).
   - **AUSENTE**: rode `codekb.py gerar` e escreva `arquitetura.md` (abaixo).
2. Em projeto grande, leia a fundo só o que é necessário; registre em "Escopo da análise" o que foi lido a fundo e o que foi só listado.

## Conteúdo do `arquitetura.md`
```markdown
# Arquitetura: <projeto>
Base: <commit> <data>
## Visão de negócio        domínio, para que serve, usuários, funcionalidades principais (3 a 6 linhas)
## Componentes             um por módulo do inventário: responsabilidade, dono do quê, dependências
## Diagrama                mermaid de componentes e fluxos principais (requisição típica de ponta a ponta)
## Contratos               APIs expostas (contrato versionado ou gerado), eventos, integrações externas
## Dados                   armazenamentos, quem escreve em cada um, consistência entre eles
## Decisões e padrões      camadas, padrões usados, ADRs existentes (adr.py lista)
## Riscos estruturais      acoplamentos, pontos únicos de falha, dívidas conhecidas (com evidência)
## Escopo da análise       lido a fundo | só listado
```
Toda afirmação com evidência (`arquivo`, `arquivo:linha`) ou marcada `[suposição]`.

## Regras de arquitetura
Se existir `.sentinela/arquitetura.yml`, rode `python3 $S/codekb.py regras`: cada VIOLAÇÃO é achado de arquitetura (HIGH; cite a regra e o ADR). Ciclo entre módulos reprova mesmo sem o arquivo. Sem o arquivo e com camadas claras, mostre ao usuário o rascunho de `python3 $S/codekb.py propor-regras` (dependências suspeitas ficam de fora, comentadas) e grave com `--gravar` só com o "sim" dele.

## Sinais estruturais
`python3 $S/codekb.py metricas`: por módulo, quem depende dele (Ca), de quem ele depende (Ce) e a instabilidade Ce/(Ca+Ce); módulos órfãos (ninguém importa e não são ponto de entrada: provável código morto) e sem teste; e a comparação com a base anterior (`historico.jsonl`). Módulo muito usado (Ca alto) e instável (instabilidade alta) é frágil: qualquer mudança nele propaga. Use os números como evidência dos achados de arquitetura, não como achado por si.

## Regras
- A base é contexto, não verdade: se o código contradiz a base, o código vence e a base é corrigida.
- Não registre segredos, dados pessoais nem conteúdo de `.env`.
- Versionar `.sentinela/codekb/` é opcional (útil para o time ver a evolução da arquitetura em PR).
- Nunca acesse banco para descobrir o modelo de dados: leia models, migrações e schemas.
