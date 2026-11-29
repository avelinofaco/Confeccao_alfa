/**
 * Leitura dos dois regimes do mês.
 *
 * A tela mostrava um resultado só, montado de peças de regimes diferentes: receita pela
 * **entrega** menos as **compras** do mês. Compra de material não é custo do período — é
 * troca de dinheiro por estoque. Em novembro de 2026 isso dava prejuízo num mês em que tudo
 * o que se produziu foi vendido com margem, porque metade da malha comprada está no galpão.
 *
 * Agora são dois resultados com nomes próprios, e esta é a parte que explica a diferença em
 * palavras — número sozinho não ensina a diferença entre caixa e competência.
 */
import { formatarMoeda } from './numeros.js';

const numeroFinito = (valor) => {
  if (valor === null || valor === undefined || valor === '') return null;
  const n = Number(valor);
  return Number.isFinite(n) ? n : null;
};

const plural = (quantidade, singular, plural_) => `${quantidade} ${quantidade === 1 ? singular : plural_}`;

/**
 * Por que o CMV deste mês não fecha, ou '' quando fecha.
 *
 * OP sem instantâneo de preço não entra na conta: o custo daquele enfesto não é
 * reconstruível, porque o preço de hoje já mudou com as notas que entraram depois. Melhor
 * dizer que falta do que apresentar um custo parcial como se fosse o do mês.
 */
export const avisoDoCmv = (dre) => {
  if (!dre || dre.cmv_completo !== false) return '';
  const ops = numeroFinito(dre.ops_sem_instantaneo) ?? 0;
  const remessas = numeroFinito(dre.remessas_sem_instantaneo) ?? 0;
  const partes = [];
  if (ops > 0) partes.push(`${plural(ops, 'OP sem', 'OPs sem')} o preço da malha gravado`);
  if (remessas > 0) partes.push(`${plural(remessas, 'remessa sem', 'remessas sem')} o custo dos aviamentos`);
  if (partes.length === 0) return 'CMV incompleto para este mês.';
  return `CMV incompleto: ${partes.join(' e ')}. O custo real do mês é maior do que o apurado aqui.`;
};

export const NAO_APURAVEL = 'não apurável';

/**
 * Resultado de competência, ou "não apurável" quando o CMV do mês está incompleto.
 *
 * Com OP sem instantâneo de preço, o CMV entra menor do que foi — e um resultado calculado
 * sobre custo faltante é um número alto que parece lucro. Os componentes conhecidos
 * continuam na tela; só o total é recusado, porque total é o que se cita.
 */
export const textoDoResultadoDeCompetencia = (dre) => {
  if (!dre || dre.cmv_completo === false) return NAO_APURAVEL;
  const resultado = numeroFinito(dre.competencia_resultado);
  return resultado === null ? NAO_APURAVEL : formatarMoeda(resultado);
};

/** Classe do total de competência: cinza quando o sistema recusa apurar. */
export const classeDoResultadoDeCompetencia = (dre) => {
  if (!dre || dre.cmv_completo === false) return 'dre-valor-cinza';
  return Number(dre.competencia_resultado) >= 0 ? 'dre-valor-verde' : 'dre-valor-vermelho';
};

/** Frase que explica a diferença entre os dois resultados, ou '' quando são iguais. */
export const explicarDiferenca = (dre) => {
  const caixa = numeroFinito(dre?.caixa_resultado);
  const competencia = numeroFinito(dre?.competencia_resultado);
  if (caixa === null || competencia === null || dre?.cmv_completo === false) return '';
  const diferenca = competencia - caixa;
  if (diferenca === 0) return 'Os dois regimes coincidem neste mês.';
  const sentido = diferenca > 0
    ? 'o mês comprou material que ainda não foi consumido, e compra de estoque não é custo do período'
    : 'o mês consumiu material comprado antes, que já saiu do caixa em outro mês';
  return `Diferença de ${formatarMoeda(Math.abs(diferenca))}: ${sentido}.`;
};
