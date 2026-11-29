# Verificação do plano de correções — Confecção Alfa

**Data da verificação:** 29 de novembro de 2026
**Base conferida:** `main`, commit `66b863e` (= `origin/main`) — é a versão de referência deste parecer.
**Também conferida:** `feat/camisetas-design-system`, commit `a87fbe0`, onde o item 4.4 e o 3.4 estão parcialmente resolvidos.
**Método:** leitura do código. Nenhum dado de produção foi consultado — onde o veredito depende dos registros, está dito explicitamente.

## O que difere entre a `main` e a branch de design-system

Checado com `git diff --name-only main..feat/camisetas-design-system`:

- **O backend é byte-idêntico nas duas** (`git diff --name-only … -- backend/` devolve zero arquivos). Todo veredito de backend deste parecer — itens 1.3, 1.4, 2.1, 2.2, 2.4, 2.5, 2.6, 3.1, 3.2, 3.3, parte do 3.4, 5.1 e as lacunas L1 a L4, L6 e L7 — vale igual nas duas.
- A branch só mexe no frontend: cria um design system (tokens, primitivos, tema) e reescreve **duas** telas, Dashboard e Estoque. As demais telas são idênticas.
- `utils/numeros.js` **é idêntico nas duas** — a formatação pt-BR já está na `main` (veio em `b69ee3e`, "unifica a formatacao numerica"). O item 4.1 está resolvido na versão publicada, não só na branch.

Consequência para o plano: ele descreve bem a `main` na maior parte, mas **o item 4.1 já está feito**, e os itens **3.4** e **4.4** são maiores na `main` do que o plano estima. As três correções de diagnóstico (2.1, 2.3, 4.3) valem nas duas branches, porque duas são de backend e a terceira está em código idêntico.

---

## Mapa do código que o plano toca

| Assunto | Arquivo | Pontos-chave |
| --- | --- | --- |
| KPIs do Dashboard | `backend/app/routers/camisetas/dashboard.py` | `_tecido_de_maior_rendimento` (32-49), contagem de críticos (62), cards (80-90) |
| Tela do Dashboard (`main`) | `frontend-alfa/src/pages/DashboardCamisetas.jsx` | título (235), cards (254-301), subtítulo do gráfico (309), eixo Y (342-346), atalhos numerados (376-406) |
| Ordem de produção / rendimento | `backend/app/services/camisetas/ordens.py` | `rendimento` (30-33), `abrir_op` (94-121), `registrar_corte` (154-165), rendimento por cor (182-195) |
| Modelo de dados da OP | `backend/app/models/camisetas.py` | `CamisetaOrdemProducao` (134-157), `CamisetaModelo.consumo_tecido_kg` (26) |
| Enfesto por cor e corte por SKU | `backend/app/models/camisetas_sku.py` | `CamisetaOpCor` (49-62), `CamisetaOpCorte` (65-76) |
| Costura e facção | `backend/app/services/camisetas/costura.py` | `enviar_remessa` (93-120), `registrar_retorno` (162-188) |
| Modelo da remessa | `backend/app/models/camisetas.py` | `CamisetaCosturaFaccao` (160-181), `nome_faccao` texto livre (165) |
| Financeiro | `backend/app/services/camisetas/financeiro.py` | `apurar_mes` (118-187), `apurar_dre_mensal` (283-331), categorias de despesa (42-51) |
| Insumos e custo médio | `backend/app/routers/camisetas/insumos.py` | criação (106-121), entrada e custo médio (123-158), edição que não toca custo (161-164) |
| Estoque na tela (`main`) | `frontend-alfa/src/pages/EstoqueCamisetas.jsx` | título numerado (375), estados do badge (530-537) — só dois estados |
| Formatação numérica | `frontend-alfa/src/utils/numeros.js` | módulo inteiro, pt-BR |
| Entrada de peso | `frontend-alfa/src/components/producao/FormNovaOp.jsx` | campo de peso (148-150) |
| Validação de entrada | `backend/app/schemas/camisetas_sku.py` | `OpCorEntrada.peso_kg` (90-93) |

---

## Veredito item por item

Legenda dos vereditos:

- **JÁ RESOLVIDO** — o código local já faz o que o plano pede.
- **PROCEDE** — confirmado no código, como o plano descreve.
- **PROCEDE, CAUSA ERRADA** — a correção é certa, mas a explicação do plano é falsa. Perigoso: se for para o TCC como está, é erro verificável.
- **PROCEDE, ESFORÇO ERRADO** — confirmado, mas custa mais do que o plano estima.
- **DEPENDE DOS DADOS** — não dá para fechar sem olhar os registros.

### 1.1 — Remover a frase "o lucro líquido é apurado mentalmente"

**PROCEDE.** A string está em `DashboardCamisetas.jsx:309` na `main` (e em `:292` na branch de design-system), literal, dentro do subtítulo do gráfico financeiro. Esforço **P** confirmado: é uma linha de texto, nas duas branches.

O texto substituto proposto está correto de fato: o resultado consolidado existe mesmo no módulo Registro Financeiro (`apurar_dre_mensal`, `financeiro.py:283`). Só não chame esse resultado de "lucro líquido" sem antes resolver o item 2.5 — hoje ele não é.

<!-- item-verificado -->

### 1.3 — Marcar ou remover os registros de teste

**PROCEDE, com duas premissas falsas.**

