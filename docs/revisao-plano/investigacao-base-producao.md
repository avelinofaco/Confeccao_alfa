# Investigação da base de produção — 29/11/2026

**Acesso:** autorizado pelo usuário, instância em nuvem (`confeccao-alfa.onrender.com`), **somente `GET`**. Nada foi alterado na base.
**Pergunta de partida:** "os R$ 32.925 do financeiro estão incompatíveis, provavelmente de dados de teste".
**Resposta curta:** os R$ 32.925,00 **não são dados de teste**. São compras reais — e metade delas foi consumida por um bug, não pela produção.

---

## 1. O que a base tem

| | |
| --- | --- |
| Modelos | 2 (`Camiseta Básica 30.1`, consumo 0,2000 kg/peça; `Camiseta Básica Gola Redonda`, 0,1800) |
| Insumos | 13 (10 malhas, 3 aviamentos) |
| OPs | 5, todas com corte registrado e costura finalizada |
| Linhas de enfesto | 14 |
| Remessas a facção | 5, todas retornadas, zero perdas |
| Pedidos | 5, sendo **2 de cliente "Teste"** |
| Notas de insumo em novembro | 26, somando R$ 32.925,00 |
| Despesas operacionais lançadas | 0 |

Peças fecham exatamente: 1.703 cortadas = 1.002 entregues a clientes reais + 310 entregues ao pedido Teste + 391 em estoque pronto.

---

## 2. O achado principal: a malha é baixada duas vezes

A malha sai do estoque **no enfesto**, pelo peso pesado na mesa (`abrir_op`). Depois, ao
enviar a remessa para a facção, `enviar_remessa` baixa os itens da ficha técnica — e
excluía dessa baixa apenas o item cujo `tipo_insumo` fosse exatamente a string
`"Tecido Principal"`.

Na operação real, o item de malha do modelo 2 foi cadastrado como **"Tecido / Ribana"**.
Passou pelo filtro. A malha virou aviamento e saiu uma segunda vez.

A conta de MALHA-01 (Preto) fecha na terceira casa decimal:

```
comprado                      380,000 kg
enfesto (CamisetaOpCor)       -68,000 kg   correto
ficha, modelo 2 na remessa   -295,157 kg   0,1800 x 1.592 peças x 1,03
ficha, modelo 3 na remessa     -3,430 kg   0,0300 x 111 peças x 1,03
                            ------------
saldo que o sistema mostra     13,413 kg
```

O resíduo quebrado (0,413) vem da margem de segurança de 3%, que é 3,00 nas cinco remessas.
A mesma aritmética confere nos aviamentos: etiqueta e tag dão compra implícita de
**exatamente 2.000,000 un** cada, o que confirma o modelo de cálculo.

**Consequência operacional:** o sistema mostra 13,413 kg de malha preta, em "Estoque
Crítico". A aritmética diz que o galpão deveria ter **cerca de 312 kg** — uns R$ 12.800 em
malha que saiu dos livros sem sair da prateleira.

**Consequência contábil:** esses R$ ~12.800 estão dentro dos R$ 32.925 como se tivessem
sido consumidos em novembro.

**Correção:** `calcular_necessidades` passou a ignorar qualquer item da ficha que aponte
para insumo de categoria `ROLO_TECIDO`. A regra agora é a **categoria**, campo controlado,
e não o nome do tipo, que é texto livre. Vale para o envio e para o estorno, porque as duas
rotas usam a mesma função. Reproduzido e travado em `tests/test_baixa_tecido_duplicada.py`.

A suíte não pegava isso porque todos os testes anteriores cadastravam o tecido com o nome
canônico `"Tecido Principal"` — testavam o caminho que o usuário não seguiu.

---

## 3. Por que os R$ 32.925 não são dados de teste

Reconstituição das compras a partir de (saldo atual + consumo real + o que o bug drenou):

| | |
| --- | --- |
| Malhas | ≈ R$ 32.840 |
| Etiqueta (2.000 un × R$ 0,18) | R$ 360 |
| Tag (2.000 un × R$ 0,35) | R$ 700 |
| Linha | ≈ R$ 150 |
| **Total reconstituído** | **≈ R$ 34.050** |
| Declarado no financeiro | R$ 32.925,00 |

Fecha dentro de 3%, e a diferença é esperada: `preco_custo_medio` é média ponderada, então
saldo × custo médio não reproduz o valor exato das notas quando houve consumo entre elas.

