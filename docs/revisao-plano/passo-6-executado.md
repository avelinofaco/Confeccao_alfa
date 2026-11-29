# Passo 6 executado — despesa de facção e o mês em dois regimes

**Branch:** `fix/correcoes-plano-passo1` (continuação), sem commit
**Verificação:** 433 testes no backend, 96 no frontend, build do Vite e `oxlint` sem erro
**Itens fechados:** 2.6 e 2.5

Os dois pedidos "Teste" já não estão na base: confirmei pela API antes de mexer em qualquer
coisa — 3 pedidos, todos de cliente real. Os números abaixo são os de agora.

---

## 2.6 — a despesa de facção passou a ter de onde nascer

Três colunas na remessa:

| Coluna | Para quê |
| --- | --- |
| `valor_por_peca` | o preço combinado da costura, informado no envio |
| `custo_aviamentos_total` | instantâneo do custo dos aviamentos baixados, pelo custo médio do dia |
| `id_despesa` | a despesa gerada no retorno — para não lançar duas vezes e para rastrear |

No retorno, a despesa de categoria `FACCAO` é criada com:

- **valor** = `valor_por_peca` × peças que **voltaram** (a oficina cobra pelo que entregou);
- **mês** = o do **retorno**, que é quando o serviço foi concluído — remessa pode atravessar
  a virada do mês, e há teste com envio em outubro e retorno em novembro;
- **status** Pendente, com vencimento no dia do retorno.

**Sem valor por peça não há lançamento de R$ 0,00.** O retorno responde com um aviso dizendo
que a despesa não foi gerada e pedindo o lançamento manual. Despesa zerada entraria calada
no DRE e manteria a mão de obra fora do custo — que é precisamente o defeito que o item
2.6 existe para corrigir.

O custo dos aviamentos é instantâneo pela mesma razão do preço do kg no Passo 3: o custo
médio muda a cada nota de compra, e sem isso o custo de uma remessa antiga mudaria sozinho.
Há teste que lança uma nota depois do envio e confere que o valor gravado não se move.

---

## 2.5 — caixa e competência, cada um com nome próprio

A apuração antiga somava `faturamento − compras do mês − despesas` e chamava o resto de
lucro. Compra de material não é custo do período: é troca de dinheiro por estoque.

Agora são duas apurações, e elas nunca se misturam:

| | Receita | Custo |
| --- | --- | --- |
| **Caixa** | pedidos **pagos** no mês | notas de insumo do mês + despesas **pagas** |
| **Competência** | pedidos **entregues** no mês | **CMV** + despesas operacionais do mês |

### O CMV é o consumo efetivo

| Parcela | De onde vem |
| --- | --- |
| malha | preço do kg gravado na abertura × peso, nas OPs **enfestadas** no mês |
| aviamentos | `custo_aviamentos_total` das remessas **enviadas** no mês |
| facção | despesas de categoria `FACCAO` do mês |

A malha entra pela data do **enfesto**, porque é ali que o peso sai do rolo — não pela data
do corte nem pela da venda.

**A facção entra só no CMV.** Somá-la outra vez nas despesas operacionais dobraria o custo
da mão de obra, e é o tipo de erro que ninguém vê numa linha de total; há um teste dedicado
a isso.

### Mês sem instantâneo não é apurável por competência

