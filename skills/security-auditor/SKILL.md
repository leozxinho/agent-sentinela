---
name: security-auditor
user-invocable: false
description: Auditoria de segurança do projeto inteiro - autenticação, autorização, IDOR, SQL/command injection, exposição de dados sensíveis, credenciais no código, JWT, validação de entrada, permissões de arquivos, configuração e dependências vulneráveis. Complementa o /security-review (que foca nas mudanças pendentes).
argument-hint: "[caminho, módulo ou lista de arquivos opcional]"
---

# Security Auditor

Alvo: $ARGUMENTS (se vazio, todo o projeto). Quando chamada pela `dev-pipeline`, o alvo são os arquivos da feature: audite-os e o fluxo de autenticação/autorização que eles usam, sem varrer o resto do projeto.

Mapeie cada achado para a categoria do OWASP Top 10 (Web) ou OWASP API Security Top 10 quando aplicável (ex.: A01 Broken Access Control, API1 BOLA/IDOR, API4 Unrestricted Resource Consumption).

## Objetivo
Reduzir riscos de segurança identificando vulnerabilidades com evidência, impacto e correção. Esta skill audita o **projeto inteiro**; o comando embutido `/security-review` analisa só as mudanças pendentes. Use os dois.

## Quando usar
- Antes de expor um serviço publicamente ou ir para produção.
- Após mudanças em autenticação, permissões, criptografia, upload, integração externa ou infraestrutura.
- Periodicamente em projetos que tratam dados pessoais, imagens de câmeras, credenciais ou dinheiro.

## Quando NÃO usar
- Como substituto de pentest com ambiente real ou de revisão de infraestrutura de nuvem (só o que está no repositório é analisado).

## Pré-requisitos
- Código-fonte, arquivos de configuração e manifestos de dependências.
- Ferramentas quando disponíveis (não instale globalmente sem perguntar): Python `bandit`, `pip-audit`; Go `gosec`, `govulncheck`; geral `gitleaks` ou `trufflehog`, `semgrep`.

## Regras
1. Toda vulnerabilidade precisa de caminho de exploração plausível (quem é o atacante, o que ele envia, o que obtém).
2. Separe **Vulnerabilidade confirmada** de **Risco potencial / hardening**.
3. Nunca exiba segredos encontrados por completo no relatório: mostre só os primeiros caracteres e o local.
4. Não explore sistemas reais nem faça requisições a ambientes de produção.
Regras comuns (evidência, criticidade, alterações, banco, `ignore.yml`): `../sentinela/references/regras-comuns.md`. Exemplos Node/TS e Java: `../sentinela/references/exemplos-stack.md`.

## Metodologia

### Etapa 1: Contextualização
- Superfície de ataque: rotas HTTP, tópicos MQTT, CLIs, arquivos lidos, variáveis de ambiente, webhooks, uploads, subprocessos.
- Modelo de identidade: como o usuário/dispositivo é autenticado, como as permissões são decididas, existe multi-tenant (ex.: condomínio)?
- Dados sensíveis: credenciais, tokens, URLs de câmeras, dados pessoais, chaves de VPN/criptografia.

### Etapa 2: Investigação (checklist abaixo)

### Etapa 3: Validação
- Rode as ferramentas disponíveis e **confirme manualmente** cada achado:
  - `bandit -r . -ll`, `pip-audit`
  - `gosec ./...`, `govulncheck ./...`
  - `gitleaks detect --no-banner` (inclui histórico do git)
- Para autorização/IDOR, escreva um teste que tente acessar recurso de outro usuário/tenant (sem servidor real, via TestClient/httptest).
- Para dependências, verifique se a função vulnerável é realmente usada (govulncheck já faz isso em Go).

### Etapas 4 e 5: Relatório e conclusão

## Checklist de análise

**Autenticação**
- [ ] Rotas/tópicos sensíveis sem autenticação.
- [ ] JWT: algoritmo fixado na validação (sem aceitar `none` ou troca HS/RS), verificação de `exp`, `iss`, `aud`; segredo forte e fora do código; expiração curta; revogação/refresh tratados.
- [ ] Senhas com hash adequado (bcrypt/argon2), nunca MD5/SHA puro.
- [ ] Rate limiting/bloqueio em login e troca de token de instalação.
- [ ] Rate limiting e limites de recurso nas rotas caras (upload, inferência, exportação, busca): tamanho de payload, `limit` máximo de paginação, timeout, quota por usuário/tenant.
- [ ] Tokens de uso único realmente invalidados após o uso.
- [ ] MQTT: broker com autenticação e TLS; ACL por tópico (dispositivo só publica/assina seus tópicos).

**Autorização**
- [ ] IDOR: busca por id sem checar dono/tenant.
- [ ] Checagem de role só no frontend.
- [ ] Mass assignment: aceitar campos como `role`, `is_admin`, `owner_id` do payload.

