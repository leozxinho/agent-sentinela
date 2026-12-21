# Auditoria incremental (`--diff [base]`)

Carregado pelo agente sentinela só quando o pedido traz `--diff`.

Para uso no dia a dia e em CI. Mesmo formato de relatório, marcado **"auditoria incremental"**.
1. Escopo: `bash $S/changed-files.sh [base]`. Sem arquivos alterados: diga isso e encerre.
2. Acrescente os dependentes diretos: arquivos que importam ou chamam os módulos alterados (rg pelo nome do módulo/função exportada). Não expanda além de um nível.
3. Etapas (mesma ordem de execução; comece por perguntar se a mudança respeita a arquitetura: camadas, fronteiras, contrato, modelo de dados): 1 sempre; 2, 3 e 5 sobre o escopo; 4 se mudou rota, contrato ou auth (se o contrato OpenAPI versionado mudou, rode `python3 $S/check-openapi-diff.py <contrato> [base]`: cada QUEBRA vira achado HIGH na área API, com os consumidores afetados se houver `api-consumers.yaml`; schema só gerado pelo código e não versionado: registre "quebra de contrato não verificada"); 6 se mudou query, loop sobre I/O ou inferência; 7 se mudou cliente externo, worker ou config de serviço; 8 só nos arquivos novos; 9 só se mudou import entre camadas ou criou módulo (rode `check-imports.sh`); 10 e 11 só se mudaram arquivos de interface ou páginas; 12 só se mudaram telas ou componentes; 13 só se mudaram Dockerfile, compose, workflows de CI, IaC ou manifests. Sempre dentro das etapas dos papéis escolhidos.
4. Testes: os afetados pelo escopo; a suíte completa só se o projeto for pequeno ou se a mudança tocar código compartilhado.
5. Notas: só das áreas executadas; não dê nota geral comparável à da auditoria completa e compare só com o último relatório `modo: diff`.

## Catálogo e varredura no `--diff`
- Catálogo de verificações das áreas: aplique só aos arquivos alterados e aos que dependem deles.
- Varredura: `python3 $S/varrer.py --papeis <ids> --resumo --falhar-em nunca --diff <base>`.