Primeira: o plano diz que "o campo `legada` já existe nas OPs e está `false` em todas — pode servir de modelo". Não existe. `legada` não é coluna de banco: é campo calculado na resposta, `legada=not op.cores` (`ordens.py:234`), declarado só no schema (`schemas/camisetas.py:229` e `:268`). Não há nenhuma flag persistida para usar como modelo — a opção "marcar" é uma migração nova, não uma cópia de algo existente.

Segunda: a opção "remover" não está disponível pela interface. Três travas, encadeadas:

- `excluir_op` recusa OP que já tenha remessa (`ordens.py:245-249`) — as cinco têm;
- `excluir_remessa` só aceita remessa em "Em Costura Externa" (`costura.py:232`) — todas já retornaram;
- `excluir_insumo` recusa insumo com ficha, entrada ou enfesto vinculado (`services/camisetas/insumos.py:32-40`) — é o caso da MALHA-02.

Ou seja: remover os registros de teste hoje exige acesso direto ao banco. Isso muda o item de "P/M" para "decisão + migração, ou acesso ao banco". Recomendo a flag: é reversível, e é o único caminho que não passa por `UPDATE` manual em produção.

<!-- item-verificado -->

### 1.4 — Corrigir o custo da MALHA-02

**PROCEDE, mas o "o que fazer" é inexequível como está escrito.**

`editar_insumo` tem na própria docstring: "Edição cadastral: não altera saldo nem custo médio" (`insumos.py:161-164`). O custo médio só muda por uma entrada de nota, e aí ele é recalculado como média ponderada (`insumos.py:145-152`) — uma entrada nova **dilui**, não corrige. Não existe tela para corrigir um custo médio errado.

A raiz é anterior: `preco_custo_medio` é digitado livremente na criação do insumo (`insumos.py:114`) e o schema não impõe limite nenhum — `preco_custo_medio: Decimal = Decimal("0.00")`, sem `ge` nem faixa (`schemas/camisetas.py:65`). R$ 4,00/kg passou porque nada barra.

Então "P (minutos)" está errado. São três caminhos, e você precisa escolher um:

1. Tratar como registro de teste e resolver junto com o 1.3 (mais honesto, se for teste mesmo).
2. `UPDATE` direto no banco, registrado no TCC como correção manual de dado.
3. Implementar ajuste de custo médio com justificativa gravada — é o certo para um sistema de gestão, e aproveita o log do item 3.3.

E, nos três casos, acrescentar validação de faixa no schema, senão o próximo erro de digitação entra igual.

<!-- item-verificado -->

### 2.1 — Gravar na OP o instantâneo do consumo teórico

**PROCEDE — e concordo que é o item mais importante. Mas a explicação do plano está errada em dois pontos.**

O que está certo: `abrir_op` lê `modelo.consumo_tecido_kg` no momento da criação e grava só o resultado em `pecas_planejadas` (`ordens.py:101-108`). `CamisetaOrdemProducao` não tem nenhuma coluna de consumo nem de preço (`models/camisetas.py:134-150`). A previsão de uma OP antiga é, de fato, irreproduzível a partir do estado atual.

**Erro 1 — não é a ficha técnica.** O parâmetro que manda no cálculo é `CamisetaModelo.consumo_tecido_kg` (`models/camisetas.py:26`). A linha "Tecido Principal" da ficha técnica é excluída de todos os cálculos: `tipo_insumo != TIPO_TECIDO_PRINCIPAL` em `costura.py:102`, `costura.py:240` e `sugestao_compra.py:337`. Escrever "a ficha técnica registra 0,1800 kg/peça" aponta para o campo errado — e a banca pode abrir a ficha e ver um valor que não é o usado.

**Erro 2 — "o parâmetro mudou durante a operação" não está verificado.** O consumo é por modelo, não global. O próprio seed cria três modelos com consumos diferentes: 0,1800, 0,1750 e 0,2400 (`routers/camisetas/seed.py:99-111`). Se as OPs 0003 a 0005 forem de outro modelo, não houve mudança de parâmetro nenhuma — houve dois modelos distintos, e o "achado" desaparece. **Confira o `id_modelo` das cinco OPs antes de escrever esse parágrafo.** É a checagem de maior risco do plano inteiro: o item 2.1 propõe um parágrafo de resultado em cima dela.

**Ajuste no passo 3.** A reconstrução por inferência não dá um valor, dá um intervalo: `pecas_planejadas` usa `int()`, que trunca (`ordens.py:108`). Previsão de 700 peças com 140 kg significa consumo entre 0,19972 e 0,20000 kg/peça — não exatamente 0,200. Se for para o TCC, vai como intervalo.

O passo 4 (versionar o parâmetro) continua sendo a solução melhor, e com o item 3.3 compartilha a mesma infraestrutura de histórico.

<!-- item-verificado -->

### 2.2 — Rendimento médio ponderado

**PROCEDE, e o defeito é maior do que o plano descreve.** `func.avg(CamisetaOrdemProducao.rendimento_real_pecas_kg)` em `dashboard.py:36` — média aritmética simples, confirmada. A conta do plano fecha: Σpeças 1.703 ÷ Σkg 328,000 = 5,192.

Três agravantes que o plano não viu, todos no mesmo trecho:

