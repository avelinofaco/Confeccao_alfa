# Passo 3 executado — instantâneo do consumo e um só número para a malha

**Branch:** `fix/correcoes-plano-passo1` (continuação), sem commit
**Verificação:** 389 testes no backend, 66 no frontend, build do Vite e `oxlint` sem erro
**Itens fechados:** 2.1 (completo) e a lacuna L3, mais a limpeza da regra errada que os unia

---

## O instantâneo (item 2.1)

Duas colunas novas, cada uma ao lado do dado que ela explica:

| Coluna | Tabela | Grava |
| --- | --- | --- |
| `consumo_teorico_kg_peca` | `camisetas_ordens_producao` | o parâmetro que previu as peças daquela OP |
| `preco_kg_no_momento` | `camisetas_op_cores` | o custo médio do rolo na hora do enfesto |

O preço fica na **linha de enfesto**, não na OP, pela mesma razão do Passo 2: cada cor tem o
seu rolo e o seu custo, e uma OP de sete cores tem sete preços. O custo da OP é a soma de
peso × preço das suas linhas, e a resposta da API passa a trazer `custo_malha_total`.

Isso fecha duas derivas silenciosas:

- **Mudar o consumo do modelo** não apaga mais a forma de reproduzir a previsão de uma OP
  antiga. A base real tem exatamente esse caso: o modelo 2 foi de 0,180 para 0,200 kg/peça
  em 25/11 às 12:13, uma hora antes da OP-0003.
- **Uma nota de compra nova** não muda mais o custo de uma OP já fechada. O custo médio do
  rolo sobe ou desce a cada entrada; o preço do dia do enfesto agora fica guardado. Há
  teste que lança uma nota depois da OP e confere que o custo dela não se move.

### OP antiga fica nula de propósito, e mostra intervalo

A migração **não** preenche as OPs existentes. A previsão é truncada (`int()` em
`pecas_planejadas`), então a reconstrução não dá um valor: dá uma faixa. Gravar um dos
extremos como se fosse o parâmetro registrado seria inventar precisão.

Em lugar disso, a resposta da OP traz `consumo_inferido_minimo` e `consumo_inferido_maximo`
quando não há instantâneo, e a tela de Corte escreve a faixa com a palavra "(inferido)" ao
lado. Os dois extremos são arredondados **para dentro** do intervalo — teto no mínimo, piso
no máximo — para que todo número apresentado seja de fato possível.

### As cinco OPs reais, como a tela vai mostrá-las

| OP | Modelo | Enfestado | Previstas | Faixa de consumo |
| --- | --- | --- | --- | --- |
| OP-2026-0001 | 2 | 18,000 kg | 100 | 0,17822 – 0,18000 |
| OP-2026-0002 | 3 | 20,000 kg | 111 | 0,17858 – 0,18018 |
| OP-2026-0003 | 2 | 140,000 kg | 700 | 0,19972 – 0,20000 |
| OP-2026-0004 | 2 | 90,000 kg | 450 | 0,19956 – 0,20000 |
| OP-2026-0005 | 2 | 60,000 kg | 300 | 0,19934 – 0,20000 |

**Vale como prova no trabalho:** entre as quatro OPs do **modelo 2**, a faixa da OP-0001
(máximo 0,18000) não encosta na faixa das OPs 0003 a 0005 (mínimo 0,19934). Faixas
disjuntas, mesmo modelo: o parâmetro mudou entre 20/11 e 25/11 — afirmação que sai **só das
OPs**, sem depender do `atualizado_em` do cadastro, que é um campo que a próxima edição
sobrescreve.

A OP-0002 é do modelo 3 e fica fora dessa série: o 0,18 dela é o parâmetro próprio daquele
modelo, que nunca mudou. É o erro de agrupamento que o plano original fazia.

---

## Um só número para o consumo de malha (lacuna L3)

`CamisetaModelo.consumo_tecido_kg` é a autoridade. A linha de malha da ficha técnica
guardava o mesmo parâmetro, era editável, aparecia na tela e era ignorada por todo o
cálculo — e na base real discordava: ficha **0,1800**, consumo **0,2000**. O 0,1800 é
justamente o valor anterior à edição de 25/11, isto é, a ficha ficou para trás quando o
modelo foi alterado. É o mecanismo da divergência, visto ao vivo.

Quatro mudanças, que juntas fecham os dois caminhos de escrita:

1. **Editar o modelo** alinha toda linha de malha da ficha daquele modelo.
2. **Salvar uma linha de malha na ficha** grava o número digitado no modelo. O campo está na
   tela, então o que o usuário digita ali tem de valer — aceitar e ignorar é o defeito.
