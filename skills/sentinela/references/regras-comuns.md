# Regras comuns do sentinela

Valem para todas as skills do sentinela. Cada skill só acrescenta as regras específicas dela.
Caminho a partir de outra skill: `../sentinela/references/regras-comuns.md`.

## Evidência e classificação
1. Funcionar em um cenário não prova que está correto.
2. Nunca invente problemas: todo achado tem evidência (arquivo:linha, função, teste ou saída de ferramenta) e, quando for bug ou vulnerabilidade, o caminho de execução que leva à falha.
3. Separe **Confirmado** (reproduzido, ou caminho inequívoco no código) de **Risco potencial** (depende de condição não verificada; diga qual).
4. Criticidade: **CRITICAL** (perda/vazamento de dados, bypass de segurança, sistema fora do ar), **HIGH** (falha provável em produção com impacto relevante), **MEDIUM** (falha em condição específica ou débito que vai custar caro), **LOW** (boa prática sem impacto direto).
5. Toda recomendação traz o ganho concreto e o custo (complexidade, migração, esforço).
6. Antes de reportar, procure se o problema já é tratado em outra camada (middleware, dependency global, decorator, serviço, config) e se não é código morto, fixture de teste ou placeholder.

## Alterações
7. Auditoria não modifica código. Só altere arquivos com `--fix` ou no modo `--dev`, e nunca a arquitetura sem decisão do usuário.
8. Exceção: o estado do sentinela em `.sentinela/` (marcador `ativo`, relatórios, artefatos de feature) pode ser escrito em qualquer modo.
9. Sem comandos git destrutivos (`reset --hard`, `checkout` sobre mudanças, `stash` sem avisar, `clean`); para comparar versões use `git worktree` temporário.
10. Não instale ferramentas globalmente sem perguntar; use as que já existem no projeto.

## Banco de dados
11. **Nunca acesse banco de dados**, nem de teste: nada de Postgres/MySQL/Mongo/Redis locais, Testcontainers, docker-compose de banco, SQLite em memória, migrações, seeds ou `EXPLAIN`.
12. Persistência é testada com **fakes do repositório** (porta) em memória ou **mocks da sessão/driver**. O fake respeita o contrato da porta (unicidade, "não encontrado", filtro por tenant).
13. O que só um banco real validaria (constraints, locks, transações, planos de execução, migrações) vai para o relatório como **"não validado (exige banco)"**.
14. Com o plugin instalado, um hook bloqueia esses comandos enquanto `.sentinela/ativo` existir. Comando bloqueado: não tente contornar; registre e siga.

## Testes
15. Teste aprovado = resultado verificado (valor, estado, efeito colateral), não "não lançou exceção" nem só o status code.
16. Mocks só nas bordas (rede, banco, broker, relógio, modelo de IA), nunca na lógica testada.
17. Siga o framework, a estrutura e os helpers de teste existentes.

## Achados aceitos: `.sentinela/ignore.yml`
Se o arquivo existir, leia `references/aceites.md` antes de reportar (formato, vencimento, CRITICAL nunca é ignorado). Não crie nem edite o `ignore.yml` sozinho.

## Histórico: `.sentinela/auditorias/`
O relatório sai só do `relatorio.py montar` (cabeçalho com notas, `.achados.json` e evolução contra o anterior). Formato salvo: `references/historico.md`. Nunca coloque valor de segredo na mensagem de um achado.

## Memória: organização, time e projeto
No início (Etapa 0 da auditoria, Etapa 1 do `--dev`): `python3 $S/memoria.py ler` (precedência projeto > time > organização). Quando o usuário corrigir algo que vale além do caso atual, leia `references/memoria.md` antes de propor gravar.

## Trilha de auditoria: `.sentinela/audit.jsonl`
Uma linha JSON por evento, só acréscimo: pipeline `--dev` (início, gates, aprovações, avanços, bloqueios), bloqueios de banco e de escrita pelos hooks, e auditorias salvas. Não edite nem apague. Versionar é opcional.

## Scripts
Catálogo com uso e códigos de saída de cada script: `references/scripts.md`. Leia só a linha do script que for usar (`grep -n '<nome>' $S/../references/scripts.md`), não o arquivo inteiro.
