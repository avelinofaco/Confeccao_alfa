/**
 * Leitura do consumo previsto e do custo da malha de uma OP.
 *
 * A previsão de peças de uma OP vem de um parâmetro — o consumo de malha por peça do
 * modelo — que pode ser editado depois. A OP passou a guardar o parâmetro do dia da
 * abertura; sem isso, "Previsão Teórica: 100 un." era um número sem origem.
 *
 * Nas OPs abertas antes da coluna existir não há instantâneo, e a reconstrução dá uma
 * **faixa**, não um valor: a previsão é truncada (`int()` no servidor), então 140 kg e 700
 * peças significam consumo entre 0,19972 e 0,20000 kg/peça. A faixa aparece marcada como
 * inferida — número de aparência exata no lugar de um intervalo é precisão inventada.
 */
import { formatarMoeda, formatarNumero } from './numeros.js';

export const SEM_CONSUMO_REGISTRADO = '—';

const numeroFinito = (valor) => {
  if (valor === null || valor === undefined || valor === '') return null;
  const n = Number(valor);
  return Number.isFinite(n) ? n : null;
};

// O instantâneo tem as 4 casas da coluna do modelo; a faixa inferida tem 5, porque os
// extremos são razões arredondadas para dentro do intervalo e cortá-los em 4 casas os
// jogaria para fora dele.
const CASAS_DO_INSTANTANEO = 4;
const CASAS_DA_FAIXA = 5;

const emKgPorPeca = (valor, casas) => `${formatarNumero(valor, { min: casas, max: casas })} kg/peça`;

/** "0,2000 kg/peça", "0,19972–0,20000 kg/peça (inferido)" ou "—". */
export const descreverConsumoPrevisto = (op) => {
  const gravado = numeroFinito(op?.consumo_teorico_kg_peca);
  if (gravado !== null) return emKgPorPeca(gravado, CASAS_DO_INSTANTANEO);

  const minimo = numeroFinito(op?.consumo_inferido_minimo);
  const maximo = numeroFinito(op?.consumo_inferido_maximo);
  if (minimo === null || maximo === null) return SEM_CONSUMO_REGISTRADO;

  const faixa = `${formatarNumero(minimo, { min: CASAS_DA_FAIXA, max: CASAS_DA_FAIXA })}–${
    formatarNumero(maximo, { min: CASAS_DA_FAIXA, max: CASAS_DA_FAIXA })}`;
  return `${faixa} kg/peça (inferido)`;
};

/**
 * Custo da malha desta OP pelo preço do kg gravado no enfesto, ou '' se não foi gravado.
 *
 * Vazio e não "R$ 0,00": o servidor devolve nulo quando falta o preço de alguma linha, e
 * zero reais de malha é informação errada, não informação ausente.
 */
export const descreverCustoDaMalha = (op) => {
  const custo = numeroFinito(op?.custo_malha_total);
  return custo === null ? '' : formatarMoeda(custo);
};