3. **A resposta da ficha** sempre apresenta o consumo do modelo nas linhas de malha, com a
   marca `definido_no_modelo`. A tela mostra "Vem do cadastro do modelo — é este o número
   que calcula a previsão das OPs". Linha gravada por fora da aplicação não volta a exibir
   um valor que o cálculo não usa.
4. **O formulário de item** deixa de sugerir 0,030 kg para malha e passa a trazer o
   parâmetro do modelo. Com a escrita de mão dupla, aceitar aquela sugestão teria mudado o
   consumo do modelo de 0,200 para 0,030 — e a previsão de todas as OPs seguintes — sem que
   ninguém pedisse.

### Quem decide o que é malha

A **categoria do insumo** (`ROLO_TECIDO`), campo controlado. Não o `tipo_insumo`, que é
texto livre: a ficha real diz "Tecido / Ribana", e o código antigo procurava a palavra
"Tecido Principal" em três lugares — era o que produzia a baixa dupla de tecido corrigida
no Passo 1. Os três filtros por nome foram removidos (`costura.py` ×2,
`sugestao_compra.py`), porque a regra por categoria mora dentro de `calcular_necessidades` e
vale para todos. A constante da categoria, que existia com três nomes diferentes em quatro
módulos (`CATEGORIA_MALHA`, `CATEGORIA_TECIDO`, `CATEGORIA_ROLO_TECIDO`), passou a ter uma
definição só.

---

## A migração 015, e o que ela não faz

`20261129_015_instantaneo_consumo_op.py`:

- acrescenta as duas colunas, guardadas por inspeção (o `create_all()` do `main.py` pode
  tê-las criado antes, como nas migrações 013 e 014);
- **alinha** a linha de malha da ficha ao `consumo_tecido_kg` do modelo. Fica o valor do
  modelo, porque é o que o cálculo sempre usou — é com ele que as OPs foram planejadas.

O que ela deliberadamente não faz:

- **não preenche** `consumo_teorico_kg_peca` nem `preco_kg_no_momento` do que já existe (ver
  acima: seria precisão inventada, e o custo médio de hoje não é o preço daquele dia);
- **não desfaz** o alinhamento no `downgrade`: não há como saber qual linha foi alterada, e
  voltar a divergir não é um estado que valha reconstruir.

**Um acerto manual fica pendente na base:** o `custo_unitario_estimado` da linha de malha
do modelo 2 foi calculado com 0,1800 e continua com o valor antigo. É campo de exibição,
não entra no cálculo de necessidade, mas convém reeditar a linha depois do deploy para ele
refletir 0,2000.

---

## O que entrou no código

| Arquivo | Papel |
| --- | --- |
| `backend/app/services/camisetas/consumo.py` | autoridade do consumo: sincronização, faixa inferida, custo da malha |
| `backend/app/services/camisetas/fichas.py` | itens da ficha, com a escrita de mão dupla na malha |
| `backend/app/models/camisetas.py`, `camisetas_sku.py` | as duas colunas do instantâneo |
| `backend/alembic/versions/20261129_015_instantaneo_consumo_op.py` | migração e alinhamento da ficha |
| `backend/app/services/camisetas/ordens.py` | grava o instantâneo na abertura; resposta com consumo, faixa e custo |
| `backend/app/schemas/camisetas.py` | campos novos na OP; `definido_no_modelo` e `gt=0` na ficha |
| `backend/tests/test_instantaneo_consumo.py` | 20 testes |
| `backend/tests/test_migracoes.py` | 2 testes da 015 (alinhamento e ida e volta) |
| `frontend-alfa/src/utils/consumo.js` | texto do consumo previsto e do custo (7 testes) |
| `frontend-alfa/src/pages/CorteRendimentoCamisetas.jsx` | origem da previsão e custo da malha na tabela de OPs |
| `frontend-alfa/src/pages/FichaTecnicaCamisetas.jsx` | aviso na linha de malha e no campo de consumo |

Na tabela de OPs a informação entrou como **linha de apoio dentro das células que já
existiam** — o custo embaixo do peso, a faixa embaixo da previsão. A tabela já tem onze
colunas; mais uma quebraria a leitura no celular, que é justamente o que o item 3.5 vai
verificar.

---

## Próximo

**Passo 4 — a decisão sobre os dados de teste** (1.3 e 1.4). É sua, não de código: excluir
PED-0008 e PED-0009 na ordem documentada na investigação, e corrigir o cadastro da MALHA-02
em vez de apagá-lo (40 kg dela produziram 216 peças reais). A contagem física do tecido
preto continua sendo o primeiro passo, antes de qualquer nota.

Se preferir seguir pelo código, o **Passo 5** (rastreabilidade: entidade Facção, datas de
envio e retorno editáveis, log de bloqueio) não depende dessa decisão.
