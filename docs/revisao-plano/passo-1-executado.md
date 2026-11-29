# Passo 1 executado — telas, rótulos e validação de entrada

**Branch:** `fix/correcoes-plano-passo1`, saída da `main` (`66b863e`)
**Verificação:** 346 testes no backend, 52 no frontend, build do Vite e `oxlint` sem erro novo
**Base:** o parecer em [verificacao-plano.md](verificacao-plano.md)

Os prints serão refeitos, então as telas podiam mudar de texto livremente. O que segue é o
que entrou, com o teste que prova cada coisa.

## Itens do plano fechados

### 1.1 — A frase do lucro apurado mentalmente saiu

`DashboardCamisetas.jsx`. O subtítulo do gráfico financeiro agora descreve o que o gráfico
mostra e diz onde está o resultado consolidado, em vez de afirmar que o gestor apura o
lucro de cabeça — afirmação que o próprio módulo de financeiro desmentia.

### 3.4 — Esgotado deixou de ser confundido com crítico

Backend (`routers/camisetas/dashboard.py`): a contagem única `saldo_atual <= estoque_minimo`
virou três, em `_estados_do_estoque`. `estoque_critico_quantidade` continua existindo, agora
como a soma dos três, então **o número de destaque do card não muda** — o que muda é que
ele passa a vir quebrado em `insumos_esgotados`, `insumos_criticos` e
`insumos_saldo_negativo`.

Frontend: `utils/estoque.js` traz `estadoDoInsumo` (negativo / esgotado / crítico / normal)
e `resumirEstadoDoEstoque`, que monta a frase do card. A expressão "antes da ruptura" só
aparece quando *todos* os alertas ainda têm saldo — é o único caso em que ela é verdadeira.
A tabela de Estoque saiu do ternário encadeado para um mapa de estado → etiqueta e ganhou
o estado `Esgotado`, preenchido em vez de tracejado, para o peso visual acompanhar a
gravidade.

Testes: `tests/test_estoque_estados.py` (5 casos) e `utils/estoque.test.js` (13 casos). Um
deles existe só para travar a regressão: com insumo esgotado, a frase **não** pode conter
"antes da ruptura".

### 4.2 — O campo de peso ganhou faixa e um exemplo que não engana

O placeholder era `Ex.: 12.500`, que em pt-BR se lê como doze mil e quinhentos quilos.
Agora é `Ex.: 12.5 (doze quilos e meio)`, o campo tem `max`, e o limite é a constante
`PESO_ENFESTO_MAXIMO_KG = 500`, declarada nos dois lados: `utils/producao.js` para avisar
antes de enviar e `schemas/camisetas_sku.py` para garantir no servidor. A mensagem de erro
diz qual linha estourou e explica o decimal com ponto.

O limite é folga de mais de seis vezes sobre a linha de enfesto mais pesada da operação
real (80 kg de uma cor só) e ainda barra um dígito a mais. Testes:
`utils/producao.test.js` (6 casos) e `tests/test_validacao_faixas.py`.

Um efeito colateral útil: `utils/producao.js` importava `'./numeros'` sem extensão. O Vite
resolvia, o runner de teste do Node não — era por isso que o módulo nunca tinha tido teste.
Com a extensão explícita, as regras do enfesto passaram a ser testáveis.

### 4.3 — O eixo do gráfico tem marcas redondas, e cada barra tem valor

O diagnóstico do plano estava errado na causa: a escala sempre foi linear. O que produzia
"R$ 0k, 2k, 3k, 5k, 6k" era o formatador `(val / 1000).toFixed(0)` arredondando marcas que
o Recharts havia escolhido em valores não redondos (0, 1.600, 3.200, 4.900, 6.500).

Correção: `utils/grafico.js` com `marcasDoEixo`, que fixa as marcas em múltiplos de um
passo redondo (1, 2, 2,5, 5 ou 10 × potência de dez) cobrindo o maior valor da série. Com
isso o rótulo volta a ser exato, e passa a mostrar o valor inteiro em pt-BR
(`formatarMoedaCurta`, "R$ 20.688") em vez de abreviar em "k". Série sem movimento devolve
um domínio mínimo válido, senão o Recharts desenha grade sem referência.

Cada barra ganhou `LabelList` com o valor — mês sem movimento fica sem rótulo, senão a
faixa de zeros vira uma fileira de "R$ 0". Sem isso, ler o gráfico fora da tela exigia
medir a altura das barras em pixels, que foi como o diagnóstico original teve de trabalhar.