OP sem preço de malha gravado **não entra** no CMV e marca o mês como incompleto. A tela
mostra as parcelas conhecidas, diz o que falta ("5 OPs sem o preço da malha gravado e 5
remessas sem o custo dos aviamentos") e **recusa o total**, que aparece como *não apurável*.

Custo faltando produz um número alto que parece lucro, e total é o que se cita. Esta é a
mesma regra do `custo_malha_total` nulo e da faixa inferida do Passo 3.

---

## Novembro de 2026, como a tela vai mostrar

| | |
| --- | --- |
| Caixa — recebido de clientes | R$ 15.728,00 |
| Caixa — compras e despesas pagas | R$ 32.925,00 |
| **Caixa — resultado** | **−R$ 17.197,00** |
| Competência — entregas do mês | R$ 15.728,00 |
| Competência — CMV | R$ 0,00, **incompleto** |
| **Competência — resultado** | **não apurável** |

**O número não muda; o rótulo muda.** Os −R$ 17.197 continuam lá, e estão certos — como
**resultado de caixa**. O que estava errado era chamá-los de lucro: caixa não mede o
resultado de um mês que comprou estoque para os meses seguintes. E a competência de
novembro **não é apurável**, porque nenhuma das cinco OPs tem o preço do kg gravado (o
instantâneo começa a valer no próximo enfesto).

Para o trabalho, é isso que dá para afirmar sobre novembro:

- **caixa:** −R$ 17.197,00 — saiu mais dinheiro do que entrou, e a maior parte da saída está
  no galpão em forma de malha;
- **competência:** não apurável com o dado histórico. O mecanismo existe e passa a produzir
  número do primeiro enfesto novo em diante;
- e continua valendo o que a investigação apontou: cerca de R$ 12.800 daquelas compras foram
  baixados pelo bug da dupla baixa, sem sair da prateleira.

Se precisar de um número de competência para novembro, ele tem de ser reconstruído à mão e
dito como reconstrução — não cabe à tela inventá-lo.

### Uma confirmação ao vivo do Passo 1

A listagem de pedidos da instância publicada mostra os três pedidos como **"Pendente"** de
pagamento, enquanto o banco diz **"Pago"** em 27/11 — é o defeito que o Passo 1 corrigiu
(`montar_resposta` não passava `status_pagamento`). Sem aquela correção, a tela de Pedidos e
o financeiro discordam sobre quem já pagou.

---

## O que entrou no código

| Arquivo | Papel |
| --- | --- |
| `backend/app/services/camisetas/meses.py` | recorte de mês num lugar só (as três noções de mês eram a lacuna L2) |
| `backend/app/services/camisetas/regimes.py` | CMV do consumo efetivo e os dois regimes |
| `backend/app/services/camisetas/costura.py` | valor por peça, instantâneo dos aviamentos, despesa no retorno |
| `backend/app/services/camisetas/estoque.py` | `custo_das_necessidades`: quanto custa o que está sendo baixado |
| `backend/app/services/camisetas/financeiro.py` | DRE com os dois regimes e as parcelas do CMV |
| `backend/alembic/versions/20261129_017_custo_da_remessa.py` | as três colunas, sem preenchimento retroativo |
| `backend/tests/test_regimes_e_faccao.py` | 11 testes |
| `backend/tests/test_migracoes.py` | 2 testes da 017 |
| `frontend-alfa/src/utils/financeiro.js` | aviso do CMV, explicação da diferença, total recusado (10 testes) |
| `frontend-alfa/src/pages/RegistroFinanceiroCamisetas.jsx` | os dois regimes lado a lado |
| `frontend-alfa/src/components/producao/FormEnvioFaccao.jsx` | valor da costura por peça |
| `frontend-alfa/src/pages/CosturaFaccoesCamisetas.jsx` | custo de costura e de aviamentos na lista de remessas |

`meses.py` recolheu o recorte de mês que estava dentro de `financeiro.py`: três módulos
precisam responder "o que caiu neste mês?", e cada um recortando por conta própria é como
nasceu a incoerência da lacuna L2 — faturamento por data local, nota em UTC e despesa por
campo de texto.

---

## O que ficou de fora, e por quê

**A tabela anual e o gráfico de 12 meses continuam na fórmula antiga** (faturamento por
entrega menos compras do mês). Mudá-los muda o gráfico do Dashboard, que é figura do
trabalho, e exige decidir **qual** dos dois regimes o histórico passa a mostrar — é decisão
sua, não detalhe de implementação. O DRE mensal, que é onde a pergunta "qual foi o resultado
deste mês" é feita, já mostra os dois.

**O CMV não é por peça vendida.** É o custo do que foi consumido no período, que é o que o
dado permite. Atribuir custo à peça entregue exigiria custo na movimentação de SKU
(`CamisetaMovimentoEstoque` não tem coluna de custo), e isso é outro passo.

---

## Próximo

**Passo 7** — exportação CSV (5.1) e a verificação em 375 px (3.5), começando pelos dois CSS
de componente sem ponto de quebra (`painelSugestaoCompra.css` e `cadastros.css`). São os
últimos do parecer, e o 5.1 exporta justamente o resultado dos passos anteriores.
