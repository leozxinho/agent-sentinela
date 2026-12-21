---
name: clean-arch
user-invocable: false
description: Analisa a arquitetura do projeto segundo Clean Architecture, desenha o diagrama atual e o ideal em Mermaid, aponta violações e, com --fix, refatora e simplifica o código.
argument-hint: "[caminho opcional] [--fix]"
---

# Clean Architecture + Simplify

Alvo: $ARGUMENTS (se vazio, analise o projeto inteiro a partir da raiz).

## 1. Mapear a estrutura
- Identifique linguagem, framework e a organização de pastas/módulos.
- Classifique cada módulo em uma camada:
  - **Entities / Domain**: regras de negócio puras, sem dependência de framework.
  - **Use Cases / Application**: orquestram o domínio, definem portas (interfaces).
  - **Interface Adapters**: controllers, presenters, gateways, repositórios.
  - **Frameworks & Drivers**: web, banco, ORM, filas, UI, libs externas.
- Leia os imports/dependências reais entre os módulos; não deduza só pelo nome das pastas.

## 2. Diagrama da arquitetura ATUAL
Gere um diagrama Mermaid (`flowchart TD`) com as camadas como subgraphs e as dependências reais como setas.
Destaque em vermelho (`classDef violacao stroke:#d33,stroke-width:3px`) toda seta que aponta de dentro para fora.

## 3. Violações encontradas
Liste em uma tabela: arquivo:linha | problema | camada violada | gravidade (alta/média/baixa).
Verifique principalmente:
- Regra de dependência quebrada (domínio ou casos de uso importando framework, ORM, HTTP, banco).
- Regra de negócio dentro de controllers, rotas, views ou repositórios.
- Casos de uso acoplados a implementações concretas em vez de interfaces (portas).
- Entidades anêmicas ou acopladas ao ORM.
- Dependências circulares entre módulos.
- Código duplicado, funções longas, complexidade desnecessária e abstrações inúteis (foco do /simplify).

## 4. Diagrama da arquitetura IDEAL
Gere um segundo diagrama Mermaid mostrando como o projeto deveria ficar: novas pastas/módulos, interfaces (portas) a criar e o sentido correto das dependências (sempre para dentro).
Proponha a estrutura de pastas alvo em um bloco de código.

## 5. Plano de refatoração
Liste os passos em ordem de menor risco e maior impacto, cada um pequeno o bastante para um commit.
Não proponha reescrever o projeto inteiro: priorize mudanças incrementais.

## 6. Aplicar (somente se $ARGUMENTS contiver --fix)
- Antes de editar, confirme que o git está limpo; se não estiver, avise e pare.
- Aplique os passos do plano um por vez.
- Junto com cada passo, faça a limpeza no estilo /simplify nos arquivos tocados: remova duplicação, simplifique funções, reaproveite código existente.
- Depois de cada passo, rode os testes, o lint e o type-check do projeto (veja o CLAUDE.md). Se algo quebrar, corrija ou desfaça aquele passo antes de seguir.
- Não mude comportamento externo: é refatoração, não feature.

## 7. Resumo final
- Nota de aderência à Clean Architecture antes e depois (0 a 10), com justificativa curta.
- O que foi aplicado e o que ficou pendente.
- Sugira rodar `/code-review` e `/verify` em seguida.