**Não há sinal de nota duplicada.** As 26 notas são compra de estoque de abertura. O que
distorce o resultado é o método, não o dado: compra de estoque é conversão de caixa em
ativo, e o módulo a trata como despesa do mês (item 2.5 do plano).

### Quanto do material foi de fato consumido

| | |
| --- | --- |
| Malha consumida nos enfestos | 328,000 kg ≈ R$ 11.528 (≈ R$ 12.968 corrigindo o preço da MALHA-02) |
| Aviamentos consumidos | ≈ R$ 930 |
| **Material consumido na produção** | **≈ R$ 12.500 a R$ 13.900** |
| Material comprado | R$ 32.925,00 |

Dos 1.703 peças produzidas, 1.002 foram entregues a clientes reais. O custo de material
dessas 1.002 peças é de **≈ R$ 8.200** (≈ R$ 8,17/peça: 0,193 kg de malha a ≈ R$ 39,50
mais etiqueta e tag com margem).

### Novembro nos dois regimes

| | Como o módulo apresenta | Por competência, só clientes reais |
| --- | --- | --- |
| Receita | R$ 20.688,00 | R$ 15.728,00 |
| Custo | R$ 32.925,00 (compras) | ≈ R$ 8.200 (CMV) |
| Resultado | **−R$ 12.237,00** | **≈ +R$ 7.500 de margem bruta** |
| Margem | −59,15% | ≈ +48% |

Ainda falta subtrair as despesas operacionais, que estão em R$ 0,00 lançadas (item 2.6) —
facção, estamparia, energia, mão de obra. O resultado final depende delas. Mas o sinal se
inverte, e **o prejuízo de 59% é artefato do método, não da operação**.

### Limpar os dados de teste não conserta o número

| | |
| --- | --- |
| Hoje | 20.688 − 32.925 = **−R$ 12.237** |
| Sem o pedido Teste e sem a MALHA-02 | 15.728 − ≈28.925 = **≈ −R$ 13.197** |

Fica **pior**, porque o pedido de teste tira R$ 4.960 de receita e a MALHA-02 tira só
≈ R$ 4.000 de custo. A limpeza é necessária por honestidade do dado; não é o conserto do
indicador.

---

## 4. O que é dado de teste, de verdade

### 4.1 PED-2026-0009 "Teste" — R$ 4.960,00, **entregue em 27/11**

Está dentro do faturamento de novembro: 24% dele. É também a totalidade do "a receber"
(R$ 4.960,00 — os outros três pedidos estão pagos). Levou 310 peças do estoque pronto.
Nenhuma OP vinculada.

### 4.2 PED-2026-0008 "Teste" — R$ 2.400,00, aguardando produção

Fora do faturamento, mas reserva **150 peças** do estoque pronto — e é a *única* reserva
que existe. Ou seja, todo o "falta produzir" e toda a sugestão de compra de hoje saem desse
pedido de teste. Nenhuma OP vinculada.

### 4.3 MALHA-02 — três defeitos no mesmo registro

| Defeito | Evidência |
| --- | --- |
| Preço irreal | R$ 4,00/kg contra R$ 39,00 a R$ 41,00 de toda malha idêntica |
| Cor contraditória | campo `cor` (texto) diz "Branca"; a chave `id_cor` aponta para **Preto** — e nas duas linhas de enfesto ela aparece como Preto |
| Saldo irreal | 960,000 kg, quando todo o resto do almoxarifado soma 153 kg |

**Mas ela não é só teste:** 40 kg dela foram para duas linhas de enfesto que produziram
**216 peças reais**, em OPs que não podem ser excluídas (já têm remessa retornada). Apagar
a MALHA-02 apagaria o registro dessas 216 peças.

---

## 5. Ação recomendada, em ordem

### A. Primeiro: contagem física da malha. Não mexa nas notas antes disso

O bug da dupla baixa já está corrigido no código, o que estanca daqui para frente. Ele
**não devolve** o que foi drenado: o sistema não tem ajuste de inventário
(`editar_insumo` declara que não altera saldo nem custo médio). Então o caminho é pesar o
que existe no galpão e lançar a diferença.

Apagar notas agora seria o pior dos mundos: o saldo, que já está baixo demais, ficaria
ainda mais baixo.

### B. Apagar os dois pedidos "Teste" — é seguro, nesta sequência

