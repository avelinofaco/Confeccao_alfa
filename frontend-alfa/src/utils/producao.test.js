/**
 * Testes das regras do enfesto. Rode com `npm test`.
 *
 * O caso que originou o limite de peso: o campo é `type="number"` com placeholder
 * "Ex.: 12.500". Em pt-BR isso se lê como doze mil e quinhentos, e quem digita 12.500
 * querendo 12,5 kg entra com mil vezes o peso real — que vai direto para o rendimento em
 * peças/kg, o indicador principal do sistema. Nada barrava.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { PESO_ENFESTO_MAXIMO_KG, problemasDoEnfesto } from './producao.js';

const linha = (campos = {}) => ({ id_cor: '1', id_insumo_tecido: '7', peso_kg: '20', ...campos });

describe('problemasDoEnfesto', () => {
  it('aceita um enfesto completo', () => {
    assert.equal(problemasDoEnfesto([linha()]), '');
  });

  it('recusa peso acima do limite e diz qual linha', () => {
    const problema = problemasDoEnfesto([linha(), linha({ id_cor: '2', peso_kg: '12500' })]);

    assert.match(problema, /linha 2/);
    assert.match(problema, /500/);
  });

  it('aceita o peso exatamente no limite', () => {
    assert.equal(problemasDoEnfesto([linha({ peso_kg: String(PESO_ENFESTO_MAXIMO_KG) })]), '');
  });

  it('o limite cobre com folga a linha de enfesto mais pesada da operação real (80 kg)', () => {
    assert.ok(PESO_ENFESTO_MAXIMO_KG > 80);
    assert.equal(problemasDoEnfesto([linha({ peso_kg: '80' })]), '');
  });

  it('continua pegando linha incompleta antes de olhar o limite', () => {
    assert.match(problemasDoEnfesto([linha({ peso_kg: '' })]), /Complete a linha 1/);
  });

  it('continua pegando cor repetida', () => {
    const problema = problemasDoEnfesto([linha(), linha({ id_insumo_tecido: '8' })]);

    assert.match(problema, /já está em outra linha/);
  });
});
