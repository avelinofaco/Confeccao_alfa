# Passo 4 — apagar os dois pedidos "Teste" (para você executar)

**Decisão tomada:** apagar. **Quem executa:** você, pela tela, quando quiser.
**Nada foi alterado na base por mim.** O que está abaixo é a sequência exata, com o efeito
de cada passo, para você conferir antes e depois.

Vale lembrar: o piloto não tem backup. Exclusão não volta.

---

## A ordem importa, e é só nestes dois

Nenhuma OP está vinculada a nenhum dos dois pedidos, então não existe produção que se
desfaça junto. O que muda é reserva de peças, estoque pronto e faturamento do mês.

### 1. PED-2026-0008 — excluir direto

Está em **Aguardando Produção**, então o botão de excluir já funciona.

1. Tela **Pedidos**, localize `PED-2026-0008` (cliente Teste).
2. Botão **Excluir pedido** → confirmar.

**Efeito:** libera as 150 peças que estavam reservadas. A sugestão de compra volta a
refletir a realidade — hoje ela pede material para um pedido que não existe.

### 2. PED-2026-0009 — reverter a entrega primeiro, depois excluir

Está **Entregue**, e pedido entregue não pode ser excluído: a tela recusa, de propósito.
São dois cliques, nesta ordem.

1. Tela **Pedidos**, localize `PED-2026-0009`.
2. Botão **Reverter entrega** → confirmar.
   **Efeito:** o status volta para Aguardando Produção, as **310 peças voltam para Produtos
   Prontos** e a data de entrega é limpa.
3. Agora o botão **Excluir pedido** aparece habilitado → confirmar.

**Efeito final dos dois:**

| | Antes | Depois |
| --- | --- | --- |
| Faturamento de novembro | R$ 23.— (com o Teste dentro) | **R$ 15.728,00** (só o que foi recebido) |
| A receber | valor do pedido Teste | **zero** |
| Estoque pronto | 391 peças | **701 peças** |
| Peças reservadas | 150 do PED-0008 | liberadas |

As 310 peças voltam ao estoque pronto no passo 2 e **ficam lá** depois da exclusão: elas
foram produzidas de verdade, o que era falso era a venda. Se você quiser que o estoque
pronto reflita só o que existe fisicamente, isso é assunto da contagem física, não da
exclusão.

---

## Antes de mexer em nota fiscal: conte o tecido

Isto é o aviso que já estava na investigação e continua valendo, inclusive depois de apagar
os pedidos.

O bug da baixa dupla de malha **já está corrigido no código**, o que estanca daqui para
frente. Ele **não devolve** o que foi drenado: o sistema mostra 13,413 kg de malha preta
quando a aritmética diz que o galpão deveria ter cerca de **312 kg**. Não existe ajuste de
inventário na tela (`editar_insumo` não toca saldo nem custo médio), então o caminho é
pesar o que existe e lançar a diferença.

**Apagar notas agora seria o pior dos mundos:** o saldo, que já está baixo demais, ficaria
ainda mais baixo.

## MALHA-02: corrigir, não apagar

Os 40 kg dela produziram **216 peças reais** — é produção verdadeira, não teste. O que está
errado é o cadastro (preço e cor), e as duas correções não têm tela hoje. Ou entra a feature
de ajuste com justificativa, ou é acerto no banco, registrado no trabalho.

---

## Depois de executar, me diga

Com os dois pedidos fora, os números do financeiro mudam — e o **Passo 6** (caixa contra
competência, CMV) é escrito em cima deles. Se você apagar antes do Passo 6, eu uso os
números novos; se apagar depois, eu refaço a conferência. Qualquer uma das ordens serve,
só preciso saber qual foi.
