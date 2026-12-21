# Memória: organização, time e projeto

Lido antes de gravar uma regra aprendida com o usuário.

Regras aprendidas com o usuário, lidas no início de toda execução (Etapa 0 da auditoria, Etapa 1 do `--dev`) com `python3 $S/memoria.py ler`:
- **organização**: `~/.sentinela/org.md` (ou `$SENTINELA_ORG`), padrões seus ou da empresa em todo projeto; linha com `[obrigatório]` não é substituída pelos níveis abaixo.
- **time**: `.sentinela/time.md`, práticas do time, versionado.
- **projeto**: `.sentinela/aprendizados.md`, regras deste projeto.
- Precedência: projeto > time > organização. Grave com `memoria.py adicionar <nível> "<regra>" [--secao]`, depois de o usuário confirmar a linha e o nível (na dúvida, projeto).
- Registre quando o usuário corrigir algo que vale além do caso atual: falso positivo recorrente, padrão do projeto que a skill desconhecia, preferência de design recusada num gate.
- Uma linha por regra: `- AAAA-MM-DD [área] regra (origem: gate da etapa N de <slug> | auditoria AAAA-MM-DD)`.
- Antes de gravar, mostre a linha e confirme com o usuário. Não registre achados aceitos (isso é `ignore.yml`) nem decisões de uma feature só (isso é `estado.md`).
- Aprendizado que contradiz uma regra deste arquivo (banco, segurança, testes): não registre; explique o porquê.