1. A média não é de todas as OPs: é das OPs do tipo vencedor, por causa do `group_by` + `order_by desc` + `first()` (`dashboard.py:43-45`). Hoje dá na mesma porque só existe um tipo cadastrado; no dia em que entrar Dry Fit, o card passa a comparar universos diferentes sem avisar.
2. Entra valor já arredondado: `rendimento()` quantiza em duas casas antes de gravar (`ordens.py:33`), e a média é feita sobre o arredondado.
3. **A atribuição por tecido está errada.** O `join` usa `CamisetaOrdemProducao.id_insumo_tecido`, que recebe apenas o primeiro rolo do enfesto (`ordens.py:106`). Numa OP de três cores, o rendimento inteiro é creditado a uma malha só.

Por isso a correção certa não é só trocar a fórmula no card: é calcular a partir de `CamisetaOpCor.peso_kg` cruzado com `CamisetaOpCorte.quantidade`. Esse cálculo por cor **já existe e já funciona** em `ordens.py:182-195` (`_resposta_das_cores`) — só não é usado pelo dashboard. É menos trabalho do que o plano supõe e resolve 2.2 e 2.4 de uma vez.

<!-- item-verificado -->

### 2.3 — Separar rendimento teórico de apurado no card

**PROCEDE, CAUSA ERRADA.** A recomendação (teórico, apurado, desvio) está certa e o rótulo atual é mesmo indefensável. Na `main` ele aparece com a redação exata que o plano cita: `Rendimento Real Apurado: {rendimento_medio_tecido}` em `DashboardCamisetas.jsx:296` (na branch de design-system, `:283`), aplicado a uma média não ponderada de um tipo só.

O card tem ainda um segundo resto de protótipo que o plano não vê: o título é **"Tecido de Maior Rendimento / Lucro"** (`DashboardCamisetas.jsx:289` na `main`), e o card não mostra lucro nenhum — mostra um nome de malha e um rendimento. É da mesma família do item 1.1 e sai na mesma mexida.

Mas a justificativa do plano é falsa. "5.56 é exatamente 1 ÷ 0,18, ou seja, o parâmetro da ficha, não uma medição" — não. O valor vem de `pecas_reais_cortadas / peso_malha_enviado_kg` (`ordens.py:162`), medição real. Ele coincide com 1÷0,18 por aritmética: a previsão de 18 kg a 0,18 é exatamente 100 peças, e 100 ÷ 18 = 5,56. Se o corte saiu igual à previsão — ou se o operador digitou a previsão no campo de peças reais —, apurado e teórico dão o mesmo número.

Isso é afirmação insustentável do tipo que o plano se propõe a eliminar, e no TCC é um erro que a banca checa com uma divisão. Troque a justificativa: o problema é o rótulo e a ausência do desvio, não a origem do número.

<!-- item-verificado -->

### 2.4 — Corrigir o KPI "Tecido de Maior Rendimento"

**PROCEDE, mas a opção 1 já está implementada.** O cadastro **já separa** tipo e cor: `tipo_malha_ou_aviamento` e `cor` são colunas distintas (`models/camisetas.py:48-49`), e o KPI **já agrupa por tipo** (`dashboard.py:43`). Não há nada para separar no cadastro.

O que o plano descreve como problema está certo quanto ao sintoma — oito códigos, um único tipo, o card comparando o tecido com ele mesmo — mas a causa é de dado, não de modelagem. Portanto a opção 1 não é uma tarefa: é um pedido de cadastro para o usuário.

Fica a opção 3 (quadro por código e cor, que é o mais informativo), somada a duas coisas que o plano não pede:

- corrigir a atribuição por tecido (ver 2.2, item 3) — sem isso, qualquer quadro por malha sai errado em OP multicolor;
- fazer o card degradar com honestidade quando houver um tipo só: "tipo único cadastrado, sem base de comparação", em vez de eleger um vencedor.

<!-- item-verificado -->

### 2.5 — Usar CMV em lugar de compras

**PROCEDE, ESFORÇO ERRADO — e o problema é pior do que o plano diz.** Confirmado: `gasto_materiais` é a soma de `CamisetaEntradaInsumo.valor_total` do mês (`financeiro.py:139-145`) e `lucro = faturamento − gasto − outros_custos` (`financeiro.py:173`).

O agravante: o módulo não apresenta isso como caixa. Apresenta como **DRE**, com `margem_bruta` e `margem_liquida_percentual` (`financeiro.py:283-316`). É vocabulário de competência sobre número de caixa — pior do que não ter o indicador, porque dá aparência contábil a uma conta que não é.

Por que não é **M**. Para calcular CMV faltam quatro coisas, e três não existem:

| Ingrediente do CMV | Situação |
| --- | --- |
| Consumo real de malha por peça | **Existe** — `CamisetaOpCor.peso_kg` + `CamisetaOpCorte.quantidade` |
| Custo do kg no momento do consumo | **Não existe** — é o item 2.1 |
| Custo do aviamento no momento da baixa | **Não existe** — a baixa usa o custo médio corrente e não grava nada |
| Ligação da peça entregue com a OP que a produziu | **Não existe** — `CamisetaMovimentoEstoque` não tem coluna de custo |

Então 2.5 é **G**, e depende de 2.1 mais um instantâneo de custo na baixa de aviamento mais custo na movimentação de SKU. A ordem do plano (2.1 antes de 2.5) está certa; o tamanho, não.

Encontrei também uma incoerência que o plano não menciona e que atinge os dois regimes: a apuração usa **três** noções de mês ao mesmo tempo — faturamento por `data_entrega_realizada` em data local (`financeiro.py:121-128`), materiais por `data_entrada` convertida para UTC (`financeiro.py:138-145`) e despesas pelo campo texto `mes_ano`, digitado à mão (`financeiro.py:147-151`). Uma entrada lançada à noite no fim do mês cai em mês diferente do pedido entregue no mesmo dia.

