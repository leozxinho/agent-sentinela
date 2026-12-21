---
name: seo
user-invocable: false
description: Auditoria completa de SEO do site (técnico, on-page, dados estruturados, performance, conteúdo e internacionalização) com relatório priorizado e, com --fix, aplica as correções no código.
argument-hint: "[caminho ou rota opcional] [--fix] [--url https://site-em-producao]"
---

# SEO: auditoria e correção

Alvo: $ARGUMENTS (se vazio, audite o site inteiro a partir da raiz do projeto).

Regras gerais:
- Analise o código-fonte real; não deduza pelo nome dos arquivos.
- Não invente dados de negócio (endereço, telefone, preços, avaliações). Se faltar, deixe um TODO claro e liste em "Pendências".
- Nunca mude URLs públicas existentes sem criar redirect 301 correspondente.
- Se houver `--url`, use-o como domínio canônico; senão, procure no projeto (config, .env, sitemap) e, se não achar, pergunte.

## 1. Reconhecimento
- Identifique stack e modo de renderização: estático, SSR, SSG, ISR ou SPA (Next.js, Nuxt, Astro, Gatsby, Remix, SvelteKit, Angular, React/Vite puro, WordPress, HTML puro etc.).
- Liste todas as rotas/páginas públicas, incluindo dinâmicas (ex.: /produto/[slug]) e como seus dados são obtidos.
- Encontre onde ficam: layout raiz, componente de <head>/metadata, robots, sitemap, redirects, imagens e fontes.
- Se for SPA renderizada só no cliente, marque como risco ALTO: conteúdo e metatags podem não ser indexados. Proponha SSR/SSG/pré-renderização adequados à stack.

## 2. SEO técnico (rastreamento e indexação)
- robots.txt: existe, não bloqueia CSS/JS/páginas importantes, aponta para o sitemap, bloqueia áreas privadas (admin, carrinho, busca interna, ambientes de staging).
- sitemap.xml: existe, é gerado automaticamente, inclui só URLs canônicas e indexáveis (status 200), com lastmod real; usa sitemap index se houver mais de 50 mil URLs.
- Canonical: toda página indexável tem <link rel="canonical"> absoluto e autorreferente; paginação, filtros e parâmetros (utm, ordenação) apontam para a versão correta.
- Meta robots: noindex em páginas de busca interna, login, carrinho, obrigado, páginas vazias e ambientes que não sejam produção.
- HTTPS, uma só versão do domínio (com ou sem www) e barra final consistente, com 301 para a versão canônica.
- Página 404 real (status 404, não soft-404 com status 200) e útil, com links de navegação.
- Redirects: sem cadeias nem loops; 301 para mudanças permanentes.
- URLs: minúsculas, legíveis, com hífen, sem IDs ou parâmetros desnecessários.
- Links internos: sem links quebrados; páginas importantes a no máximo 3 cliques da home; nenhuma página órfã.
- Navegação rastreável: links como <a href> reais, não onclick/JS.

## 3. On-page (cada página/template)
- <title> único, 50 a 60 caracteres, palavra-chave principal no início, marca no final.
- Meta description única, 140 a 160 caracteres, com chamada para ação.
- Exatamente um <h1> por página, coerente com o title; hierarquia h2/h3 sem pular níveis.
- <html lang> correto (ex.: pt-BR).
- Imagens: alt descritivo (vazio só em decorativas), nome de arquivo descritivo, width/height definidos, formatos modernos (WebP/AVIF), srcset/sizes responsivos, lazy loading exceto na imagem principal da dobra.
- Open Graph (og:title, og:description, og:image 1200x630, og:url, og:type) e Twitter Card em todas as páginas.
- Favicon, apple-touch-icon e web manifest.
- Conteúdo: palavra-chave e variações naturais nos primeiros parágrafos, sem keyword stuffing; páginas finas ou duplicadas identificadas.
- Texto âncora de links internos descritivo (evitar "clique aqui").

