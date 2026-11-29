/**
 * Leitura do rendimento têxtil para a interface.
 *
 * Duas regras de honestidade vivem aqui:
 *
 * 1. Desvio só existe se houver teórico e apurado. Sem os dois, a tela diz que não há
 *    comparação, em vez de mostrar um número sem referência.
 * 2. Com um único tipo de malha cadastrado não existe "tecido de maior rendimento":
 *    existe um tecido. Nesse caso o texto informa a malha de maior rendimento, que é o
 *    que de fato discrimina, e diz explicitamente que só há um tipo.
 */
import { formatarPecasPorKg, formatarPercentual } from './numeros.js';

export const SEM_COMPARACAO = 'Sem corte registrado para comparar';

const numeroFinito = (valor) => {
  if (valor === null || valor === undefined || valor === '') return null;
  const n = Number(valor);
  return Number.isFinite(n) ? n : null;
};

/** "7,6% acima do previsto", "5,0% abaixo do previsto", "igual ao previsto". */
export const descreverDesvio = (desvio) => {
  const n = numeroFinito(desvio);
  if (n === null) return SEM_COMPARACAO;
  if (n === 0) return 'igual ao previsto';
  return `${formatarPercentual(Math.abs(n), 1)} ${n > 0 ? 'acima' : 'abaixo'} do previsto`;
};

const descreverMalha = ({ melhor_malha_codigo: codigo, melhor_malha_cor: cor, melhor_malha_rendimento: rend }) => {
  const identificacao = [codigo, cor].filter(Boolean).join(' · ');
  const comRendimento = numeroFinito(rend) === null ? identificacao : `${identificacao}: ${formatarPecasPorKg(rend)}`;
  return `Só um tipo de malha cadastrado. Maior rendimento por rolo — ${comRendimento}`;
};

/** Frase do card sobre qual tecido rende mais, ou por que a pergunta não se aplica. */
export const descreverComparacaoDeTecido = (cards = {}) => {
  const tipos = numeroFinito(cards.tipos_de_malha_comparados) ?? 0;
  if (tipos === 0) return SEM_COMPARACAO;
  if (tipos === 1) return descreverMalha(cards);

  const rendimento = numeroFinito(cards.rendimento_medio_tecido);
  const valor = rendimento === null ? '' : `: ${formatarPecasPorKg(rendimento)}`;
  return `Maior rendimento entre os ${tipos} tipos — ${cards.tecido_maior_rendimento}${valor}`;
};
