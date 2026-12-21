---
name: architecture-auditor
user-invocable: false
description: Avalia organização de módulos, separação de responsabilidades, acoplamento, dependências circulares, violações de camadas, consistência de padrões e se a arquitetura é proporcional à complexidade real do projeto. Diagnóstico amplo; para o mapa detalhado em Clean Architecture use a skill clean-arch.
argument-hint: "[caminho ou módulo opcional]"
---

# Architecture Auditor

Alvo: $ARGUMENTS (se vazio, o projeto inteiro).

## Objetivo
Evitar que o projeto se torne difícil de manter, avaliando se a estrutura atual é coerente, consistente e **proporcional à complexidade real**. Não impõe um estilo (Clean, Hexagonal, MVC, camadas simples); avalia se o estilo escolhido é respeitado e se faz sentido.

## Quando usar
- Projeto crescendo, mudanças simples exigindo tocar muitos arquivos.
- Antes de uma refatoração estrutural.
- Na entrada de um projeto novo para entender seu estado.

## Quando NÃO usar
- Para achar bugs pontuais, problemas de desempenho ou segurança (use as skills específicas).
- Scripts pequenos de um ou dois arquivos.

## Pré-requisitos
- Código-fonte completo; README/CLAUDE.md/PENDENCIAS ajudam a entender a intenção.
- Ferramentas opcionais: Python `pydeps`, `import-linter`, `grimp`; Go `go list -deps`, `go mod graph`, `godepgraph`.

## Regras
1. Diagnóstico baseado nos **imports e chamadas reais**, não no nome das pastas.
2. Arquitetura simples para problema simples é qualidade, não defeito.
3. Toda recomendação estrutural deve indicar o problema concreto que resolve e o custo de migração.
4. Prefira mudanças incrementais; nunca proponha reescrever tudo.
Regras comuns (evidência, criticidade, alterações, banco, `ignore.yml`): `../sentinela/references/regras-comuns.md`.

## Metodologia

### Etapa 1: Contextualização
- Stack, tipo de sistema (API, agente/daemon, worker, CLI, monólito, serviço de um sistema distribuído), tamanho e expectativa de evolução.
- Estilo arquitetural pretendido (explícito na documentação ou inferido) e padrões repetidos.

### Etapa 2: Investigação
- Mapeie módulos/pacotes e a responsabilidade de cada um em uma frase. Se não couber em uma frase, há mistura de responsabilidades.
- Grafo de dependências:
  - Python: `pydeps app --show-cycles --noshow` ou `python -m grimp`; regras com `import-linter` (contratos de camadas).
  - Go: `go list -f '{{.ImportPath}}: {{join .Imports " "}}' ./...`; Go proíbe ciclos entre pacotes, então procure acoplamento via pacotes "common/utils" e interfaces mal posicionadas.
- Pontos de integração: onde ficam HTTP, banco, MQTT, filas, subprocessos, sistema de arquivos e como chegam à regra de negócio.
- Fluxos-chave: siga 2 ou 3 operações principais do ponto de entrada até a persistência/efeito e conte os módulos envolvidos.

### Etapa 3: Validação
- Confirme ciclos e violações com a ferramenta ou com `rg` nos imports.
- Verifique consistência: o mesmo tipo de problema é resolvido de formas diferentes em lugares diferentes?
- Avalie testabilidade: a regra de negócio pode ser testada sem banco/rede/broker?

### Etapas 4 e 5: Relatório e conclusão

## Checklist de análise
- [ ] Cada módulo tem responsabilidade clara e única.
- [ ] Regra de negócio fora de handlers HTTP, callbacks MQTT, modelos ORM e scripts de instalação.
- [ ] Domínio/regras não dependem de framework, ORM, cliente HTTP ou broker.
- [ ] Sem dependências circulares (Python) e sem pacotes "deus" (`utils`, `common`, `helpers` gigantes).
- [ ] Acoplamento: mudanças em um módulo não exigem mudanças em vários outros.
- [ ] Responsabilidades duplicadas (duas formas de carregar config, dois clientes HTTP, duas validações da mesma regra).
- [ ] Configuração centralizada e injetada, não lida espalhada via `os.environ`/`os.Getenv`.
- [ ] Integrações externas isoladas em adaptadores substituíveis em teste.
- [ ] Consistência de padrões: nomes, organização de pastas, tratamento de erro, logging.
- [ ] Ponto de entrada (`main`, `app factory`) faz a composição; o resto não instancia dependências globais.
- [ ] Proporcionalidade: número de camadas compatível com o tamanho e a complexidade do domínio.

## Exemplos práticos

**Responsabilidade misturada (Go):**
`mqtt/handler.go` valida payload, decifra URL, chama a API do VPS, inicia ffmpeg e atualiza estado. Uma mudança no ffmpeg exige mexer no handler MQTT. Proposta incremental: handler só traduz a mensagem e chama `cameras.Service.Register(ctx, cmd)`; o service orquestra `Crypto`, `VPSClient` e `Streamer` (interfaces pequenas definidas no pacote `cameras`).

**Ciclo (Python):** `models.py` importa `services.py` para um helper, e `services.py` importa `models.py`. Proposta: mover o helper para o módulo que de fato o usa ou para um módulo de domínio sem dependências.

**Arquitetura proporcional:** API CRUD pequena com `routers/`, `models/`, `schemas/` e `crud/` é adequada; adicionar `domain/`, `use_cases/`, `ports/`, `adapters/` só se houver regra de negócio relevante ou múltiplas integrações a isolar.

## Critérios de identificação
- **CRITICAL**: estrutura que impede corrigir/testar partes críticas ou que já causa bugs recorrentes.
- **HIGH**: ciclos, regra de negócio acoplada a infraestrutura em fluxos principais, módulos "deus".
- **MEDIUM**: inconsistência de padrões, configuração espalhada, duplicação de responsabilidades.
- **LOW**: organização de pastas e nomes.

## Critérios de aprovação
Sem ciclos; responsabilidades descritíveis em uma frase; regra de negócio testável sem infraestrutura real; padrões consistentes; complexidade arquitetural compatível com o problema.

## Formato do relatório
1. Mapa de módulos (tabela módulo → responsabilidade → depende de).
2. Diagrama Mermaid curto das dependências reais (opcional se o projeto for pequeno).
3. Achados: `[CRITICIDADE] | local | problema | evidência (imports/fluxo) | impacto na manutenção | proposta incremental | custo`.
4. Pontos fortes a preservar.
5. Conclusão: validado, não validado, riscos restantes.

## Evitando falsos positivos
- Ausência de camadas "Clean" não é defeito em projeto pequeno e estável.
- Acoplamento a um framework escolhido conscientemente (ex.: FastAPI) é aceitável fora do núcleo de regras.
- Duplicação entre módulos com evolução independente pode ser intencional.
- Confirme pelo grafo de imports, não pela impressão dos nomes de pastas.
