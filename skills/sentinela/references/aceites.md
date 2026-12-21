# Achados aceitos: `.sentinela/ignore.yml`

Lido quando o projeto tem `.sentinela/ignore.yml` (auditoria, `--diff`, `pr-review`) ou quando o usuário diz que um achado é aceito.
Leia o arquivo, se existir, antes de reportar. Formato:
```yaml
- area: Segurança                  # área do relatório
  arquivo: app/routes/cameras.py   # caminho (glob permitido)
  regra: "IDOR em GET /cameras/{id}"  # título curto do achado
  id: back-002                     # opcional: id do catálogo; com ele os scripts (varrer.py) também respeitam o aceite
  motivo: "tenant filtrado pelo middleware TenantScope"
  aceito_por: "nome de quem aceitou"
  expira: 2027-03-01               # obrigatório; depois disso o achado volta
```
- Achado que casa com uma entrada válida (mesma área, arquivo casando com o glob, mesmo problema): não entra na tabela; só na contagem "ignorados".
- Entrada vencida, sem `motivo` ou sem `expira`: o achado volta ao relatório com a nota "aceite vencido/inválido".
- CRITICAL nunca é ignorado: mostre-o sempre, marcado "aceito pelo usuário".
- `id` sem `area`/`regra` também vale (aceite só para o id naquele caminho; curinga permitido, ex.: `ops-*`). `python3 $S/aceitos.py validar` confere o arquivo.
- Não crie nem edite o `ignore.yml` sozinho; sugira a entrada para o usuário quando ele disser que um achado é aceito.