**Injeção**
- [ ] SQL com f-string/concatenação (`text(f"...")`, `execute(f"...")`, `fmt.Sprintf` em query).
- [ ] NoSQL injection: objeto vindo do cliente usado direto como filtro (`find(req.body)`, `{"user": req.query.user}` aceitando `{"$ne": null}`), operadores `$where`/`$regex` com entrada externa, ordenação/campos de projeção sem allowlist. Correção: validar tipo escalar, schema estrito, `mongo-sanitize`/`sanitizeFilter`.
- [ ] Entrada sem schema/validação de tipo e tamanho na fronteira (pydantic/zod/validator); validação só no frontend.
- [ ] Command injection: `subprocess` com `shell=True`, `os.system`, `exec.Command("sh", "-c", ...)` com entrada externa; argumentos de ffmpeg montados a partir de dados não validados.
- [ ] Path traversal: caminho de arquivo vindo do usuário sem normalização/validação.
- [ ] SSRF: URL arbitrária vinda do usuário sendo requisitada pelo servidor.
- [ ] Desserialização insegura: `pickle`, `yaml.load` sem `SafeLoader`.

**Dados sensíveis**
- [ ] Segredos no código, no `.env` versionado, em Dockerfile ou no histórico git.
- [ ] Segredos ou URLs com credenciais em logs: procure logging de `request.headers`, `Authorization`, corpo inteiro de requisição, objetos de config, exceções de clientes HTTP/DB que incluem a URL de conexão. Exija redação (filtro/processor de log que mascara `password`, `token`, `secret`, `authorization`, `api_key`, credenciais em URL).
- [ ] Stack trace ou detalhes internos em respostas de erro (debug ligado).
- [ ] Criptografia: modo e chave adequados (AES-GCM com nonce único e aleatório; nunca reutilizar nonce), chaves derivadas corretamente.
- [ ] Arquivos sensíveis com permissão restrita (0600) e diretórios 0700.

**Configuração e infraestrutura no repositório**
- [ ] CORS `*` com credenciais.
- [ ] TLS desativado (`verify=False`, `InsecureSkipVerify: true`).
- [ ] Container rodando como root sem necessidade; imagem base desatualizada.
- [ ] Serviço systemd sem hardening quando aplicável (`NoNewPrivileges`, `ProtectSystem`, usuário dedicado).
- [ ] Portas/serviços expostos além do necessário.

**Dependências**
- [ ] CVEs conhecidas em dependências diretas e transitivas usadas.
- [ ] Versões sem pin ou lockfile ausente.

## Exemplos práticos

**SQL injection (SQLAlchemy):**
```python
db.execute(text(f"SELECT * FROM cameras WHERE nome = '{nome}'"))  # vulnerável
db.execute(text("SELECT * FROM cameras WHERE nome = :n"), {"n": nome})  # correto
```

**IDOR:**
```python
@router.get("/cameras/{id}")
def get(id: int, user=Depends(get_current_user), db=Depends(get_db)):
    return db.get(Camera, id)  # não verifica condominio_id do usuário
```
Teste de prova: usuário do condomínio 1 consegue ler câmera do condomínio 2 → CRITICAL.

**JWT inseguro:**
```python
jwt.decode(token, options={"verify_signature": False})  # CRITICAL
jwt.decode(token, SECRET, algorithms=["HS256"], audience="api")  # correto
```

**Command injection (Go):**
```go
exec.Command("sh", "-c", "ffmpeg -i "+url+" ...")  // vulnerável
exec.CommandContext(ctx, "ffmpeg", "-rtsp_transport", "tcp", "-i", url, ...) // argumentos separados
```

## Critérios de identificação (com base em impacto × facilidade de exploração)
- **CRITICAL**: bypass de autenticação, IDOR em dados sensíveis, injeção explorável, segredo de produção exposto, RCE.
- **HIGH**: autorização incompleta, JWT mal validado, dados sensíveis em logs/respostas, dependência com CVE explorável usada.
- **MEDIUM**: falta de rate limit, CORS amplo, permissões de arquivo frouxas, TLS de broker ausente em rede privada.
- **LOW**: hardening e boas práticas sem caminho de exploração direto.

## Critérios de aprovação
Nenhum CRITICAL/HIGH aberto; segredos fora do código e do histórico; toda rota/tópico sensível autenticado e autorizado por tenant; ferramentas de SAST e SCA sem achados relevantes não justificados.

## Formato do relatório
```
### [CRITICIDADE] Título (categoria OWASP quando aplicável)
- Tipo: Vulnerabilidade confirmada | Risco potencial | Hardening
- Local: arquivo:linha, função
- Cenário de exploração: atacante → ação → resultado
- Evidência: trecho de código, saída de ferramenta ou teste
- Impacto: dados/sistemas afetados
- Correção: mudança concreta
- Teste recomendado: teste que prova a correção
```
Termine com: ferramentas executadas (e as indisponíveis), validado, não validado, riscos restantes e a recomendação de rodar `/security-review` antes de cada commit.

## Evitando falsos positivos
- Verifique se a autorização é aplicada em middleware, dependency global ou camada de serviço antes de apontar IDOR.
- Segredos em `.env.example`, fixtures de teste ou valores placeholder não são vazamento (mas confirme que não são reais).
- Achados de ferramentas (bandit/gosec) frequentemente têm falso positivo: confirme cada um no contexto.
- CVE em dependência cujo código vulnerável não é chamado é risco baixo; diga isso.
