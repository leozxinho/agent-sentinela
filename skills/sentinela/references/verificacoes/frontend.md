# Verificações: Desenvolvedor frontend

Catálogo da área. Aplique os itens que valem para a stack do projeto; os demais contam como "não aplicável". A severidade é o padrão: ajuste com a evidência. Achado cita o id (ex.: `front-019`). Scripts: `$S/<nome>`. Não abra navegador nem suba servidor sem pedido.

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| front-001 | Segurança | CRITICAL | HTML não sanitizado injetado (`dangerouslySetInnerHTML`, `v-html`, `innerHTML`, `{@html}`) | grep |
| front-002 | Segurança | CRITICAL | Segredo no bundle (`VITE_`/`NEXT_PUBLIC_`/`REACT_APP_` com chave privada) | `check-secrets.py`, `.env*` |
| front-003 | Segurança | HIGH | Token de sessão em `localStorage`/`sessionStorage` | grep `localStorage.setItem(.*token` |
| front-004 | Segurança | CRITICAL | Server action ou rota de API do framework sem autenticação | `app/api`, `pages/api`, `"use server"` |
| front-005 | Segurança | HIGH | Dado sensível serializado para o cliente (props de SSR, `__NEXT_DATA__`, loaders) | `getServerSideProps`, loaders retornando o modelo inteiro |
| front-006 | Segurança | HIGH | Permissão decidida só escondendo botão | componentes com `isAdmin &&` e rota sem checagem no servidor |
| front-007 | Segurança | MEDIUM | URL de usuário em `href`/`src` sem bloquear `javascript:` | links com dado externo |
| front-008 | Segurança | MEDIUM | Sem Content-Security-Policy | headers do servidor, `next.config`, meta CSP |
| front-009 | Segurança | LOW | Source maps públicos em produção | config de build |
| front-010 | Estado | HIGH | `useEffect` com dependências erradas (laço infinito ou valor velho) | eslint `react-hooks/exhaustive-deps` |
| front-011 | Estado | MEDIUM | Resposta antiga sobrescreve a nova (sem `AbortController` ou checagem) | fetch em efeito dependente de filtro |
| front-012 | Estado | LOW | Estado derivado guardado em `state` duplicado | `useState` sincronizado por efeito |
| front-013 | Estado | MEDIUM | Dados do servidor sem invalidação após mutação | React Query/SWR/Apollo sem `invalidate`/`refetch` |
| front-014 | Estado | MEDIUM | `key` instável em lista (índice, aleatória) | grep `key={i}`, `key={Math.random` |
| front-015 | Estado | HIGH | Vazamento: listener, intervalo ou assinatura sem limpeza | `addEventListener`/`setInterval` sem retorno de limpeza |
| front-016 | Erros | HIGH | Sem error boundary: erro num componente derruba a tela inteira | `ErrorBoundary`, `error.tsx` |
| front-017 | Erros | MEDIUM | Falha de rede tratada só no caminho feliz | `fetch` sem `catch`/`res.ok` |
| front-018 | Erros | MEDIUM | 401/403 sem tratamento (renovar sessão ou ir ao login) | interceptors do cliente HTTP |
| front-019 | UI | MEDIUM | Telas sem estados de carregando, vazio e erro | componentes que buscam dados |
| front-020 | Formulários | HIGH | Duplo envio e validação só no cliente | botões de submit, validação do servidor |
| front-021 | Performance | MEDIUM | Biblioteca inteira importada (`lodash`, `moment`, pacotes de ícones) | grep `import _ from 'lodash'`, `import \* as` |
| front-022 | Performance | MEDIUM | Sem divisão de código por rota ou componente pesado | `lazy(`, `dynamic(` ausentes |
| front-023 | Performance | MEDIUM | Lista longa sem virtualização | `.map` sobre centenas de itens |
| front-024 | Performance | LOW | Re-render em cascata (objetos/funções inline em memoizados, contexto gigante) | Providers com valor novo a cada render |
| front-025 | Performance | MEDIUM | Imagem sem dimensões (CLS), sem `loading="lazy"` abaixo da dobra ou sem formato moderno | `<img` |
| front-026 | Performance | MEDIUM | Imagem principal (LCP) com lazy ou sem prioridade | hero com `loading="lazy"` |
| front-027 | Performance | LOW | Fontes sem `font-display` nem preload | `@font-face`, `<link rel=preload` |
| front-028 | Performance | MEDIUM | Script de terceiros síncrono no `<head>` | `<script src` sem `async/defer` |
| front-029 | Performance | LOW | Polling sem backoff e ativo com a aba oculta | `setInterval` com fetch |
| front-030 | Performance | MEDIUM | Service worker servindo versão antiga sem aviso de atualização | config do PWA |
| front-031 | Acessibilidade | HIGH | `div`/`span` clicável sem `role`, `tabIndex` e teclado | `onClick` em elementos não interativos |
| front-032 | Acessibilidade | HIGH | Imagem sem `alt`; botão só com ícone sem `aria-label` | `<img` sem alt, `<button><Icon` |
| front-033 | Acessibilidade | HIGH | Campo sem `label` associado | `<input` sem `label`/`aria-label` |
| front-034 | Acessibilidade | HIGH | Modal sem prender e devolver o foco; `outline: none` sem alternativa | componentes de diálogo, CSS |
| front-035 | Acessibilidade | MEDIUM | Contraste abaixo de 4.5:1 em texto | tokens de cor |
| front-036 | Acessibilidade | LOW | Hierarquia de títulos e landmarks quebradas | `h1..h6`, `main`, `nav` |
| front-037 | Acessibilidade | LOW | Divs no lugar de elementos semânticos (`button`, `a`, `ul`) | leitura dos componentes |
| front-038 | Layout | MEDIUM | Largura fixa ou rolagem horizontal no celular | `width: \d{3,}px`, tabelas largas |
| front-039 | Design | LOW | Cores e medidas fora dos tokens | `check-design-tokens.py` |
| front-040 | i18n | MEDIUM | Chaves de tradução faltando ou textos fixos no código | `check-i18n.py` |
| front-041 | i18n | LOW | Datas, números e moedas sem `Intl` | `toFixed`, concatenação de moeda |
| front-042 | SSR | MEDIUM | Diferença de hidratação (`Date.now`, `window`, aleatório no render) | componentes de SSR |
| front-043 | Contrato | MEDIUM | Tipos da API escritos à mão e divergentes do contrato | gerar de OpenAPI (`openapi-typescript`) e comparar |
| front-044 | Rotas | LOW | Sem página 404 ou links profundos que quebram ao recarregar | roteador, fallback do servidor |
| front-045 | Qualidade | LOW | TypeScript sem `strict` ou com `any` em massa | `tsconfig.json` |
| front-046 | Qualidade | LOW | `console.log`/`debugger` em produção | grep |
| front-047 | Dependências | MEDIUM | Dependências do front com vulnerabilidade conhecida | `npm audit --omit=dev` se disponível |
| front-048 | Testes | MEDIUM | Fluxos críticos sem teste de componente | Testing Library/Vitest/Jest |
| front-049 | Testes | LOW | Sem teste ponta a ponta do caminho principal | Playwright/Cypress |
| front-050 | Recursos | LOW | `URL.createObjectURL` sem `revokeObjectURL` | grep |
