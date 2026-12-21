---
name: modelagem-ameacas
user-invocable: false
description: Modelagem de ameaças STRIDE no desenho, antes do código - diagrama de fluxo de dados com fronteiras de confiança, ameaças por elemento (falsificação de identidade, adulteração, repúdio, vazamento de informação, negação de serviço, elevação de privilégio), risco, mitigações que viram requisitos e critérios de aceite, e risco residual. Use na etapa de contrato do --dev, em features com autenticação, dados sensíveis, pagamentos, uploads, integrações externas ou multi-tenant, e na auditoria da área Arquiteto quando não há modelo de ameaças.
argument-hint: "[feature, serviço ou fluxo]"
---

# Modelagem de ameaças (STRIDE)

Escopo: $ARGUMENTS. Segurança por design: decide **onde** os controles ficam, antes de existir código para auditar. Escopos menores dão resultados mais acionáveis: uma feature ou um fluxo, não o sistema inteiro.

## Proporcionalidade
Script local de um usuário, sem rede e sem dados de terceiros: registre "modelo de ameaças não aplicável" com o motivo. Ferramenta interna: só os elementos que cruzam fronteira.

## Passos
1. **Escopo e forma de implantação**: quem acessa (usuários, outros serviços), um ou vários tenants, dados sensíveis (pessoais, financeiros, saúde, credenciais), exposto na internet ou não.
2. **Diagrama de fluxo de dados** (mermaid): entidades externas, processos, armazenamentos, fluxos, e as **fronteiras de confiança** (internet → API, API → banco, serviço → terceiro, navegador → servidor).
3. **STRIDE por elemento que cruza fronteira**:

| Categoria | Pergunta | Propriedade | Exemplo |
|---|---|---|---|
| **S** Falsificação | Alguém consegue se passar por outro usuário ou serviço? | Autenticação | JWT de outro usuário aceito; webhook sem assinatura |
| **T** Adulteração | Dá para alterar dados em trânsito ou em repouso? | Integridade | Campo `preco` vindo do cliente; mass assignment |
| **R** Repúdio | Alguém pode negar uma ação sem que dê para provar? | Não repúdio | Transação sem trilha de auditoria |
| **I** Vazamento | Dado sensível chega a quem não deveria? | Confidencialidade | Stack trace na resposta; IDOR; log com token |
| **D** Negação de serviço | Dá para derrubar ou esgotar o serviço? | Disponibilidade | Listagem sem limite; upload sem tamanho máximo; regex com backtracking |
| **E** Elevação de privilégio | Usuário comum consegue fazer algo de administrador ou de outro tenant? | Autorização | Papel checado só na interface |

4. **Risco** de cada ameaça: probabilidade × impacto (alto, médio, baixo), com o motivo.
5. **Mitigação** concreta e **onde** ela fica (gateway, middleware central, caso de uso, banco). Prefira controles centrais a checagens espalhadas (autorização central, isolamento de tenant numa camada, validação na borda). Toda mitigação de risco alto vira requisito (`R`) ou critério de aceite (`CA`) no `spec.md`.
6. **Risco residual** e aceites: ameaça alta sem mitigação só com decisão do usuário, registrada no `spec.md` em "Decisões" (e como ADR se for estrutural: skill `registrar-decisao`).

## Artefato
`.sentinela/<slug>/ameacas.md` no `--dev` (na auditoria, a seção vai para o relatório):
```markdown
# Modelo de ameaças: <escopo>
## Escopo e implantação
## Diagrama de fluxo de dados
## Ameaças
| # | Elemento | STRIDE | Ameaça | Risco | Mitigação (onde) | Requisito/CA |
## Risco residual e aceites
```

## Gate (no --dev)
`python3 $S/check-ameacas.py .sentinela/<slug>` com saída 0 (toda ameaça de risco alto tem mitigação ligada a um `R`/`CA` existente ou aceite registrado; o diagrama mostra as fronteiras; STRIDE e risco válidos); o artefato passa pela skill `revisor-independente` junto com o contrato.

## Regras
- Ameaça sem cenário concreto não entra. Nada de lista genérica copiada.
- Não acesse banco nem ambiente real; é análise de desenho.
