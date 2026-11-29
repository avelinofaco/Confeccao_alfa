# Passo 5 executado — facção, prazo e registro dos bloqueios

**Branch:** `fix/correcoes-plano-passo1` (continuação), sem commit
**Verificação:** 420 testes no backend, 83 no frontend, build do Vite e `oxlint` sem erro
**Itens fechados:** 3.1, 3.2 (com a lacuna L6) e 3.3

---

## 3.1 — Facção virou cadastro

`camisetas_faccoes`, espelhando o cadastro de clientes como o parecer recomendou: nome,
nome de busca, WhatsApp, `ativo`. Uma diferença: aqui o **nome de busca é único**.
Consolidar por oficina é o motivo da tabela, e dois cadastros equivalentes desfariam a soma
em silêncio.

A remessa ganhou `id_faccao`. A coluna de texto `nome_faccao` continua, preenchida com o
nome do cadastro — assim nenhuma listagem antiga perde o nome.

**Os dois caminhos de escrita:**

| Entrada | O que acontece |
| --- | --- |
| `id_faccao` (o jeito da tela nova) | liga direto ao cadastro |
| `nome_faccao` (corpo antigo) | procura pelo nome normalizado; acha, reaproveita; não acha, cadastra |

É isso que resolve o "Joao" contra "João": o nome normalizado é o mesmo, então cai no
cadastro que já existe. Enviar para facção inativa é recusado, com o motivo.

O que a tabela tornou possível, e que não existia: **consolidação por oficina** — remessas,
peças enviadas, peças retornadas e perdas, somadas por facção. A perda vem da coluna
`perdas_pecas` e não de "enviadas − retornadas": remessa ainda em costura não tem perda,
tem saldo na oficina, e a subtração a contaria como perda enquanto o lote está fora.

## 3.2 + L6 — prazo mensurável, e as datas que faltavam

Três mudanças:

1. **`data_envio` e `data_retorno` informáveis.** Eram `get_utc_now()` fixos. Quem lança no
   dia seguinte não tinha onde escrever a data certa — e é isso, mais do que pressa, que
   produziu os lotes com intervalo de 8 a 81 segundos na base real.
2. **`data_prevista_retorno`.** O prazo prometido. Sem ele só havia como dizer quanto tempo
   um lote levou, não se atrasou.
3. **Intervalo implausível avisa e pede confirmação** — a medida 2 do plano, não a 3. Abaixo
   de 30 minutos entre enviar e receber, o servidor responde 409 pedindo a data real ou a
   confirmação; confirmado, o evento **fica registrado** no log do item 3.3. Remessa que vai
   e volta no mesmo dia é normal em facção de bairro, então o que se mede aqui é o lote que
   "voltou" em minutos, que mede o lançamento e não a produção.

Um detalhe de data que vale registrar: data informada vale como o **início** daquele dia (a
mesma convenção da nota fiscal), **menos** quando é o mesmo dia do envio — aí o início do
dia cairia antes de a remessa ter saído, e o instante certo é o do lançamento.

A resposta da remessa passou a trazer `dias_em_costura`, `atraso_em_dias` e `atrasada`.
Remessa pendente conta até hoje, não até o retorno: é enquanto o lote está fora que o
atraso pode ser cobrado. Na tela, três estados distintos — **No prazo**, **N dias de
atraso** e **Sem prazo**, porque não ter prometido data não é estar no prazo.

## 3.3 — o registro dos bloqueios, com os dois eventos separados

`camisetas_bloqueios`. Antes disso, a única chamada de `logging` do backend inteiro era a
criação da primeira conta.

O campo `tipo` guarda a correção que o parecer pediu:

| Tipo | Significado | Onde nasce |
| --- | --- | --- |
| `BLOQUEIO` | o sistema impediu | malha sem saldo no enfesto (`_validar_linhas`) · aviamento insuficiente sem confirmação |
| `AVISO_CONFIRMADO` | avisou e o gestor seguiu | aviamento insuficiente com `confirmar_saldo_insuficiente` · retorno com intervalo implausível confirmado |

Somados, dariam um número que mistura duas decisões. Separados, são dois indicadores — e o
segundo, "quantas vezes se decidiu produzir sabendo da falta", é tão informativo quanto o
primeiro. `GET /camisetas/bloqueios/` devolve os dois totais e o log; a tela de Costura
mostra os dois números e os últimos registros, cada um com data, usuário, operação, insumo,
necessário e disponível.

**Uma falta por insumo, não uma por envio:** dois aviamentos em falta no mesmo envio geram
dois registros, porque o indicador conta insumos.

**Ordem de gravação importa.** `registrar_bloqueio` faz `commit`, então é chamado antes de
qualquer alteração pendente — nos dois pontos isso vale: a validação da malha roda antes de
baixar qualquer rolo, e a falta de aviamento é apurada antes de criar a remessa. Está
escrito no módulo, porque é a próxima pessoa que vai precisar saber.