<!-- item-verificado -->

### 2.6 — Lançar despesas operacionais

**PROCEDE, ESFORÇO ERRADO.** O plano classifica como "P (uso, não código)". Metade é uso, metade não.

A parte de uso: o módulo de despesas existe, com oito categorias, inclusive `FACCAO` e `ESTAMPARIA` (`financeiro.py:42-51`), e `criar_despesa` valida categoria, descrição e status (`financeiro.py:204-235`). Lançar aluguel, energia e folha é digitar.

A parte que não é uso: o lançamento automático da facção é impossível hoje. `CamisetaCosturaFaccao` não tem valor por peça nem valor total (`models/camisetas.py:160-181`), e nada em `costura.py` cria despesa. Não é "verificar se gera": **não gera, e não tem de onde gerar** — falta o dado. Automatizar exige coluna nova na remessa mais geração da despesa no retorno. Isso é **M**.

E vale registrar que o plano está certo no mérito: enquanto `total_despesas_operacionais` estiver em zero, a crítica ao cenário manual ("calcula custo sem incluir a mão de obra") se aplica igualmente ao cenário automatizado.

<!-- item-verificado -->

### 3.1 — Criar a entidade Facção

**PROCEDE, integralmente.** `nome_faccao = Column(String(150), nullable=False)` (`models/camisetas.py:165`), preenchido com o texto que vem da requisição, sem normalização nem busca de cadastro (`costura.py:110`). Não existe tabela de facção em `models/`. "Joao" e "João" são mesmo parceiros distintos, e não há como consolidar nada por oficina.

Um atalho que o plano não aproveita: `Colaborador` (`models/equipe.py:8-19`) já tem exatamente a forma necessária — nome, WhatsApp, `ativo`, timestamps. Não reaproveite a tabela (ela é de equipe interna, com controle de presença), mas copie o padrão: cadastro, rota e tela saem por espelhamento, o que encurta o **M**.

A migração do passo 3 tem um detalhe: "Isabel/Socorro" é um valor só para duas pessoas. Decida antes se vira uma facção com duas costureiras ou duas facções — e, se virar duas, a remessa precisa de rateio, o que você não vai querer. Recomendo uma facção.

<!-- item-verificado -->

### 3.2 — Tornar o prazo de retorno mensurável

**PROCEDE.** `data_envio=get_utc_now()` no envio (`costura.py:112`), `data_retorno=get_utc_now()` no retorno (`costura.py:179`). Não existe `data_prevista_retorno` no modelo, e não há nenhuma verificação de intervalo entre os dois — `registrar_retorno` só impede retorno duplicado (`costura.py:167`). Os intervalos de 8 a 81 segundos passam sem nenhum aviso. Confirmado também que o plano está certo ao dizer que isso não se recupera: o dado antigo é o que é.

Dois ajustes nas quatro medidas propostas:

- A medida 3 ("exigir sessões distintas") é forte demais e vai contra o uso real: uma remessa que volta no mesmo dia é normal em facção de bairro. Prefira a 2 (aviso acima de um limite, com confirmação registrada) e deixe o registro dizer que foi confirmado — isso, somado ao item 3.3, dá um indicador auditável em vez de uma trava que o usuário vai contornar.
- Acrescente `data_envio` e `data_retorno` editáveis no lançamento. Hoje as duas são `get_utc_now()` fixas, então quem lança no dia seguinte não tem como registrar a data certa — e é isso, mais do que pressa, que produz lote com intervalo de nove segundos.

<!-- item-verificado -->

### 3.3 — Registrar os bloqueios preventivos

**PROCEDE, e concordo que é o indicador mais defensável do plano. Com uma correção importante e um esforço maior.**

Os dois bloqueios existem: malha sem saldo em `ordens.py:73-78`, aviamento sem saldo em `costura.py:106-108`. Nada é registrado — a única chamada de `logging` do backend inteiro é a criação da primeira conta (`core/bootstrap.py:32`). Não há tabela de auditoria.

**A correção:** os dois bloqueios não são iguais. O de malha é rígido — `ErroNegocio` e fim. O de aviamento é **contornável**: `confirmar_saldo_insuficiente` deixa o envio prosseguir mesmo com falta (`costura.py:106`). Se você contar os dois juntos, o indicador mistura "o sistema impediu" com "o sistema avisou e o usuário seguiu". Separe os dois eventos no log — e isso melhora o indicador, porque "quantas vezes o gestor foi avisado e decidiu assumir a falta" é um achado tão bom quanto o bloqueio puro.

**O esforço:** não é "P/M". É tabela nova, migração, e instrumentação nos dois pontos de `raise` com os campos que o plano lista (data, usuário, operação, insumo, saldo). Com o usuário incluído, precisa também chegar o contexto de autenticação ao serviço. É **M**.

<!-- item-verificado -->

### 3.4 — Distinguir "abaixo do mínimo" de "esgotado"

**PROCEDE no mérito; a frase citada não existe no código.** Não há nenhuma ocorrência de "ruptura" no frontend, em nenhuma das duas branches. O card do dashboard na `main` diz `{n} insumo(s) abaixo do limite de segurança` (`DashboardCamisetas.jsx:278`). Se "antes da ruptura" foi lido na figura, veio de outra versão ou de outro elemento — **cheque a figura antes de citar a frase entre aspas no trabalho.**

