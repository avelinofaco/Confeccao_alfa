// Extensão explícita: o Vite resolve sem ela, mas o runner de teste do Node (ESM puro)
// não — e era isso que deixava este módulo sem teste possível.
import { formatarPecasPorKg, formatarPeso } from './numeros.js';

/**
 * Peso máximo de uma linha de enfesto, em kg. Espelha `PESO_ENFESTO_MAXIMO_KG` do backend
 * (`app/schemas/camisetas_sku.py`): aqui para avisar antes de enviar, lá para garantir.
 *
 * É guarda contra erro de digitação. O campo é `type="number"`, então "12.500" digitado
 * no lugar de "12,5" entra como doze mil e quinhentos quilos e vai direto para o
 * rendimento em peças/kg. A linha de enfesto mais pesada da operação real tem 80 kg.
 */
export const PESO_ENFESTO_MAXIMO_KG = 500;

/** Rendimento em peças por kg ("5,50 peças/kg"), ou "—" sem dados. */
export function formatarRendimento(pecas, pesoKg) {
  const peso = Number(pesoKg);
  if (!pecas || !(peso > 0)) return '—';
  return formatarPecasPorKg(pecas / peso);
}

/** Primeiro problema que impede abrir a OP (linha incompleta ou cor repetida), ou ''. */
export function problemasDoEnfesto(linhas) {
  const incompleta = linhas.findIndex((l) => !l.id_cor || !l.id_insumo_tecido || !(parseFloat(l.peso_kg) > 0));
  if (incompleta >= 0) return `Complete a linha ${incompleta + 1}: cor, rolo de malha e peso maior que zero.`;
  const pesada = linhas.findIndex((l) => parseFloat(l.peso_kg) > PESO_ENFESTO_MAXIMO_KG);
  if (pesada >= 0) {
    return `O peso da linha ${pesada + 1} passa do limite de ${formatarPeso(PESO_ENFESTO_MAXIMO_KG)}. `
      + 'Confira a vírgula: este campo usa ponto para decimal, então 12.500 são doze mil e quinhentos quilos.';
  }
  const cores = linhas.map((l) => String(l.id_cor));
  const repetida = cores.findIndex((cor, indice) => cores.indexOf(cor) !== indice);
  if (repetida >= 0) return `A cor da linha ${repetida + 1} já está em outra linha; junte o peso numa linha só.`;
  return '';
}

/** Rolos cujo saldo não cobre o peso somado das linhas que os usam (uma frase por rolo). */
export function faltasDeMalha(linhas, tecidos) {
  const pesoPorRolo = linhas.reduce((mapa, linha) => {
    if (!linha.id_insumo_tecido) return mapa;
    const chave = String(linha.id_insumo_tecido);
    return { ...mapa, [chave]: (mapa[chave] || 0) + (parseFloat(linha.peso_kg) || 0) };
  }, {});
  return Object.entries(pesoPorRolo)
    .map(([idRolo, peso]) => ({ rolo: tecidos.find((t) => String(t.id_insumo) === idRolo), peso }))
    .filter(({ rolo, peso }) => rolo && peso > parseFloat(rolo.saldo_atual || 0))
    .map(({ rolo, peso }) => `O rolo ${rolo.codigo} tem ${formatarPeso(rolo.saldo_atual)} e o enfesto pede ${formatarPeso(peso)}.`);
}

/** "Preto: P20 M10 · Branco: G5" a partir dos itens de uma remessa. */
export function resumoPorCor(itens, campo = 'qtd_enviada') {
  const porCor = itens.reduce((mapa, item) => ({
    ...mapa, [item.nome_cor]: [...(mapa[item.nome_cor] || []), `${item.rotulo}${item[campo] ?? 0}`],
  }), {});
  return Object.entries(porCor).map(([cor, partes]) => `${cor}: ${partes.join(' ')}`).join(' · ');
}
