---
name: anti-overengineering
user-invocable: false
description: Audita complexidade desnecessária, abstrações sem uso real, excesso de classes/interfaces, design patterns sem necessidade, camadas que não agregam valor e generalizações prematuras. Use para manter o código simples, legível e sustentável.
argument-hint: "[caminho ou módulo opcional]"
---

# Anti-Overengineering Auditor

Alvo: $ARGUMENTS (se vazio, analise o projeto inteiro).

## Objetivo
Manter o código simples, legível e sustentável. Princípio fundamental: **não aumentar a complexidade do sistema sem uma justificativa técnica concreta**. KISS, YAGNI e DRY são guias, não regras absolutas: duplicação pequena e estável costuma ser melhor que uma abstração errada.

## Quando usar
- Projeto ficou difícil de entender ou modificar.
- Antes de aceitar uma refatoração "arquitetural" grande.
- Ao revisar código com muitas camadas, interfaces ou fábricas.

## Quando NÃO usar
- Para achar bugs (bug-hunter) ou avaliar desempenho (performance-auditor).
- Para impor uma arquitetura nova (o objetivo é simplificar, não reorganizar por gosto).

## Pré-requisitos
- Código-fonte acessível; testes ajudam a confirmar que simplificações não mudam comportamento.

## Regras
1. Toda recomendação de simplificação deve mostrar o custo atual (arquivos a navegar, indireções, código a manter) e o ganho concreto.
2. Uma abstração se justifica se tem **2+ implementações reais**, **isola uma dependência externa testável**, ou **é exigida por uma restrição concreta** (plugin, multi-tenant, troca planejada e documentada). "Pode ser útil no futuro" não justifica.
3. Não remover algo que pareça não usado sem buscar referências (imports dinâmicos, reflection, entry points, config, testes).
Regras comuns (evidência, criticidade, alterações, banco, `ignore.yml`): `../sentinela/references/regras-comuns.md`.

## Metodologia

### Etapa 1: Contextualização
- Tamanho real do projeto (arquivos, linhas, número de desenvolvedores provável), domínio e expectativas de evolução descritas em README/CLAUDE.md/PENDENCIAS.
- Padrões já adotados pelo time (não brigar com convenções conscientes).

### Etapa 2: Investigação
Para cada abstração (interface, classe base, fábrica, repositório, service, camada), responda:
- Quantas implementações existem? Quantos chamadores?
- Se eu remover essa camada, o que quebra ou fica pior de testar?
- Quantos saltos (arquivos/funções) para seguir uma operação simples do início ao fim?

### Etapa 3: Validação
- Contagens objetivas: `rg -n "class .*Protocol|ABC|interface "`, implementações por interface, chamadores (`rg -n "NomeDaFuncao\("`).
- Métricas quando disponíveis: Python `radon cc -s -a .`, `vulture .` (código morto); Go `gocyclo -over 15 .`, `deadcode ./...`, `dupl .`.
- Confirmar que simplificações propostas mantêm os testes passando (se pedido para aplicar).

### Etapas 4 e 5: Relatório e conclusão (formato abaixo)

## Checklist de análise
- [ ] Interface/Protocol/ABC com uma única implementação e sem dublê em testes.
- [ ] Factory, Strategy, Builder, Observer ou DI container onde uma função ou dict resolveria.
- [ ] Service que só repassa chamada para repository sem lógica (pass-through).
- [ ] DTO duplicando modelo com os mesmos campos e mapeamentos manuais triviais.
- [ ] Camadas (controller → service → manager → repository → dao) sem responsabilidade distinta.
- [ ] Funções minúsculas fragmentadas que forçam navegar 5 arquivos para entender 20 linhas.
- [ ] Funções enormes ou com complexidade ciclomática alta (o oposto também é problema).
- [ ] Generalização prematura: parâmetros, flags e configurações nunca variados.
- [ ] Herança profunda onde composição ou função simples bastaria.
- [ ] Código duplicado com divergências sutis (risco de bug) vs. duplicação aceitável.
- [ ] Dependências externas pesadas para algo trivial (lib inteira para uma função).
- [ ] Código morto, feature flags antigas, configurações nunca lidas.
- [ ] Go: interfaces definidas no lado do produtor, pacotes `utils`/`common` gigantes.
- [ ] Python: metaclasses, decorators e descritores sem necessidade real.

## Exemplos práticos

**Abstração sem segunda implementação (Python):**
```python
class CameraRepositoryInterface(ABC):
    @abstractmethod
    def get(self, id: str) -> Camera: ...
class CameraRepository(CameraRepositoryInterface): ...
```
Se só existe uma implementação e os testes usam banco em memória, a ABC adiciona um arquivo e uma indireção sem ganho. Recomendação: remover a ABC; se precisar de dublê nos testes, `typing.Protocol` no consumidor.

**Pass-through service:**
```python
class UserService:
    def get_user(self, id): return self.repo.get_user(id)
```
Recomendação: a rota chama o repositório direto até existir regra de negócio real.

**Duplicação que DEVE ficar:** dois handlers com validações parecidas mas regras de negócio que evoluem separadamente. Unificar criaria acoplamento; manter.

## Critérios de identificação
- **HIGH**: complexidade que já causou bug, dificulta mudanças frequentes ou esconde regra de negócio.
- **MEDIUM**: camadas/abstrações sem valor que aumentam o custo de manutenção.
- **LOW**: excesso pontual, cosmético.
(CRITICAL raramente se aplica aqui; use só se a complexidade impede corrigir um problema crítico.)

## Critérios de aprovação
- Cada abstração existente tem justificativa verificável.
- Uma operação comum é compreensível seguindo poucos arquivos.
- Não há código morto relevante nem configuração nunca usada.

## Formato do relatório
```
### [CRITICIDADE] Título
- Local: arquivo:linha / classe / módulo
- Evidência: número de implementações, chamadores, saltos, métricas
- Custo atual: o que torna mais difícil hoje
- Proposta: simplificação concreta (antes → depois, em poucas linhas)
- Risco da mudança: baixo/médio/alto e o que testar
```
Inclua também **"Abstrações que valem a pena manter"** (curto), para evitar remoções erradas. Termine com validado / não validado / riscos restantes.

## Evitando falsos positivos
- Interface com uma implementação pode ser legítima para isolar I/O em testes (rede, MQTT, banco, relógio). Verifique os testes antes de recomendar remoção.
- Arquitetura em camadas pode ser padrão do time ou exigência do projeto; considere o contexto.
- Não confunda "não usei" com "não é usado": procure imports dinâmicos, registros por string, entry points e uso em outros repositórios.
