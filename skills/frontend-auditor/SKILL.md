---
name: frontend-auditor
user-invocable: false
description: Audita o frontend (React, Next.js, Vue, Svelte, Angular ou HTML/JS) - acessibilidade WCAG 2.2, segurança no cliente (XSS, segredos no bundle, tokens em localStorage, CSP), gerenciamento de estado e efeitos, tamanho do bundle e carregamento, formulários e tratamento de erros de rede. Use antes de releases de interface ou quando houver reclamação de lentidão, bug visual ou acessibilidade.
argument-hint: "[caminho ou módulo opcional]"
---

# Frontend Auditor

Alvo: $ARGUMENTS (se vazio, todo o frontend). Siga `../sentinela/references/regras-comuns.md`; exemplos TS em `../sentinela/references/exemplos-stack.md`.

Fronteira com outras skills: SEO e Core Web Vitals de páginas públicas ficam com `seo`; segurança do backend com `security-auditor`. Aqui: o que roda no navegador.

## Pré-requisitos
- Framework, roteador, gerenciador de estado, lib de requisições, build tool (`vite`, `next`, `webpack`), testes de componente.
- Ferramentas só se já existirem no projeto: `eslint` com `jsx-a11y`/`vuejs-accessibility`, `tsc --noEmit`, script de build com relatório de bundle. Não abra navegador nem servidor sem pedido.

## Checklist

**Acessibilidade (WCAG 2.2 AA)**
- [ ] Elementos interativos nativos (`button`, `a href`), nunca `div onClick` sem `role`, `tabIndex` e teclado.
- [ ] Imagens com `alt` (vazio se decorativa); ícones-botão com `aria-label`.
- [ ] Todo campo de formulário com `label` associado; erros ligados por `aria-describedby` e anunciados (`aria-live`).
- [ ] Foco visível (sem `outline: none` sem substituto), ordem de foco lógica, foco preso e devolvido em modais.
- [ ] Contraste ≥ 4.5:1 em texto normal (verifique tokens de cor do tema).
- [ ] Alvos de toque ≥ 24×24 px (WCAG 2.2, 2.5.8); nada só por hover.
- [ ] `lang` no `<html>`, títulos de página e hierarquia de headings.

**Segurança no cliente**
- [ ] `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `innerHTML`, `[innerHTML]`, `bypassSecurityTrust*` com dado não sanitizado (XSS).
- [ ] URLs vindas do usuário em `href`/`src` sem bloquear `javascript:`.
- [ ] Segredos no bundle: variáveis `NEXT_PUBLIC_*`, `VITE_*`, `REACT_APP_*`, `PUBLIC_*` com chave privada; chaves de API de terceiros que deveriam ficar no servidor.
- [ ] Token de sessão em `localStorage`/`sessionStorage` (exposto a XSS); prefira cookie `HttpOnly; Secure; SameSite`.
- [ ] Autorização só na UI (rota escondida não é proteção): confirme que o backend checa.
- [ ] CSP, `X-Frame-Options`/`frame-ancestors` e `Referrer-Policy` configurados no servidor/framework.
- [ ] `target="_blank"` para domínio externo sem `rel="noopener"` (navegadores antigos).
- [ ] `postMessage` sem checar `event.origin`.

**Estado e efeitos**
- [ ] `useEffect`/`watch` com dependências faltando ou sobrando (loop de requisição, dado velho).
- [ ] Requisição sem cancelamento ao desmontar ou trocar de parâmetro (condição de corrida: resposta antiga sobrescreve a nova); use `AbortController` ou a lib de dados.
- [ ] Estado derivado duplicado em `useState` em vez de calculado.
- [ ] Estado global para dado local, ou dado do servidor copiado para store em vez de cache (React Query/SWR/Pinia Colada) quando o projeto já tem um.
- [ ] Listas sem `key` estável (índice em lista reordenável).
- [ ] Vazamento: listeners, intervals, subscriptions e WebSockets sem limpeza.

**Rede e erros**
- [ ] Estados de carregamento, vazio e erro tratados em toda tela com dados.
- [ ] Erro de rede/401/403/5xx com mensagem útil e sem expor detalhes internos; 401 leva ao login.
- [ ] Envio duplo de formulário (botão não desabilitado, sem idempotência).
- [ ] Validação no cliente espelhando a do servidor (não substituindo).

**Bundle e carregamento**
- [ ] Rotas e componentes pesados sem code splitting (`lazy`, `dynamic()`, `defineAsyncComponent`).
- [ ] Dependência grande para pouco uso (`moment`, `lodash` inteiro, ícones importados em massa); import por caminho/tree-shaking.
- [ ] Imagens sem dimensões, sem formato moderno ou sem `loading="lazy"` abaixo da dobra.
- [ ] Render de lista longa sem virtualização; re-render em cascata por contexto ou prop objeto/função recriada (só com evidência).
- [ ] Next.js: `"use client"` no topo de árvores grandes sem necessidade; dados buscados no cliente que poderiam vir do servidor.

## Validação
- Rode lint e type-check existentes; rode o build se for rápido e leia o relatório de tamanho.
- Acessibilidade: inspeção de código + regras de lint; diga que testes com leitor de tela e contraste real não foram feitos.
- Não invente métricas de performance sem medição: classifique como **Risco** quando for só análise.

## Relatório
Use a tabela única do sentinela (área **Frontend**). Para cada achado: arquivo:linha/componente, problema, impacto para o usuário, correção e teste recomendado (Testing Library, `axe` em teste de componente quando existir).
