/**
 * Leitura do prazo da costura externa.
 *
 * Três situações que a tela precisa manter distintas, porque confundi-las é pior do que
 * não mostrar nada:
 *
 * - **sem prazo informado**: a remessa não prometeu data. Não é "no prazo".
 * - **no prazo**: há data prometida e ela não passou.
 * - **atrasada**: passou, e quantos dias.
 *
 * Remessa ainda em costura conta os dias até hoje, e não até o retorno: é enquanto o lote
 * está fora que o atraso pode ser cobrado.
 */
export const SEM_PRAZO = '—';

const numeroFinito = (valor) => {
  if (valor === null || valor === undefined || valor === '') return null;
  const n = Number(valor);
  return Number.isFinite(n) ? n : null;
};

const emDias = (dias) => (dias === 1 ? '1 dia' : `${dias} dias`);

/** "9 dias em costura · 2 dias de atraso", "5 dias em costura · no prazo" ou "—". */
export const descreverPrazo = (remessa) => {
  const dias = numeroFinito(remessa?.dias_em_costura);
  if (dias === null) return SEM_PRAZO;

  const tempo = dias === 0 ? 'no mesmo dia' : `${emDias(dias)} em costura`;
  const atraso = numeroFinito(remessa?.atraso_em_dias);
  if (atraso === null) return `${tempo} · prazo não informado`;
  return `${tempo} · ${atraso > 0 ? `${emDias(atraso)} de atraso` : 'no prazo'}`;
};

/** Estado e texto curtos para a etiqueta da tabela de remessas. */
export const etiquetaDoPrazo = (remessa) => {
  const atraso = numeroFinito(remessa?.atraso_em_dias);
  if (atraso === null) return { estado: 'sem-prazo', texto: 'Sem prazo' };
  if (atraso > 0) return { estado: 'atrasada', texto: `${emDias(atraso)} de atraso` };
  return { estado: 'no-prazo', texto: 'No prazo' };
};
