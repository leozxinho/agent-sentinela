# Casos de canto

Adaptado do "Corner Checklist" do AI-DLC (awslabs/aidlc-workflows, licença MIT-0).

A maioria dos defeitos que sobrevivem a uma boa conversa de requisitos não são funcionalidades faltando: são **cantos**. Um componente encontra uma condição incomum (lista vazia, caminho com duas grafias, valor com o delimitador do formato, serviço fora do ar por um momento). Ninguém pensa em perguntar, então fazer mais perguntas não acha esses casos. O que acha é varrer cada componente contra uma lista fixa de condições.

## Como usar (grill-me, etapa 2 do `--dev`, revisão de spec)
1. **Fixe a forma de implantação**: quem mais vê ou muda estes dados? Um usuário ou vários, local ou em rede, um tenant ou vários? Ferramenta local de um usuário pula a maior parte de identidade, tenant e dados pessoais; serviço multi-tenant regulado mantém tudo.
2. **Liste os componentes** que o pedido já cita (capacidades, telas, jobs, integrações). Não invente novos.
3. **Cruze cada componente com as superfícies que ele toca** (seções abaixo). Componente que não lê arquivos pula "Arquivos e caminhos".
4. **Cada condição aplicável termina de um destes jeitos**: critério de aceite (`CA`) no `spec.md`; **suposição** com o motivo de não precisar de requisito; ou **fora de escopo** explícito.
5. **Pergunte só o que você não tem como saber** (time, orçamento, contas, sistemas existentes, obrigações de conformidade). Canto com padrão sensato vira requisito ou suposição que o usuário pode corrigir, não pergunta.

A régua: toda condição aplicável vira requisito, suposição com motivo ou exclusão explícita. **O canto deixado em silêncio é o que vai para produção quebrado.**

## Condições por superfície

### Arquivos e caminhos
- **Caminho inexistente**: diz qual caminho falta e segue com o resto.
- **Permissão negada**: diz qual caminho e por quê; o resto continua.
- **Duas grafias do mesmo caminho** (maiúsculas, normalização Unicode, barra final, link simbólico): tratado como um só item, nunca contado duas vezes.
- **Nomes estranhos** (espaços, aspas, não ASCII, muito longos, reservados): tratados como nomes comuns.
- **Fuga da raiz** (link simbólico, `..`, entrada de arquivo compactado): nunca lê nem escreve fora do diretório pretendido; para em laços.
- **Arquivo pela metade**: nunca lido como completo; as próprias escritas são atômicas (escreve e renomeia).
- **Disco cheio ou só leitura**: a escrita falha com clareza, o dado anterior sobrevive, sem falso sucesso.
- **Arquivos desconhecidos** (metadados do sistema, temporários de editor, downloads parciais): ignorados ou reportados, nunca lidos como dado.
- **Mudou depois da checagem**: arquivo alterado depois de indexado é relido ou dado como desatualizado.

### Formatos que o produto lê
- **Um registro malformado entre bons**: pulado e contado; todos os válidos processados.
- **Entrada truncada ou ainda crescendo**: o último registro parcial é "ainda incompleto", não erro nem dado.
- **Campos desconhecidos, faltando ou renomeados**: segue com o que entende e sinaliza o resto.
- **Delimitadores, aspas ou quebras de linha dentro de valores**: sobrevivem à leitura e à escrita sem mudar.
- **Codificações** (BOM, CRLF, bytes inválidos): lidas sem corromper o texto nem falhar a entrada inteira.
- **Entrada vazia**: mostrada como "sem dados", diferente de leitura que falhou.
- **Chaves duplicadas ou registros repetidos**: uma regra documentada decide; nada contado duas vezes.
- **Entrada hostil** (expansão de entidades, desserialização insegura, bomba de compactação): lida com configuração segura e limites.
- **Estrutura externa assumida**: toda suposição sobre como outra ferramenta organiza os dados (profundidade, nomes, ordem) é escrita e conferida com dado real.

### Texto
- **Vazio ou só espaços**: tratado de forma consistente; um marcador aparece onde o branco enganaria.
- **Texto muito longo ou palavra sem quebra**: guardado e exibido sem quebrar layout nem limites.
- **Emoji, acentos combinados, direita para esquerda, caracteres invisíveis**: contados, cortados e comparados pelo caractere visível.
- **Marcação ou sequências de controle**: escapadas para o destino (HTML, terminal, fórmula de planilha), nunca executadas.
- **Parece igual mas não é**: uma regra documentada para maiúsculas, espaços e normalização ao comparar.