O defeito de fundo é de backend e vale nas duas branches: `dashboard.py:62`, `saldo_atual <= estoque_minimo`. Isso junta num número só o esgotado (saldo 0) e o crítico, e o `<=` ainda conta como crítico o item exatamente no mínimo. MALHA-06 e MALHA-08 com saldo 0,000 aparecem como "abaixo do limite de segurança" quando estão em ruptura.

Na tela de Estoque da `main`, há **três** estados: `Negativo — conferir inventário`, `Estoque Crítico` (com `title` "Saldo abaixo ou igual ao estoque mínimo") e `Normal`. Falta só o quarto, `Esgotado` — hoje o saldo zerado cai no mesmo rótulo de quem ainda tem material. O que a `main` não tem, e a branch de design-system tem, é o tile de KPI de insumo crítico.

Os três estados propostos estão certos, e o de saldo negativo (nota não lançada) completa o quadro em quatro. Esforço **P** confirmado.

**Estado: feito.** Backend: `dashboard.py` passou a devolver `insumos_esgotados`, `insumos_criticos` e `insumos_saldo_negativo`, mantendo `estoque_critico_quantidade` como a soma dos três — o número de destaque do card não muda, só passa a vir quebrado. Cobertura em `tests/test_estoque_estados.py` (5 casos, incluindo o saldo exatamente no mínimo e o mínimo zero). Frontend: `utils/estoque.js` com `estadoDoInsumo` e `resumirEstadoDoEstoque`, testados em `utils/estoque.test.js` (13 casos), e a tabela de Estoque passou de ternário encadeado para mapa de estado → etiqueta, com o estado `Esgotado` novo em cor preenchida.

<!-- item-verificado -->

### 3.5 — Verificar o layout em 375 px

**PROCEDE como verificação; o código está mais pronto do que o plano supõe.** Conferi na `main` todos os CSS de página e de componente: **nenhum CSS de página** está sem `@media (max-width: …)`. Os pontos de quebra existentes são 520, 640, 768 e 1024 px — o de 640 cobre 375. O Dashboard tem botão de menu e backdrop para o celular, com `aria-label`.

Dois CSS de componente, porém, não têm ponto de quebra nenhum:

- `src/components/estoque/painelSugestaoCompra.css` — e esse painel fica dentro da tela de Estoque, com tabela, então é o primeiro candidato a estourar a largura em 375 px;
- `src/components/cadastros/cadastros.css`.

Comece a verificação por esses dois.

Então não é "corrigir o que quebrar" partindo do zero: é verificar, corrigir o resíduo e capturar. E a verificação pode ser automatizada — `playwright.config.js` e `tests/e2e/` já estão no projeto; basta um projeto com `viewport: 375×812` para gerar as capturas de forma reproduzível, o que é melhor evidência do que screenshot manual.

<!-- item-verificado -->

### 4.1 — Padronizar o formato numérico em pt-BR

**JÁ RESOLVIDO, inclusive na `main`.** `frontend-alfa/src/utils/numeros.js` é **idêntico** nas duas branches (`git diff … -- src/utils/numeros.js` não devolve nada) e entrou na `main` no commit `b69ee3e`, "fix(frontend): unifica a formatacao numerica". Ele formata tudo com `toLocaleString('pt-BR')` e `Intl.NumberFormat`, e padroniza casas por grandeza exatamente como o plano pede: peso com três (`formatarPeso`), rendimento com duas (`formatarPecasPorKg`), moeda com duas (`formatarMoeda`). `paraCampoNumerico` isola o ponto decimal no único lugar onde ele é correto, o `<input type="number">`.

Mais: o comentário de abertura do módulo descreve **o mesmo bug que o plano relata**, com o mesmo exemplo — "20.000 kg" lido como vinte mil quilos na listagem de Corte e Rendimento, ao lado de um KPI mostrando "20,0 kg". O módulo é importado por 17 páginas e componentes, incluindo todas as telas de camisetas.

Isto é a prova de que as figuras do trabalho são de uma versão anterior. O item sai do plano; sobra só o *placeholder*, que é o 4.2.

<!-- item-verificado -->

### 4.2 — Validar a entrada de peso

**PROCEDE em parte.** `FormNovaOp.jsx` é idêntico nas duas branches. O que o plano pede já está lá, em boa medida: o campo é `type="number" step="0.001" min="0.001"` (`FormNovaOp.jsx:149`), com rótulo "Peso (kg)" ao lado (`:148`), e o backend recusa peso não positivo no schema — `peso_kg: Decimal = Field(..., gt=0)` (`schemas/camisetas_sku.py:93`).

Falta o que o plano identificou de mais concreto: o *placeholder* `Ex.: 12.500`, que em pt-BR se lê como doze mil e quinhentos quilos, e o limite superior. Hoje 12500 kg de malha numa linha de enfesto é aceito pelo schema e pelo campo — e corrompe o rendimento, que é o KPI principal do trabalho.

Então: trocar o *placeholder* por `Ex.: 12,5` (ou `12.5`) e pôr `max` no campo e faixa no schema. Esforço **P** confirmado. Aproveite e aplique a mesma faixa em `preco_custo_medio` (ver 1.4) — é o mesmo defeito, no campo que domina o card de valor investido.

<!-- item-verificado -->

### 4.3 — Corrigir o eixo do gráfico financeiro

