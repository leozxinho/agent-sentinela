# Aplicar correções (`--fix`)

Lido pelo agente só quando o pedido contém `--fix`, depois do relatório.

- Exija git limpo (fora de `.sentinela/`); se não estiver, avise e pare.
- Corrija apenas os achados CRITICAL e HIGH confirmados (e vitórias rápidas), em grupos pequenos.
- Para cada bug corrigido: primeiro um teste que falha (com mocks/fakes, sem banco), depois a correção.
- Após cada grupo, rode build, lint, type-check e testes; se algo quebrar, corrija ou desfaça o grupo.
- **Não aplique as propostas de arquitetura da seção 4**: elas dependem da decisão do usuário.
- Não faça commit; liste o que mudou e sugira a mensagem em Conventional Commits, em português.
