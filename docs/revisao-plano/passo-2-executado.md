# Passo 2 executado — base de cálculo do rendimento

**Branch:** `fix/correcoes-plano-passo1` (continuação), sem commit
**Verificação:** 367 testes no backend, 59 no frontend, build do Vite e `oxlint` sem erro
**Itens fechados:** 2.2, 2.3 (completo), 2.4 e a lacuna L1

---

## Os três defeitos, e o que entrou no lugar

Os três viviam no mesmo trecho do Dashboard (`_tecido_de_maior_rendimento`).

### Defeito 1 — média de OPs em vez de agregado por massa (item 2.2)

Era `func.avg(rendimento_real_pecas_kg)`: peso igual para um enfesto de 18 kg e um de
140 kg. Com os números reais, isso dá **5,30 peças/kg**; o agregado correto é **5,19**.

Agora é Σ peças ÷ Σ quilos, somados na linha de enfesto. Travado em
`test_media_de_ops_da_outro_numero_e_e_o_errado`, que calcula os dois jeitos sobre a base
real e prova a diferença.

### Defeito 2 — tecido atribuído ao rolo errado (lacuna L1)

O `join` usava `CamisetaOrdemProducao.id_insumo_tecido`, que recebe apenas o **primeiro**
rolo do enfesto (`ordens.py:106`). A OP-2026-0003 tem sete cores e sete rolos: o rendimento
das sete era creditado a um só.

Agora a unidade de medida é a linha de enfesto (`CamisetaOpCor`), cruzada com as peças
cortadas daquela cor (`CamisetaOpCorte` → `CamisetaVariacao.id_cor`). Cada peso vai para o
seu próprio rolo.

### Defeito 3 — teórico apresentado como apurado (item 2.3)

O card rotulava a média de "Rendimento Real Apurado", sem teórico ao lado e sem desvio.

Agora são três números, sempre juntos:

| | |
| --- | --- |
| **Apurado** | Σ peças cortadas ÷ Σ quilos enfestados |
| **Teórico** | Σ `pecas_planejadas` ÷ Σ quilos |
| **Desvio** | apurado contra teórico, em % |

O teórico sai da **previsão gravada em cada OP**, não do parâmetro atual do modelo. É a
única base reproduzível: na base real o modelo 2 foi de 0,180 para 0,200 kg/peça em 25/11,
e a previsão guardada preserva o que valia no dia de cada abertura. Isso entrega metade do
item 2.1 sem precisar da coluna nova — o resto (preço do kg no momento) fica para o Passo 3.

### Item 2.4 — o KPI que comparava o tecido com ele mesmo

O cadastro **já** separa `tipo_malha_ou_aviamento` de `cor`, então não havia nada a separar.
Duas mudanças:

1. Com menos de dois tipos, `tecido_maior_rendimento` volta **nulo** e a tela diz "só um
   tipo de malha cadastrado", informando a malha de maior rendimento — que é o que de fato
   discrimina. Eleger vencedor entre um candidato é comparar o tecido com ele mesmo.
2. Em lugar de um pódio, o **quadro completo** por rolo e por tipo, na tela de Corte e
   Rendimento (`QuadroRendimento.jsx`), que é a opção 3 do plano e a mais informativa para
   quem decide compra.

---

## Números da base real, agora verificados em teste

`test_numeros_da_base_real` e `test_rendimento_por_malha_da_base_real` reproduzem as 14
linhas de enfesto da produção. São estes os números para escrever o trabalho:

| | |
| --- | --- |
| Peso enfestado | 328,000 kg |
| Peças cortadas | 1.703 |
| Peças previstas (soma das OPs) | 1.661 |
| **Rendimento apurado** | **5,19 peças/kg** |
| **Rendimento teórico** | **5,06 peças/kg** |
| **Desvio** | **+2,53%** |

### Atenção: o desvio é positivo

O plano escreveu **−6,6%**, comparando o apurado de 5,19 contra 5,56 — que é 1 ÷ 0,18, o
parâmetro de um modelo que respondeu por 100 das 1.703 peças. Contra a previsão que as OPs
realmente gravaram, o apurado ficou **2,53% acima**: cortou-se mais peça por quilo do que o
planejado. **A direção do achado inverte**, e com ela o parágrafo do trabalho.