**PROCEDE no sintoma, CAUSA ERRADA.** A escala **é** linear: é o `YAxis` do Recharts, sem `ticks` nem `domain` customizados (`DashboardCamisetas.jsx:342-346` na `main`), e o padrão do Recharts é linear. O trecho é equivalente nas duas branches — só mudam as cores, que na branch vêm de tokens.

O "0k, 2k, 3k, 5k, 6k" vem do formatador: `tickFormatter={(val) => R$ ${(val / 1000).toFixed(0)}k}` (`:345`). O Recharts escolhe marcas igualmente espaçadas em valores não redondos — 0, 1.600, 3.200, 4.900, 6.500 — e `toFixed(0)` arredonda cada uma para o milhar mais próximo. O resultado parece escala quebrada e não é: são rótulos arredondados sobre marcas lineares.

Isso importa porque "escala não linear" no TCC é erro que a banca verifica abrindo a tela. O defeito real: rótulo que esconde o valor da marca.

A correção também muda: não é "escala linear com intervalos regulares" (já é), é **fixar marcas em valores redondos** (`ticks` explícito, ou `domain` com `tickCount`) ou dar uma casa decimal ao rótulo. A segunda metade do item está certa e confirmada: não há `LabelList` nenhum no gráfico, então barra nenhuma tem rótulo de valor. Esforço **P**.

<!-- item-verificado -->

### 4.4 — Remover a numeração dos títulos de tela

**PROCEDE, e na `main` é maior do que o plano diz. Com uma afirmação do plano que é falsa.** Na `main` a numeração está em **sete** títulos de tela, não três:

| Tela | Local (`main`) | Título atual |
| --- | --- | --- |
| Pedidos | `PedidoCamisetas.jsx:299` | `2. Cadastro e Entrega de Pedidos do Cliente` |
| Ficha Técnica | `FichaTecnicaCamisetas.jsx:437` | `4. Tela de Ficha Técnica Digital` |
| Estoque | `EstoqueCamisetas.jsx:375` | `5. Gestão de Estoque de Insumos` |
| Corte e Rendimento | `CorteRendimentoCamisetas.jsx:133` | `6. Tela de Corte e Rendimento (Planejamento e Controle - PCP)` |
| Costura e Facções | `CosturaFaccoesCamisetas.jsx:128` | `7. Tela de Costura e Terceirização (Facções)` |
| Produtos Prontos | `ProdutosProntosCamisetas.jsx:133` | `8. Produtos Prontos` |
| Financeiro | `RegistroFinanceiroCamisetas.jsx:301` | `9. Financeiro Real (DRE Mensal, Despesas e Contas a Pagar/Receber)` |

**A afirmação falsa:** o plano diz que "as telas 1, 2, 3 e 8 não existem". Na `main`, as telas **2 e 8 existem e estão numeradas** — Pedidos é a 2 e Produtos Prontos é a 8. Faltam apenas a 1 e a 3. Se isso for para o trabalho, é erro verificável abrindo o menu lateral.

**Mais oito pontos, na mesma figura do Dashboard:** os atalhos de navegação também são numerados (`DashboardCamisetas.jsx:376-406`) — "2. Pedidos de Clientes", "3. Gestão de Insumos", "4. Ficha Técnica", "5. Corte & Rendimento", "6. Registro Financeiro", "7. Costura & Facções". E essa numeração **conflita** com a dos títulos: o atalho diz "5. Corte & Rendimento" e a página diz "6. Tela de Corte"; o atalho diz "6. Registro Financeiro" e a página diz "9. Financeiro Real". São duas numerações incompatíveis no mesmo produto — o que reforça o item em vez de enfraquecê-lo.

**Não remova tudo que tem número.** As etapas de assistente são numeração legítima e devem ficar: `Onboarding.jsx:186-194` ("1. Família da Peça", "2. Funcionalidades & Regras", "3. Esteira de Produção") e `FichaTecnicaCamisetas.jsx:890` ("1. Selecionar Insumo do Estoque"). O que sai é numeração de *tela*, não de *passo*.

Esforço **P** confirmado por ponto, mas são 13 pontos, não quatro. Na branch de design-system, Dashboard e Estoque já estão migrados para `PageHeader` sem número — "Visão geral" e "Estoque de insumos" —, o que reduz a dois títulos e os atalhos.

<!-- item-verificado -->

### 5.1 — Botão de exportar CSV em cada módulo

**PROCEDE integralmente, ESFORÇO ERRADO.** Não existe CSV em lugar nenhum: nem no backend (nenhuma ocorrência de `csv` ou `StreamingResponse` em `app/`), nem no frontend. O que existe é PDF — `utils/pdfPedido.js` e o relatório do financeiro (`RegistroFinanceiroCamisetas.jsx:216-250`) —, que serve para o cliente e não para dado auditável.

São seis módulos, cada um com rota nova no backend e botão na tela, mais a decisão de formato (separador, decimal, codificação — e, em pt-BR, `;` com vírgula decimal, senão o Excel brasileiro abre tudo numa coluna). Isso é **G**, não **M**.

Duas observações sobre a tabela de colunas, que no geral está boa:

- A linha "Linhas de enfesto" é a mais barata das seis: a granularidade já está montada e com rendimento por cor calculado em `_resposta_das_cores` (`ordens.py:182-195`). Comece por ela.
- A linha "Bloqueios" não pode ser feita antes do item 3.3 — a fonte de dados não existe. E a de "Financeiro" não pode trazer CMV antes do 2.5. Como está, a tabela esconde essas duas dependências.

