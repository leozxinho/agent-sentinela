---
name: revisor-independente
user-invocable: false
description: Revisão independente de artefatos de arquitetura e engenharia (spec, contrato OpenAPI, modelo de ameaças, modelagem de domínio e portas, desenho de infraestrutura, propostas de arquitetura) por um revisor que não os produziu e não vê o raciocínio de quem produziu. Ciclo apontar, corrigir e revisar de novo até 3 rodadas, com veredito PRONTO ou NÃO PRONTO e artefatos congelados depois da revisão. Use nos gates do --dev (etapas 3 e 4; 2 e 4 no perfil infra; 4 no security-patch) e antes de apresentar propostas de arquitetura.
argument-hint: "<artefato> [...] [--etapa N] [--slug <feature>]"
---

# Revisor independente

Artefatos: $ARGUMENTS

Quem escreveu um artefato não enxerga as próprias lacunas. A revisão é feita por **outro agente**, em contexto limpo, que recebe só os artefatos e os insumos declarados (spec, contrato, diagnóstico), **nunca** o raciocínio, o rascunho ou a conversa de quem produziu. "PRONTO" significa: dá para implementar sem adivinhar. Não é "perfeito".

## Como rodar
1. **Despache um subagente** (ferramenta Agent, tipo de uso geral; no Kiro, um subagente se disponível) com o prompt abaixo, passando caminhos, não conteúdo colado. Sem subagente disponível: faça a revisão você mesmo **relendo só os arquivos**, e registre no resumo "revisão não independente" (aparece na trilha).
2. Receba o veredito. **NÃO PRONTO**: corrija só o que foi apontado (como autor), rode o gate da etapa de novo e revise de novo. Uma frase ao usuário por rodada: "Vieram pontos procedentes; vou ajustar <o quê> e revisar de novo."
3. Registre cada rodada: `python3 $S/estado.py revisar <slug> pronto|nao-pronto "<resumo>" <artefatos...>` (no `--dev`). Depois de 3 rodadas NÃO PRONTO, o script registra **pendências**: mostre-as ao usuário no pedido de aprovação, para ele julgar se importam.
4. **Depois de PRONTO, não edite os artefatos** (um hook bloqueia): sugestões tardias vão para o pedido de aprovação, não para o arquivo. Se o usuário pedir mudanças: `estado.py descongelar <slug> "<pedido>"`, ajuste, gate, revisão de novo.

## Prompt do revisor (copie e preencha)
```
Você é o revisor de arquitetura. Não produziu estes artefatos e não tem acesso ao raciocínio de quem produziu.
Julgue com olhos novos. Leia só: <artefatos> e os insumos: <spec.md, openapi.yaml, estado.md (diagnóstico)>.
Escopo: estes artefatos e os contratos que eles citam; não revise o projeto inteiro.
Use o checklist "<tipo de artefato>" abaixo. Para cada problema: arquivo e trecho, o problema, por que impede a
implementação ou cria risco, e a correção mínima. Não reescreva os artefatos.
Responda com: VEREDITO: PRONTO | NÃO PRONTO, depois a lista numerada de apontamentos (bloqueantes primeiro),
depois "Observações não bloqueantes" (no máximo 3).
<checklist>
```

## Checklists por tipo de artefato
**Spec (`spec.md`)**: todo requisito tem critério de aceite verificável; regras de negócio completas (gatilho, lógica, o que acontece na violação); casos de canto da `../sentinela/references/casos-de-canto.md` decididos (requisito, suposição com motivo ou fora de escopo); requisitos não funcionais com número e forma de verificar; nada no spec que ninguém pediu; contradições entre requisitos.

**Contrato (`openapi.yaml`)**: cada operação cita o requisito que a justifica (`x-requisitos`); erros cobertos além do caminho feliz (400/401/403/404/409/422) com formato padrão; schemas de request e response separados, sem modelo de persistência vazando; paginação e limites; idempotência onde há efeito colateral; compatibilidade com consumidores atuais (o que muda para quem já usa); versão e deprecação quando quebra.

**Modelo de ameaças (`ameacas.md`)**: diagrama de fluxo com fronteiras de confiança; STRIDE aplicado a cada elemento que cruza fronteira; toda ameaça de risco alto com mitigação concreta ou aceite explícito; mitigações viraram requisitos ou critérios; dados sensíveis identificados.

**Modelagem (domínio, DTOs, portas, testes vermelhos)**: fronteiras claras (quem é dono do quê); dependências na direção certa (domínio não conhece framework, banco nem HTTP); sem ciclos; uma responsabilidade por componente; relações entre entidades corretas (cardinalidade, direção); máquinas de estado completas (todo estado alcançável, sem beco sem saída); portas mínimas, sem abstração especulativa; cada critério de aceite tem um teste vermelho que falha pelo motivo certo.

**Desenho de infraestrutura (perfil infra)**: todo componente mapeado para infraestrutura; rede completa (entrada, saída, entre serviços); recuperação de desastre com RTO/RPO; gatilhos e limites de escala; segredos fora do código; plano de rollback; estimativa de custo; nada que exija aplicar a infraestrutura para validar o desenho.

**Proposta de arquitetura (relatório do sentinela)**: problema sustentado por evidência (arquivos, imports, achados); proposta implementável em passos incrementais; custo e risco da migração honestos; alternativas consideradas; como verificar depois que a decisão está sendo seguida.

## Regras
- O revisor nunca edita os artefatos nem o código; só aponta.
- Apontamento sem evidência no artefato não conta.
- Nada de banco de dados na revisão (regras-comuns).