| Pedido | Como | Efeito |
| --- | --- | --- |
| PED-2026-0008 | `DELETE` direto (está "Aguardando Produção") | libera as 150 peças reservadas; a sugestão de compra volta a refletir a realidade |
| PED-2026-0009 | **1º** mudar o status para "Aguardando Produção" — `atualizar_status` chama `estornar_entrega`, devolve as 310 peças ao estoque pronto e limpa a data de entrega; **2º** `DELETE` | faturamento de novembro cai para R$ 15.728,00 (= o que já foi recebido), o "a receber" vai a zero, estoque pronto vai de 391 para 701 peças |

`DELETE` direto no PED-0009 é recusado: `excluir_pedido` barra pedido Entregue. Nenhuma OP
está vinculada a nenhum dos dois, então nada mais se desfaz.

### C. MALHA-02: corrigir, não apagar

Preço e cor precisam ser acertados, e os 960 kg precisam ser liquidados pela contagem do
item A. As duas primeiras correções não têm tela hoje (`editar_insumo` não toca custo
médio; e nada reconcilia `cor` com `id_cor`), então ou entra a feature de ajuste com
justificativa, ou é acerto no banco com registro no trabalho.

### D. Depois: o item 2.5 do plano

Enquanto `valor_gasto_materiais` for "compras do mês", novembro vai continuar lendo como
prejuízo, com dados limpos ou sujos. Caixa e competência em linhas distintas é o que
resolve o indicador.

---

## 6. Passo 0 respondido: o parâmetro mudou durante a operação

| OP | Modelo | Consumo implícito na previsão | Consumo do modelo hoje |
| --- | --- | --- | --- |
| OP-2026-0001 | 2 — Camiseta Básica 30.1 | **0,18000** | **0,2000** |
| OP-2026-0002 | 3 — Gola Redonda | 0,18018 | 0,1800 |
| OP-2026-0003 | 2 — Camiseta Básica 30.1 | 0,20000 | 0,2000 |
| OP-2026-0004 | 2 — Camiseta Básica 30.1 | 0,20000 | 0,2000 |
| OP-2026-0005 | 2 — Camiseta Básica 30.1 | 0,20000 | 0,2000 |

O modelo 2 tem `atualizado_em` em **25/11 às 12:13**, uma hora antes da OP-0003 (25/11
13:11). A OP-0001, do mesmo modelo, foi aberta em 20/11 com 0,180.

**O item 2.1 do plano tem um achado real:** o parâmetro do modelo 2 passou de 0,180 para
0,200 durante a operação, e a previsão da OP-0001 é irreproduzível a partir do estado atual
— 18 kg a 0,200 preveriam 90 peças, não as 100 registradas.

**Mas a atribuição do plano estava errada em dois pontos**, e os dois mudam o texto:

1. Não é "a ficha técnica": é `CamisetaModelo.consumo_tecido_kg`. O 0,1800 que o plano leu
   na ficha é de **outro modelo**, o 3, que nunca mudou.
2. A OP-0002 é do modelo 3 — não faz parte da mesma série, e não deve entrar no mesmo
   parágrafo.

E a lacuna L3 está provada ao vivo: a ficha técnica do modelo 2 registra **0,1800** no item
de malha, enquanto o `consumo_tecido_kg` que manda no cálculo está em **0,2000**. Os dois
campos discordam agora, na base, sem nenhum aviso — e foi essa divergência que levou o
diagnóstico original ao campo errado.

### Um alerta sobre o desvio de rendimento

Três das cinco OPs têm peças reais **exatamente iguais** à previsão (OP-0001 100/100,
OP-0002 111/111, OP-0004 450/450). Só a OP-0003 (735 vs 700) e a OP-0005 (307 vs 300)
mostram desvio, e os dois são positivos. Coincidência exata em três de cinco sugere que a
previsão foi digitada no campo de peças reais. Antes de usar o desvio como achado do
trabalho, confirme com a operação se essas três foram contadas de fato.

---

## 7. Bug novo, de quebra: a tela de Pedidos mentia sobre o pagamento

A DRE de novembro reporta R$ 15.728,00 recebidos, com Meire, Ulisses e Raquel em "Pago" e
data de pagamento 27/11. `GET /camisetas/pedidos/` devolvia **"Pendente" nos cinco**.

Causa: `CamisetaPedidoResponse` declara `status_pagamento` com padrão `"Pendente"` e
`montar_resposta` nunca passava o campo — o Pydantic preenchia o padrão. Duas telas
discordando sobre quem já pagou.

Corrigido, com teste em `tests/test_financeiro_fase7.py`.
