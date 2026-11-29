/**
 * Leitura do log de bloqueios por falta de material.
 *
 * Dois eventos que a tela não pode somar nem confundir:
 *
 * - **bloqueio**: o sistema impediu. Malha sem saldo no enfesto não tem como prosseguir.
 * - **aviso assumido**: o sistema avisou e o gestor seguiu — aviamento insuficiente é
 *   contornável, e o retorno em intervalo implausível também.
 *
 * "Quantas vezes se decidiu produzir sabendo da falta" é um indicador tão informativo
 * quanto "quantas vezes o sistema impediu", desde que os dois apareçam separados.
 */
export const TIPO_BLOQUEIO = 'BLOQUEIO';
export const TIPO_AVISO = 'AVISO_CONFIRMADO';

const ROTULOS_DE_OPERACAO = {
  ABERTURA_OP: 'Abertura de OP',
  ENVIO_FACCAO: 'Envio para facção',
  RETORNO_FACCAO: 'Retorno da facção',
};

const ROTULOS_DE_TIPO = {
  [TIPO_BLOQUEIO]: 'Impediu',
  [TIPO_AVISO]: 'Avisou e seguiu',
};

/** Nome da operação em palavras; código desconhecido volta como veio, sem sumir. */
export const rotuloDaOperacao = (operacao) => ROTULOS_DE_OPERACAO[operacao] || operacao || '—';

export const rotuloDoTipo = (tipo) => ROTULOS_DE_TIPO[tipo] || tipo || '—';

/** Classe do estado visual do registro. */
export const estadoDoTipo = (tipo) => (tipo === TIPO_AVISO ? 'aviso' : 'bloqueio');

/** "29/11/2026 15:42" ou '' quando o log não trouxe o momento. */
export const formatarMomento = (momento) => {
  if (!momento) return '';
  const data = new Date(momento);
  if (Number.isNaN(data.getTime())) return '';
  return data.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
};