Testes: `utils/grafico.test.js` (6 casos) e `utils/numeros.test.js` (4 casos novos). Um
deles trava exatamente o sintoma: nenhuma marca pode repetir depois de arredondada para
milhar.

### 4.4 — A numeração de tela saiu dos 13 pontos

Sete títulos de tela (Pedidos, Ficha Técnica, Estoque, Corte, Costura, Produtos Prontos,
Financeiro) e seis rótulos de atalho no Dashboard. A numeração dos atalhos conflitava com a
dos títulos — atalho "5. Corte & Rendimento" contra página "6. Tela de Corte" —, então eram
dois roteiros de demonstração já dessincronizados.

Também saíram do título do Financeiro as siglas que prometiam mais do que o módulo entrega
hoje: "DRE Mensal" virou "apuração mensal", porque enquanto o item 2.5 não for feito aquilo
não é uma DRE (ver abaixo).

**Numeração de passo ficou**, de propósito: as etapas do Onboarding ("1. Família da Peça")
e a do assistente da ficha técnica ("1. Selecionar Insumo do Estoque") são sequência real
de preenchimento, não roteiro de tela.

### 2.3 — Parte do card, o resto depende do Passo 2

O título do card era "Tecido de Maior Rendimento / Lucro" e o card nunca mostrou lucro:
mostra nome de malha e rendimento. O "/ Lucro" saiu.

O rótulo "Rendimento Real Apurado" **continua lá por ora**: separar teórico, apurado e
desvio exige o cálculo agregado, que é o Passo 2. Trocar o rótulo agora, sem o número
certo atrás, só mudaria o texto de um valor que continua sendo média não ponderada de um
tipo de malha só.

### Lacuna L4 — Faixa nos campos que alimentam os indicadores

`CamisetaInsumoCreate` passou a recusar `saldo_atual`, `estoque_minimo` e
`preco_custo_medio` negativos. A faixa ficou no schema de **criação**, não na base
compartilhada com a resposta: a resposta precisa continuar serializando saldo negativo, que
existe no banco quando falta lançar uma nota — barrar ali esconderia justamente o caso que
tem de aparecer.

O corpo antigo de abertura de OP (`peso_malha_enviado_kg`) ganhou a mesma faixa do corpo
novo, para não ser porta de entrada do que o outro recusa.

Vale ser explícito sobre o limite disto, e está escrito na docstring do schema: **nenhuma
faixa pega custo plausível e errado.** R$ 4,00/kg numa malha de R$ 40,00 passa por qualquer
validação. Para esse caso o que falta é o item 1.4, ajuste de custo médio com justificativa
gravada — e, antes dele, a decisão do Passo 0.

## O que não foi tocado, e por quê

| Item | Motivo |
| --- | --- |
| Passo 0 (consulta das OPs) | Não roda daqui: o `.env` local tem `DATABASE_URL` vazio e o `dev.db` é banco de rascunho com 2 OPs. Precisa de você |
| 1.3 e 1.4 | Dependem da decisão do Passo 0 sobre o que é registro de teste |
| 2.1, 2.2, 2.4, 2.5, 2.6, 3.1, 3.2, 3.3, 3.5, 5.1 | Passos 2 a 7 do parecer |

## A consulta do Passo 0

No banco da nuvem, com acesso de leitura:

```sql
SELECT op.codigo_op,
       op.id_modelo,
       m.nome_modelo,
       m.consumo_tecido_kg       AS consumo_atual_do_modelo,
       op.peso_malha_enviado_kg,
       op.pecas_planejadas,
       op.pecas_reais_cortadas,
       ROUND(op.peso_malha_enviado_kg / NULLIF(op.pecas_planejadas, 0), 5)
                                 AS consumo_implicito_na_previsao,
       op.criado_em
FROM camisetas_ordens_producao op
JOIN camisetas_modelos m ON m.id_modelo = op.id_modelo
ORDER BY op.id_op;
```

O que ela decide: **se as cinco OPs forem do mesmo modelo**, houve mudança de parâmetro
durante a operação e o item 2.1 tem um achado para o trabalho — e aí o consumo implícito é
um intervalo, não um valor, porque `pecas_planejadas` é truncado com `int()`. **Se forem de
modelos diferentes**, não houve mudança nenhuma: eram dois modelos com consumos diferentes,
e o parágrafo que o plano quer escrever é falso.

Na mesma ida, para o item 1.4:

```sql
SELECT codigo, tipo_malha_ou_aviamento, cor, saldo_atual, preco_custo_medio
FROM camisetas_insumos
WHERE categoria = 'ROLO_TECIDO'
ORDER BY preco_custo_medio;
```