### Números, unidades e dinheiro
- **Divisor zero ou vazio**: valor definido como "n/d", nunca NaN nem quebra.
- **Limites** (0, 1, negativo, máximo, inclusivo ou exclusivo): corretos no limite e logo depois dele.
- **Arredondamento**: as partes exibidas somam o total exibido, ou a diferença é indicada.
- **Unidades**: toda quantidade carrega a unidade; conversões num lugar só.
- **Desconhecido vs zero**: "desconhecido", "não se aplica" e "0" continuam distintos de ponta a ponta.
- **Dinheiro**: inteiro em centavos ou decimal de precisão fixa, com moeda; nunca ponto flutuante.
- **Preço ou taxa desconhecidos**: exibidos como desconhecidos e sinalizados, nunca tratados como grátis.
- **Estimativas**: marcadas como estimativa, com a base, nunca exibidas como valor cobrado.

### Tempo
- **Fuso horário e horário de verão**: instantes guardados com deslocamento; virada do dia num fuso declarado.
- **Relógio fora de sincronia**: durações usam relógio monotônico e nunca são negativas.
- **Bordas de período**: fim inclusivo ou exclusivo declarado; correto na meia-noite, fim de mês, 29 de fevereiro e virada do ano.
- **Empates e eventos fora de ordem**: ordenados por horário e depois por um desempate estável.
- **Horários implausíveis** (ausente, época zero, futuro distante): sinalizados como suspeitos, não exibidos como reais.
- **Expiração e prazos**: um relógio confiável; comportamento definido exatamente no prazo.

### Identidade das coisas
- **Duas coisas com o mesmo nome ou chave**: mantidas separadas, com contexto para diferenciar.
- **Uma coisa com vários nomes** (renomeada, movida, sincronizada de duas fontes): unida ou ligada, nunca contada duas vezes.
- **Referência quebrada**: exibida como quebrada ou arquivada; os dados dependentes ficam.
- **Registros sem dono**: vão para um grupo explícito e visível "sem atribuição" para os totais fecharem.
- **Ids externos**: tratados como texto opaco (zeros à esquerda, maiúsculas e tamanho preservados).

### Coleções e listas
- **Vazia**: diz que está vazia, diz por quê se souber (não existem, filtradas, sem acesso) e oferece o próximo passo.
- **Exatamente um item**: texto no singular; gráficos e médias continuam fazendo sentido.
- **Muitos itens**: continua responsivo com paginação, virtualização ou resumo; todo limite é declarado.
- **Algumas fontes falharam**: mostra o que carregou e o que não; total parcial nunca aparece como completo.
- **Ordenação**: ordem definida com desempate determinístico.
- **Totais por grupo**: subtotais somam o total geral; itens em vários grupos ou em nenhum seguem regra declarada.

### Rede e serviços remotos
- **Chamada lenta ou travada**: toda chamada tem timeout; só a funcionalidade dependente degrada.
- **Sem conexão ou serviço fora**: diz isso, mantém o trabalho local utilizável e se recupera sozinho.
- **Status de erro ou corpo inesperado**: status e tipo de conteúdo conferidos antes de usar.
- **Retentativas**: nunca repetem efeito colateral (chave de idempotência, backoff limitado com jitter).
- **Limite de taxa**: respeita o limite, desacelera e avisa quando o resultado vai atrasar.
- **Versões diferentes dos dois lados**: tolera campos novos; a própria API é versionada.

### Armazenamento e estado
- **Armazenamento indisponível**: reporta a falha, não perde escrita aceita e se recupera sem reinício manual.
- **Escrita em vários passos interrompida**: tudo ou nada.
- **Edições concorrentes**: nenhuma mudança perdida em silêncio; o conflito é detectado e unido ou levado ao usuário.
- **Duas cópias do mesmo fato**: uma é a fonte da verdade declarada; divergências são detectadas e corrigidas.
- **Cache vs fonte**: limite de atualidade declarado; a fonte vence.
- **Migração e atualização**: dados e configurações existentes sobrevivem; versões antiga e nova convivem durante a implantação; o rollback mantém os dados legíveis.