---

## Duas correções de ordem que apareceram no caminho

**Validação estrutural antes do aviso de prazo.** Com o 409 do intervalo na frente,
retornar um SKU que não foi enviado passou a responder "confirme o intervalo" em vez de
"este item não foi enviado nesta remessa" — o aviso escondia a causa real. A validação dos
itens foi movida para antes.

**Instante do banco nunca entra direto em conta.** `DateTime(timezone=True)` preserva o
fuso no PostgreSQL e **não** no SQLite, que devolve o mesmo valor sem `tzinfo`. Subtrair um
instante ingênuo de um com fuso é erro de tipo — e, pior, `astimezone()` num ingênuo assume
o fuso da máquina e erra calado. Todo instante lido do banco passa por `como_utc` antes de
entrar em subtração ou conversão.

---

## O que mudou de contrato

**O retorno imediato agora pede confirmação.** Cinco testes antigos criavam a remessa e
devolviam no mesmo instante; passaram a declarar `confirmar_retorno_imediato`, com o
comentário dizendo por quê. Para quem usa o sistema, é a mudança visível deste passo: o
modal de retorno pergunta antes de registrar um lote que acabou de sair.

**A migração 016 liga o histórico ao cadastro novo.** Cada `nome_faccao` distinto vira um
cadastro, pelo nome normalizado, e as remessas são religadas. A normalização roda em Python
dentro da migração — repetida de propósito em vez de importada da aplicação: migração tem
de continuar fazendo o que fez no dia em que rodou.

Na base real existe **"Isabel/Socorro"**, um valor só para duas pessoas. Fica **uma**
facção, como o parecer recomendou: duas exigiriam rateio da remessa, que ninguém vai querer
manter à mão. Se um dia precisar separar, é cadastro novo e remessa nova, sem reescrever o
passado.

---

## O que entrou no código

| Arquivo | Papel |
| --- | --- |
| `backend/app/models/camisetas_faccoes.py` | `CamisetaFaccao` e `CamisetaBloqueio` |
| `backend/app/services/camisetas/faccoes.py` | cadastro e consolidação por oficina |
| `backend/app/services/camisetas/prazos.py` | dias em costura, atraso, intervalo implausível, `como_utc` |
| `backend/app/services/camisetas/bloqueios.py` | gravação e leitura do log, com os dois tipos |
| `backend/app/services/camisetas/costura.py` | datas informáveis, prazo, aviso de intervalo, facção |
| `backend/app/services/camisetas/ordens.py` | bloqueio de malha passa a ser registrado |
| `backend/app/routers/camisetas/faccoes.py` | CRUD de facção e `GET /camisetas/bloqueios/` |
| `backend/alembic/versions/20261129_016_faccao_prazo_bloqueio.py` | tabelas, colunas e religação do histórico |
| `backend/tests/test_faccoes.py` | 12 testes |
| `backend/tests/test_prazo_e_bloqueios.py` | 19 testes |
| `frontend-alfa/src/utils/costura.js` | texto do prazo e etiqueta de atraso (9 testes) |
| `frontend-alfa/src/utils/bloqueios.js` | rótulos dos dois tipos e do momento (5 testes) |
| `frontend-alfa/src/utils/datas.js` | data de hoje no fuso de quem digita (3 testes) |
| `frontend-alfa/src/components/cadastros/PainelFaccoes.jsx` | cadastro com o resumo de cada oficina |
| `frontend-alfa/src/components/producao/PainelBloqueios.jsx` | os dois totais e o log recente |
| `frontend-alfa/src/components/producao/FormEnvioFaccao.jsx` | facção do cadastro, data do envio, prazo prometido |
| `frontend-alfa/src/components/producao/ModalRetornoFaccao.jsx` | data do retorno e confirmação do intervalo |

De passagem, `utils/datas.js` recolheu a terceira cópia do "hoje em AAAA-MM-DD": as telas
de Estoque e de Pedido passaram a importar de um lugar só. As telas antigas de Comercial e
Equipe ainda montam essa data em **UTC** (`toISOString()`), o que depois das 21h oferece o
dia seguinte — ficam fora deste passo porque são do módulo antigo, mas o defeito é real.

---

## Próximo

**Passo 6 — financeiro** (2.6 e depois 2.5): valor na remessa para gerar a despesa de
facção no retorno, e caixa contra competência em linhas distintas, com CMV do consumo
efetivo. O instantâneo do Passo 3 é o que torna o CMV calculável.

Fica pendente de você a decisão do Passo 4 que depende da base ao vivo: apagar PED-0008 e
PED-0009 na sequência documentada na investigação, com a contagem física do tecido preto
antes de qualquer acerto de nota.
