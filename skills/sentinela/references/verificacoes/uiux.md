# Verificações: UI/UX

Catálogo da área. Aplique os itens que valem para o projeto; os demais contam como "não aplicável". A severidade é o padrão: HIGH quando a pessoa perde dados ou não sabe se a ação aconteceu. Achado cita o id (ex.: `ux-015`). Scripts: `$S/<nome>`. O que exige pessoas reais vira "não validado (exige teste com usuários)".

| id | tema | sev | verificação | como detectar |
|---|---|---|---|---|
| ux-001 | Estados | MEDIUM | Carregamento sem indicador (tela em branco) | componentes que buscam dados sem `isLoading` |
| ux-002 | Estados | MEDIUM | Lista vazia sem explicação nem próximo passo | render de lista sem ramo para vazio |
| ux-003 | Estados | HIGH | Erro sem mensagem compreensível nem ação (tentar de novo, voltar) | ramos de erro |
| ux-004 | Estados | HIGH | Ação concluída sem confirmação visível (salvou? enviou?) | mutações sem toast/mensagem |
| ux-005 | Estados | LOW | Layout pula quando o dado chega (sem skeleton/reserva de espaço) | componentes com altura variável |
| ux-006 | Estados | MEDIUM | Sem tratamento de offline ou conexão lenta | `navigator.onLine`, mensagens de rede |
| ux-007 | Formulários | MEDIUM | Validação no momento errado (a cada tecla ou só no fim de um formulário longo) | handlers de validação |
| ux-008 | Formulários | MEDIUM | Mensagem de erro não diz como corrigir | textos de validação |
| ux-009 | Formulários | HIGH | Dados digitados perdidos após erro ou ao voltar | reset de formulário em erro |
| ux-010 | Formulários | LOW | Campos obrigatórios não sinalizados | labels, `required` |
| ux-011 | Formulários | LOW | Tipo de campo e `autocomplete` errados (teclado ruim no celular) | `<input type=`, `inputmode`, `autocomplete` |
| ux-012 | Formulários | HIGH | Duplo envio possível (botão ativo durante o envio) | estado de submit |
| ux-013 | Formulários | MEDIUM | Formulário longo sem divisão nem salvamento de rascunho | formulários com muitos campos |
| ux-014 | Formulários | MEDIUM | Placeholder usado como label (some ao digitar) | `<input placeholder` sem label |
| ux-015 | Ações | HIGH | Ação destrutiva sem confirmação que diga o que será perdido, ou sem desfazer | botões de excluir/cancelar |
| ux-016 | Ações | LOW | Mais de uma ação primária competindo na mesma tela | variantes de botão por tela |
| ux-017 | Ações | LOW | Rótulo de botão genérico ("OK", "Enviar") em vez de verbo + objeto | textos de botão |
| ux-018 | Ações | MEDIUM | Ação desabilitada sem explicar por quê | `disabled` sem tooltip/texto |
| ux-019 | Ações | MEDIUM | Ação lenta (> 1 s) sem progresso | uploads, exportações |
| ux-020 | Ações | MEDIUM | Tarefa longa sem aviso de conclusão quando roda em segundo plano | jobs disparados pela UI |
| ux-021 | Navegação | LOW | Menu não mostra onde a pessoa está | estado ativo da navegação |
| ux-022 | Navegação | LOW | Hierarquia profunda sem breadcrumbs | rotas com 3+ níveis |
| ux-023 | Navegação | MEDIUM | Voltar do navegador perde filtros, página ou aba | filtros fora da URL |
| ux-024 | Navegação | LOW | Link que age como botão ou botão que navega | `<a onClick>`, `<button>` com `navigate` |
| ux-025 | Navegação | LOW | Tela sem URL própria (não dá para compartilhar nem recarregar) | modais/estados sem rota |
| ux-026 | Navegação | LOW | Busca sem resultado não sugere alternativa | ramo vazio da busca |
| ux-027 | Consistência | LOW | Cores, espaçamentos e tipografia fora dos tokens | `check-design-tokens.py` |
| ux-028 | Consistência | LOW | Variações do mesmo componente (três botões primários diferentes) | componentes duplicados |
| ux-029 | Consistência | LOW | Termos diferentes para a mesma coisa entre telas | textos e arquivos de tradução |
| ux-030 | Consistência | LOW | Ícone sem rótulo ou com significado diferente entre telas | botões só com ícone |
| ux-031 | Consistência | LOW | Espaçamento fora de uma escala | `margin/padding` soltos |
| ux-032 | Consistência | LOW | Tamanhos de fonte fora de uma escala | `font-size` soltos |
| ux-033 | Toque | MEDIUM | Alvo de toque menor que 24 × 24 px (ideal 44) | ícones clicáveis pequenos |
| ux-034 | Responsivo | MEDIUM | Tabela larga quebra no celular | tabelas sem rolagem/alternativa |
| ux-035 | Responsivo | MEDIUM | Informação ou ação acessível só com hover | `:hover` revelando ações |
| ux-036 | Responsivo | MEDIUM | Zoom bloqueado (`user-scalable=no`, `maximum-scale=1`) | meta viewport |
| ux-037 | Acesso | HIGH | Foco do teclado invisível | `outline: none` |
| ux-038 | Acesso | MEDIUM | Ordem de tabulação diferente da ordem visual | `tabIndex` positivo, layout com CSS reordenado |
| ux-039 | Acesso | MEDIUM | Cor como único sinal (erro só em vermelho) | estados de validação |
| ux-040 | Acesso | LOW | Animação sem respeitar `prefers-reduced-motion` | CSS/JS de animação |
| ux-041 | Acesso | MEDIUM | Sessão expira sem aviso e perde trabalho | timeout de sessão |
| ux-042 | Acesso | LOW | Tema escuro com contraste insuficiente | tokens do tema escuro |
| ux-043 | Texto | LOW | Linguagem do sistema ("Erro 500", "null") na tela | textos de erro |
| ux-044 | Texto | LOW | Mensagem que culpa a pessoa ou é vaga | textos de erro |
| ux-045 | Texto | MEDIUM | Traduções faltando ou textos misturando idiomas | `check-i18n.py` |
| ux-046 | Texto | LOW | Texto truncado sem forma de ler o restante | `text-overflow: ellipsis` sem título |
| ux-047 | Texto | LOW | Datas e números fora do formato local | formatação manual |
| ux-048 | Fluxos | MEDIUM | Primeiro uso sem orientação (tudo vazio, sem caminho) | estado inicial da conta |
| ux-049 | Fluxos | MEDIUM | Fluxo de várias etapas sem progresso nem volta | wizards |
| ux-050 | Fluxos | MEDIUM | Aviso temporário (toast) some antes de ser lido ou não é anunciado a leitores de tela | duração, `aria-live` |