### Concorrência, jobs e sessões
- **Dois atores no mesmo item ao mesmo tempo**: mesmo resultado que rodar um depois do outro.
- **Job roda duas vezes ou se sobrepõe**: nunca concorrente consigo mesmo; rodar duas vezes equivale a rodar uma.
- **Interrompido no meio** (queda, suspensão, cancelamento): reinicia limpo, sem resultado aplicado pela metade.
- **Trabalho travado**: timeout ou heartbeat detecta e libera.
- **Resposta antiga chega por último**: só o resultado da requisição mais recente é aplicado.
- **Mesmo usuário em várias abas ou dispositivos**: ações numa aparecem nas outras ou são recusadas com segurança.
- **Ciclo de realimentação**: estado derivado de um dado nunca muda o dado ou a tela de que deriva de um jeito que se redispara (status oscilando, laço de renderização).

### Telas e entrada do usuário
- **Carregando, vazio e erro** são três telas diferentes, cada uma dizendo o que aconteceu e o que fazer.
- **Dado desatualizado**: mostra quando foi atualizado e quando a atualização falhou.
- **Mesmo fato em dois lugares**: mesmo valor, unidade e arredondamento, atualizados juntos.
- **Ação destrutiva**: confirmação dizendo o que será afetado, ou desfazer.
- **Entrada inválida**: diz o campo e a correção, mantém tudo que o usuário digitou.
- **Duplo envio**: nunca cria duplicados.
- **Entrada não salva ao navegar ou ao expirar a sessão**: nunca descartada em silêncio.
- **Regras do cliente**: também aplicadas no lado confiável.
- **Teclado, leitor de tela, contraste, zoom**: toda função funciona pelo teclado; status nunca só por cor.

### Configuração, build e ambiente
- **Configuração ausente ou inválida**: padrão documentado, ou erro na inicialização dizendo a chave e o formato esperado.
- **Várias fontes discordam** (padrão, arquivo, ambiente, flags, usuário): uma precedência documentada; o valor efetivo pode ser exibido.
- **Funciona local e falha no CI ou em produção**: compila e passa a partir de um checkout limpo com versões fixadas; o artefato testado é o implantado.
- **Plataformas suportadas**: versões de sistema, runtime e navegador declaradas e conferidas, com mensagem clara fora delas.
- **Primeira execução**: funciona sem dados, cache ou configuração anteriores.
- **Ferramenta de terceiros ausente, alterada ou travada**: diz qual e como resolver; só saída legível por máquina e códigos de saída; todo subprocesso com timeout.

### Identidade, segurança e dados pessoais
Aplique só se a forma de implantação (passo 1) disser que importam.
- **Sessão expira no meio do fluxo**: o trabalho continua depois de autenticar de novo, sem perda.
- **Autorização por objeto**: toda leitura e escrita confere o direito do chamador àquele objeto, inclusive listagem, busca e exportação.
- **Direitos revogados com a sessão aberta**: aplicados dentro de um prazo curto e declarado.
- **Isolamento de tenant**: nenhuma query, chave de cache, caminho de arquivo, log ou job cruza tenants.
- **Segredos**: carregados em tempo de execução de um armazenamento protegido, nunca logados nem exibidos, rotacionáveis.
- **Dado sensível em logs, URLs, notificações ou exportações**: excluído ou mascarado.
- **Retenção e exclusão**: só o necessário, por prazo declarado, exportável ou apagável a pedido.

### Saída de IA e agentes
- **Saída malformada**: validada contra a estrutura esperada; falhas repetidas ou expostas.
- **Afirmações sem base**: ligadas a fontes identificadas ou marcadas como incertas.
- **Conteúdo não confiável dirigindo o modelo**: delimitado; não muda instruções nem permissões.
- **Limite de contexto excedido**: dividido ou recusado explicitamente; nunca cortado em silêncio.
- **Ações com consequência**: com permissão restrita, registradas e confirmadas por uma pessoa.

## Fazendo a lista crescer
Quando um defeito chega a teste ou produção e nenhuma condição aqui o descreve, registre a condição na memória do time (`python3 $S/memoria.py adicionar time "<condição>" --secao "Casos de canto"`), para a próxima feature varrê-la. A lista melhora com achados reais, não com mais perguntas.