## 4. Dados estruturados (JSON-LD)
- Adicione o schema.org adequado a cada tipo de página:
  - Organization ou LocalBusiness (home), WebSite com SearchAction se houver busca.
  - BreadcrumbList em páginas internas.
  - Product com Offer (e AggregateRating apenas se houver avaliações reais), Article/BlogPosting, FAQPage, Event, Service, Person, VideoObject, conforme o caso.
- Gere JSON-LD a partir dos dados reais da página (nunca valores fixos que divergem do conteúdo visível).
- Valide a sintaxe e os campos obrigatórios; indique testar no Rich Results Test do Google.

## 5. Performance e Core Web Vitals
- LCP: identifique o elemento LCP de cada template; pré-carregue a imagem/fonte crítica (preload, fetchpriority="high"), evite lazy loading nele, reduza render-blocking.
- CLS: dimensões em imagens, vídeos, iframes e anúncios; font-display: swap com fallback de métricas parecidas; nada injetado acima do conteúdo após o carregamento.
- INP: reduza JS no carregamento, divida bundles (code splitting), adie scripts de terceiros (analytics, chat, pixels), evite tarefas longas na thread principal.
- Compressão (gzip/brotli), cache HTTP longo para assets com hash, preconnect para domínios críticos.
- Fontes: auto-hospedadas ou com preconnect, subset, poucas variações.
- Se o projeto tiver Lighthouse/lighthouse-ci disponível ou for possível rodar localmente, execute e reporte as notas; senão, indique como medir (PageSpeed Insights, Search Console).

## 6. Mobile e acessibilidade (impactam SEO)
- Meta viewport correta; layout responsivo sem rolagem horizontal.
- Alvos de toque com pelo menos 48px; fonte base legível (16px).
- Contraste adequado, labels em formulários, ordem lógica de foco, landmarks (header, nav, main, footer).

## 7. Internacionalização (se houver mais de um idioma ou país)
- hreflang recíproco em todas as versões, incluindo x-default; códigos válidos (pt-BR, en-US).
- Uma URL por idioma (subpasta, subdomínio ou domínio); nunca trocar idioma só por cookie/JS.
- Canonical de cada idioma aponta para si mesmo.

## 8. SEO local (se for negócio físico)
- LocalBusiness com nome, endereço e telefone (NAP) idênticos ao rodapé e ao Perfil da Empresa no Google.
- Página de contato com mapa, horário de funcionamento e área atendida.

## 9. Relatório
Entregue nesta ordem:
1. **Nota geral de SEO (0 a 100)** e nota por área (técnico, on-page, dados estruturados, performance, mobile/acessibilidade, conteúdo), com uma frase de justificativa cada.
2. **Tabela de problemas**: prioridade (crítica/alta/média/baixa) | arquivo:linha ou rota | problema | impacto | correção sugerida. Ordene por impacto x esforço.
3. **Vitórias rápidas**: as 5 correções de menor esforço e maior ganho.
4. **Pendências que dependem de pessoas**: dados de negócio faltando, conteúdo a escrever, configurações no Search Console/servidor/DNS.
5. **Próximos passos fora do código**: cadastrar o sitemap no Google Search Console e no Bing Webmaster Tools, monitorar Core Web Vitals e cobertura de indexação.

## 10. Aplicar (somente se $ARGUMENTS contiver --fix)
- Antes de editar, confirme que o git está limpo; se não estiver, avise e pare.
- Aplique por ordem de prioridade, um grupo de cada vez (técnico, on-page, dados estruturados, performance).
- Use os recursos nativos da stack (ex.: Metadata API e app/sitemap.ts/robots.ts no Next.js App Router, useHead/useSeoMeta no Nuxt, componentes de head do framework). Centralize metadados padrão em um único lugar e permita sobrescrever por página.
- Gere sitemap e robots dinamicamente a partir das rotas e dados reais.
- Não altere textos de conteúdo de forma significativa sem sinalizar: proponha títulos e descriptions, mas marque-os no resumo para revisão humana.
- Após cada grupo, rode build, lint, type-check e testes do projeto (veja o CLAUDE.md). Se algo quebrar, corrija ou desfaça o grupo antes de seguir.
- Ao final, liste o que foi aplicado, o que ficou pendente e sugira rodar `/code-review` e `/verify`.