<!-- item-verificado -->

---

## Lacunas

Problemas reais que encontrei no código e que o plano não cobre. Os dois primeiros afetam números que o trabalho usa.

**L1 — Atribuição do rendimento ao tecido errado em OP multicolor.** `CamisetaOrdemProducao.id_insumo_tecido` recebe apenas o primeiro rolo do enfesto (`ordens.py:106`), e é por esse campo que o KPI faz o `join` (`dashboard.py:38`). Numa OP com três cores, o rendimento inteiro é creditado a uma malha só. A base tem 14 linhas de enfesto em 5 OPs, então isso está acontecendo. Qualquer número por malha ou por cor sai errado enquanto o cálculo não vier de `CamisetaOpCor`. Afeta 2.2, 2.4 e a exportação 5.1.

**L2 — Três noções de "mês" na mesma apuração.** Faturamento por `data_entrega_realizada` em data local, materiais por `data_entrada` convertida para UTC, despesas pelo campo texto `mes_ano` digitado à mão (`financeiro.py:121-151`). Uma nota lançada às 22h do dia 30 pode cair no mês seguinte enquanto o pedido entregue no mesmo dia cai no mês corrente. Isso soma-se ao acerto manual que já está pendente na branch `fix/financeiro-data-nf-e-valor-obrigatorio`.

**L3 — Dois campos para o mesmo parâmetro de consumo.** `CamisetaModelo.consumo_tecido_kg` manda nos cálculos; a linha "Tecido Principal" da ficha técnica é editável, aparece na tela e é ignorada por todo o código (`!= TIPO_TECIDO_PRINCIPAL` em três lugares). As duas podem divergir sem nenhum aviso. Como o trabalho apresenta a ficha técnica digital como solução do gargalo do consumo, isso é mais grave para o texto do que para o sistema.

**L4 — Nenhuma validação de faixa nos campos que alimentam os KPIs.** `preco_custo_medio`, `saldo_atual` e `estoque_minimo` entram sem `ge` nem limite (`schemas/camisetas.py:63-65`). O peso tem `gt=0`, e é o único. É a raiz do 1.4, e o plano trata o sintoma (um insumo) em vez da causa.

**L5 — Dois cards calculados e não exibidos.** O backend devolve `estoque_pronto_total` e `total_entregue_acumulado` (`dashboard.py:86-87`) e a tela só mostra três cards (`DashboardCamisetas.jsx:254-301` na `main`; idem na branch). Ou são dois indicadores prontos sendo desperdiçados, ou é código morto. Decidir qual é barato e muda a figura do Dashboard.

**L6 — Datas de envio e retorno não editáveis.** `data_envio` e `data_retorno` são `get_utc_now()` fixos (`costura.py:112` e `:179`). Quem lança no dia seguinte não tem como registrar a data real. Isso é causa direta do que o item 3.2 mediu: os intervalos de segundos são sintoma de falta de campo, não só de pressa.

**L7 — Nenhum teste cobre o cálculo dos cards do dashboard por massa.** Existe `test_dashboard.py`, e a suíte é extensa (38 arquivos). Se 2.2, 2.3 e 2.4 mudarem a fórmula, é ali que a mudança se prova — e é a evidência mais forte que o trabalho pode citar para dizer que o indicador está correto. Nenhum item do plano menciona teste.

---

## Parecer

**O plano faz sentido e está bem direcionado. Não está suficiente — nem como está escrito, é seguro de executar.**

O que ele acerta: a escolha dos alvos. Dos 19 itens, 17 apontam para defeito real e verificável no código. A priorização por impacto no texto, e não por dificuldade, está certa, e a decisão de pôr o instantâneo do consumo (2.1) como item mais importante está certa também. O Bloco 1 antes de recapturar telas é a sequência correta.

O que o torna insuficiente, em quatro frentes:

**1. Cinco afirmações do plano são falsas.** Se forem para o trabalho como estão, são erros que a banca verifica em um minuto:

- **2.1** — "o parâmetro mudou durante a operação". Não verificado, e provavelmente falso: o consumo é por modelo, e as OPs podem ser de modelos diferentes. É o mais sério, porque o plano propõe transformá-lo em parágrafo de resultado do trabalho.
- **2.3** — "5,56 é o parâmetro da ficha, não uma medição". É medição. Coincide por aritmética.
- **4.3** — "escala não linear, faltando 1k e 4k". A escala é linear; os rótulos estão arredondados.
- **4.4** — "as telas 1, 2, 3 e 8 não existem". Na `main`, 2 (Pedidos) e 8 (Produtos Prontos) existem e estão numeradas.
- **3.4** — a frase "abaixo do limite de segurança **antes da ruptura**", citada entre aspas, não existe no código em nenhuma das duas branches.

Nos cinco casos, a correção proposta continua certa. É a explicação que precisa trocar.

**2. Um item já está feito, inclusive na `main`.** O 4.1 (formato pt-BR) está resolvido em `utils/numeros.js` — idêntico nas duas branches, entrou na `main` em `b69ee3e` — e o comentário de abertura do módulo descreve o mesmo bug do "20.000 kg" que o plano relata. O 4.2 e o 3.5 estão parcialmente prontos. E o cadastro já separa tipo e cor, então a opção 1 do 2.4 não é tarefa: é pedido de cadastro ao usuário.

