/**
 * Leitura dos estados de estoque para a interface.
 *
 * Por que existe: o card do Dashboard somava num número só o insumo com saldo 0,000, o
 * insumo abaixo do mínimo e o de saldo negativo, e chamava o conjunto de "abaixo do limite
 * de segurança". Saldo zero não está antes da ruptura, está nela; saldo negativo não é
 * falta de material, é nota não lançada. São três decisões diferentes para o gestor, então
 * são três estados no texto.
 */

export const SEM_ALERTA_DE_ESTOQUE = 'Nenhum insumo em nível crítico';

/**
 * Estado de um insumo: 'negativo', 'esgotado', 'critico' ou 'normal'.
 *
 * A tabela tratava saldo 0,000 como "Estoque Crítico", o mesmo rótulo de quem ainda tem
 * material. São ações diferentes: esgotado é compra hoje, crítico é compra programada.
 * Saldo ou mínimo ausente conta como zero — linha de tabela não pode quebrar por campo
 * vazio vindo da API.
 */
export const estadoDoInsumo = (saldoAtual, estoqueMinimo) => {
  const saldo = Number.parseFloat(saldoAtual) || 0;
  const minimo = Number.parseFloat(estoqueMinimo) || 0;

  if (saldo < 0) return 'negativo';
  if (saldo === 0) return 'esgotado';
  return saldo <= minimo ? 'critico' : 'normal';
};

const plural = (quantidade, singular, pluralizado) => (quantidade > 1 ? pluralizado : singular);

/**
 * Frase de apoio do card, a partir da quebra que o Dashboard devolve.
 *
 * "Antes da ruptura" só aparece quando *todos* os alertas ainda têm saldo — é o único caso
 * em que a expressão é verdadeira.
 */
export const resumirEstadoDoEstoque = ({
  insumos_esgotados: esgotados = 0,
  insumos_criticos: criticos = 0,
  insumos_saldo_negativo: negativos = 0,
} = {}) => {
  if (criticos > 0 && esgotados === 0 && negativos === 0) {
    return `${criticos} abaixo do mínimo, antes da ruptura`;
  }

  const partes = [];
  if (negativos > 0) partes.push(`${negativos} com saldo negativo`);
  if (esgotados > 0) partes.push(`${esgotados} ${plural(esgotados, 'esgotado', 'esgotados')}`);
  if (criticos > 0) partes.push(`${criticos} abaixo do mínimo`);

  return partes.length > 0 ? partes.join(' · ') : SEM_ALERTA_DE_ESTOQUE;
};
