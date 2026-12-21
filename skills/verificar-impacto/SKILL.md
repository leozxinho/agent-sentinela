---
name: verificar-impacto
user-invocable: false
description: Verifica o impacto de uma mudança antes de encerrá-la - o que mudou (changed-files), quem depende de cada símbolo alterado (rg, subindo até handlers e clientes) e se o contrato OpenAPI quebra (check-openapi-diff com consumidores) - e comunica os riscos em tom de dupla, só com evidência. Use quando a tarefa alterar função compartilhada, handler, rota, payload, código HTTP ou contrato de API.
argument-hint: "[base opcional] [--rota \"MÉTODO /path\"]"
---

# Verificação de impacto e APIs

Pedido: $ARGUMENTS
Scripts do sentinela (`$S`): `../sentinela/scripts/`. Se a pasta não existir, use os comandos nativos entre parênteses.

Só com leitura de arquivos e terminal. Pergunta sem mudança de código não dispara esta verificação.

## Ordem
1. **O que mudou:** `bash $S/changed-files.sh [base]` (sem base: `origin/HEAD`, `main` ou `master`; inclui mudanças não commitadas). (Nativo: `git diff --name-status <base>...HEAD` e `git status --short`.)
2. **Quem depende:** para cada função, tipo, método ou rota alterada, `rg -n -w --glob '!.sentinela/**' -- '<símbolo>'`. Comece com um nível de dependentes; suba outro só enquanto o dependente for código compartilhado que ainda não chegou a um handler, rota ou cliente. Mais de 30 ocorrências: refine por pasta ou tipo de arquivo e diga que a lista é uma amostra. (Nativo: `git grep -n -w -e '<símbolo>' --`.)
3. **Contrato:** com OpenAPI/Swagger versionado, `python3 $S/check-openapi-diff.py <contrato> [base] --rota "<MÉTODO /path>"` para cada rota afetada (sem `--rota`, o contrato inteiro). Com `api-consumers.yaml`, ele diz quais consumidores quebram; usa o `oasdiff` se instalado. (Nativo: `oasdiff breaking <spec da base> <spec atual>` ou `git diff <base> -- <spec>`, procurando campos removidos ou renomeados, tipos e status HTTP alterados.)
4. Nunca acesse banco de dados para validar impacto (`../sentinela/references/regras-comuns.md`, seção Banco de dados).

## Como comunicar
- Nada de log técnico frio: explique em tom de dupla o que mudou, qual rota, consumidor ou arquivo pode quebrar (`arquivo:linha`) e qual é o ajuste mais seguro.
- Cada alerta vem da saída de `changed-files.sh`, da busca e de `check-openapi-diff.py`. Sem evidência, não é alerta.
- Passo que falhou, sem git ou sem contrato versionado (schema só gerado pelo código): diga o que não foi validado e sugira o teste ou a checagem manual.
- Risco de quebrar consumidor externo ou contrato: apresente o impacto e espere a confirmação antes de remover ou renomear campos ou rotas. No `--dev`, a confirmação vai para o `spec.md` como `Quebra de contrato aceita: <MÉTODO> <rota> - <motivo>`.
- Sem risco encontrado: diga em uma linha o que foi verificado.