Na direção contrária, dois itens são **maiores** na `main` do que o plano estima: o 4.4 tem 13 pontos de numeração, não quatro, e o 3.4 está inteiro por fazer, porque a tela de Estoque da `main` tem só dois estados. As figuras do trabalho, pela redação dos rótulos, são da `main` — não da branch de design-system.

**3. Quatro esforços estão subestimados, e um item é inexequível como descrito.**

| Item | Plano | Real | Por quê |
| --- | --- | --- | --- |
| 1.4 | P | — | Não há caminho pela interface: `editar_insumo` não toca custo médio. Exige decisão sobre banco ou feature nova |
| 2.5 | M | **G** | Falta custo do kg, custo do aviamento e custo na movimentação de SKU. Depende de 2.1 |
| 2.6 | P (uso) | **M** | A remessa não tem valor: não há de onde gerar a despesa da facção |
| 3.3 | P/M | **M** | Tabela, migração, instrumentação em dois pontos e contexto de usuário |
| 5.1 | M | **G** | Seis módulos, rota mais botão cada, mais formato pt-BR de CSV |

E o 1.3 esconde o mesmo problema: nem OP, nem remessa, nem insumo de teste podem ser excluídos pela API, porque as três exclusões estão travadas por vínculo. "Remover os registros de teste" não é opção disponível hoje.

**4. Faltam sete coisas** — estão em Lacunas acima. As duas que mudam número do trabalho são **L1** (rendimento creditado à malha errada em OP multicolor, o que corrompe qualquer quadro por malha, inclusive o do item 2.4) e **L2** (três noções de mês na mesma apuração). **L3** (dois campos para o consumo) é a que mais atinge o texto, porque é o gargalo que o trabalho diz ter resolvido com a ficha técnica.

### Ordem que eu seguiria

Diferente da do plano, porque três itens do plano dependem de coisas que ele põe depois, e porque uma checagem de dados deve vir antes de tudo.

**Passo 0 — antes de escrever ou tocar em qualquer código.** Rode uma consulta no `id_modelo` das cinco OPs e no `consumo_tecido_kg` de cada modelo. É o que decide se o item 2.1 tem um achado ou um engano, e é meia hora que pode poupar um parágrafo errado no TCC. Na mesma consulta, confirme se MALHA-02 é teste.

**Passo 1 — o que muda a tela sem mudar conta** (1.1, 4.2, 4.3, 4.4, 3.4): tudo P, tudo somando menos de um dia, e é o que libera a recaptura. Acrescente a faixa de validação do L4 junto com o 4.2, que é o mesmo trabalho.

**Passo 2 — a base de cálculo** (L1 + 2.2 + 2.4 + 2.3, na mesma mexida): os quatro vivem no mesmo trecho de `dashboard.py` e reaproveitam `_resposta_das_cores`, que já existe. Feche com teste em `test_dashboard.py` — é a evidência que o trabalho pode citar.

**Passo 3 — o instantâneo** (2.1 + L3): resolva os dois campos de consumo junto, senão você versiona o parâmetro errado.

**Passo 4 — a decisão sobre os dados de teste** (1.3 + 1.4): precisa de você, não de código, e depois do passo 0 você terá a informação para decidir.

**Passo 5 — rastreabilidade** (3.1, 3.2 + L6, 3.3): os três são tabela e campo novos, e o 3.3 aproveita o cadastro do 3.1 para registrar o usuário.

**Passo 6 — financeiro** (2.6, depois 2.5): o 2.6 manual é imediato e já tira o zero das despesas operacionais; o 2.5 fecha o ciclo e depende de tudo acima.

**Passo 7 — exportação** (5.1) e **verificação móvel** (3.5): por último, porque exportam o resultado dos passos anteriores. Comece o 5.1 pelas linhas de enfesto; deixe Bloqueios e Financeiro para o fim, porque dependem de 3.3 e 2.5.

### Duas coisas que eu acrescentaria ao plano

**Item 0 — congelar a versão de onde saem os números.** Fixe a `main` como referência, anote o commit ao lado de cada figura, e recapture tudo da mesma versão. Boa parte dos erros de diagnóstico que apontei vem de misturar versões.

**Item 0-bis — decidir o que fazer com a branch `feat/camisetas-design-system` antes de recapturar.** Essa branch reescreve exatamente as duas telas que o trabalho mais cita, Dashboard e Estoque: outro cabeçalho, outros cards, outro tema, tabela nova, tiles de KPI novos. Se ela entrar na `main` depois da recaptura, as figuras do Dashboard e do Estoque viram lixo e você recaptura duas vezes — que é precisamente o risco que o plano tentou evitar com o Bloco 1, só que numa escala maior do que o Bloco 1 inteiro.

São duas estratégias, e você precisa escolher antes de tirar a primeira captura:

- **Publicar a `main` como está** e recapturar nela, deixando a branch de design-system para depois da entrega. Mais seguro para o prazo; o trabalho mostra a interface que o plano descreve.
- **Integrar a branch primeiro**, aplicar as correções em cima dela e recapturar uma vez só. Dá menos trabalho de captura e uma interface melhor, mas antecipa o merge e, pela memória do projeto, a integração à `main` ainda depende das migrações 003–006 e das variáveis de ambiente no Render.

Em qualquer dos dois casos, note que os itens que a branch já resolve — 4.4 no Dashboard e no Estoque, e os três estados do 3.4 — não precisam ser feitos duas vezes. Vale olhar o que ela já tem antes de reimplementar na `main`.
