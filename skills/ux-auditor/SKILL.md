---
name: ux-auditor
user-invocable: false
description: Audita a experiência de uso pelo código da interface - heurísticas de usabilidade, estados de tela (carregando, vazio, erro, sucesso), formulários e mensagens, ações destrutivas, consistência visual (tokens, componentes do design system), responsividade, microcopy e fluxos longos - com evidência em arquivo:linha. Use antes de releases de interface, ao revisar telas novas ou quando houver reclamação de uso confuso.
argument-hint: "[caminho, tela ou fluxo opcional]"
---

# UX Auditor

Alvo: $ARGUMENTS (se vazio, todas as telas). Siga `../sentinela/references/regras-comuns.md`.

Fronteira: acessibilidade técnica (WCAG, ARIA, contraste) e segurança no cliente são `frontend-auditor` (referencie, não repita); SEO é `seo`. Aqui: **a pessoa entende o que está acontecendo e consegue terminar o que veio fazer?**

## Proporcionalidade
Sem interface de usuário (API, biblioteca, CLI sem telas): etapa pulada. Protótipo ou ferramenta interna: só estados de tela, erros e ações destrutivas.

## Pré-requisitos
- Framework de UI, biblioteca de componentes ou design system (pasta `components/ui`, `theme`, tokens), roteamento, i18n.
- Ferramentas só se já existirem no projeto: Storybook, testes de componente, `eslint-plugin-jsx-a11y`. Não abra navegador nem suba servidor sem pedido.

## Checklist

**Estados de tela** (para cada tela ou componente que busca dado)
- [ ] Carregando: indicador ou skeleton; sem tela em branco nem layout pulando quando o dado chega.
- [ ] Vazio: mensagem que explica e oferece o próximo passo ("Nenhuma câmera. Adicionar câmera"), não lista vazia muda.
- [ ] Erro: mensagem compreensível, com ação (tentar de novo, voltar), sem stack trace nem código interno; erro de rede diferente de erro de validação.
- [ ] Sucesso: confirmação visível de ações que não mudam a tela (salvar, enviar).

**Formulários**
- [ ] Validação perto do campo, no momento certo (ao sair do campo ou ao enviar, não a cada tecla), com mensagem que diz como corrigir.
- [ ] Botão de envio desabilitado ou com indicador durante o envio (evita duplo envio); dados digitados preservados após erro.
- [ ] Campos obrigatórios sinalizados; tipos de entrada certos (`type="email"`, `inputmode`, `autocomplete`).

**Ações e fluxos**
- [ ] Ação destrutiva ou irreversível (excluir, cancelar assinatura) com confirmação que diz o que será perdido, ou com desfazer.
- [ ] Fluxos com vários passos mostram progresso e permitem voltar sem perder dados.
- [ ] Navegação previsível: rótulo do link/botão descreve o destino; estado atual visível no menu.

**Consistência visual e responsividade**
- [ ] Cores, espaçamentos e tipografia vindos dos tokens/tema, não valores soltos (`#3a7bd5`, `margin: 13px`) espalhados.
- [ ] Componentes do design system reutilizados; não há três variações do mesmo botão.
- [ ] Layout responsivo: breakpoints existentes, sem largura fixa que quebra em telas pequenas, tabelas largas com rolagem ou alternativa.

**Microcopy**
- [ ] Linguagem do usuário, não do sistema ("Não foi possível salvar" em vez de "Error 500"); termos consistentes entre telas.
- [ ] Textos fora do código quando o projeto usa i18n; sem textos misturando idiomas.

## Validação
Análise do código das telas e componentes. Teste de componente para estados (carregando, vazio, erro) com dados mockados, sem backend nem banco. O que exige uso real (entendimento, tempo de tarefa): "não validado (exige teste com usuários)".

## Relatório
Use a tabela única do sentinela (área **UX**). Criticidade: HIGH quando a pessoa perde dados ou fica sem saber se a ação aconteceu (duplo envio, erro silencioso, exclusão sem confirmação); MEDIUM para estado de tela ausente ou fluxo confuso; LOW para consistência e microcopy. Para cada achado: tela e `arquivo:linha`, o que a pessoa vê, a correção mínima e o teste de componente recomendado.