Vale junto o alerta que já estava na investigação: três das cinco OPs têm peças reais
exatamente iguais à previsão. Só a OP-0003 (735 contra 700) e a OP-0005 (307 contra 300)
mostram desvio, e os dois são positivos — então o sinal se sustenta nas duas medições
independentes, mas confirme a contagem das outras três antes de usar o número.

### Rendimento por rolo de malha

| Malha | Cor | Enfestado | Peças | Rendimento |
| --- | --- | --- | --- | --- |
| MALHA-02 | *(cadastro contraditório)* | 40,000 kg | 216 | 5,40 |
| MALHA-03 | Azul BB | 20,000 kg | 105 | 5,25 |
| MALHA-07 | Cinza Mescla | 20,000 kg | 105 | 5,25 |
| MALHA-09 | Rosa | 20,000 kg | 105 | 5,25 |
| MALHA-10 | Vermelho | 20,000 kg | 105 | 5,25 |
| MALHA-08 | Marron | 80,000 kg | 417 | 5,21 |
| MALHA-06 | Branco | 60,000 kg | 310 | 5,17 |
| MALHA-01 | Preto | 68,000 kg | 340 | 5,00 |

A MALHA-02 lidera o quadro e é justamente o registro de cadastro quebrado — mais um motivo
para não citar o pódio sem citar a ressalva.

---

## Dois cuidados técnicos que mudam número

**O desvio é calculado sobre as razões brutas, não sobre os valores arredondados.**
Arredondar 5,19207 e 5,06402 para duas casas antes de dividir daria 2,57%; o correto é
**2,53%**. Duas asserções que eu havia escrito antes carregavam esse erro e foram
corrigidas.

**Linha enfestada e ainda não cortada não entra no apurado.** Ela tem peso e zero peça, e
entraria como rendimento zero. O cálculo que vivia na tela de Corte somava o peso dessas
OPs, o que empurrava o "Rendimento Médio Global" para baixo sem avisar — a tela agora
consome a mesma apuração do servidor, uma fonte só para o número.

**OP antiga sem corte por cor continua contando.** Quando `op.cores` está vazio, o peso e
as peças estão na própria OP, e o cálculo usa isso. Ignorá-las esconderia produção real do
indicador — o mesmo tipo de perda silenciosa que este passo existe para corrigir.

---

## O que entrou no código

| Arquivo | Papel |
| --- | --- |
| `backend/app/services/camisetas/rendimento.py` | apuração: agregado, teórico, desvio, quadro por malha e por tipo |
| `backend/app/routers/camisetas/ordens.py` | `GET /camisetas/ordens/rendimento/` com o quadro completo |
| `backend/app/routers/camisetas/dashboard.py` | card passa a vir da apuração; `_tecido_de_maior_rendimento` substituído por `_tipo_de_maior_rendimento` |
| `backend/app/schemas/camisetas.py` | campos novos no card e os schemas do quadro |
| `backend/tests/test_dashboard_rendimento.py` | 15 testes, dos quais 3 fixam os números da base real |
| `frontend-alfa/src/utils/rendimento.js` | texto do desvio e da comparação entre tipos (6 testes) |
| `frontend-alfa/src/components/producao/QuadroRendimento.jsx` | quadro por rolo e por tipo na tela de Corte |
| `frontend-alfa/src/pages/DashboardCamisetas.jsx` | card "Rendimento têxtil apurado" com os três números |

O teste de contrato de rotas (`test_rotas_camisetas.py`) pegou a rota nova e foi atualizado
— ele existe exatamente para que nenhuma rota entre sem ser notada.

---

## Próximo

**Passo 3** — instantâneo do consumo e do preço na OP (item 2.1 completo) junto da lacuna
L3, os dois campos que guardam o mesmo parâmetro de consumo e hoje discordam na base:
a ficha técnica do modelo 2 diz 0,1800 e o `consumo_tecido_kg`, que manda no cálculo, diz
0,2000.
