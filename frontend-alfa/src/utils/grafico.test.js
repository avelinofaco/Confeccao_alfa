/**
 * Testes das marcas do eixo. Rode com `npm test`.
 *
 * O caso que originou o módulo está no primeiro teste: o eixo do gráfico financeiro saía
 * com "R$ 0k, 2k, 3k, 5k, 6k" em linhas de grade igualmente espaçadas. A escala era
 * linear; o que quebrava era o rótulo — o Recharts escolhia marcas em valores não redondos
 * (0, 1.600, 3.200, 4.900, 6.500) e o formatador arredondava cada uma para o milhar mais
 * próximo. O leitor via uma escala com 1k e 4k faltando, e a figura deixava de ser citável.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { marcasDoEixo } from './grafico.js';

describe('marcasDoEixo', () => {
  it('devolve marcas redondas e igualmente espaçadas', () => {
    const marcas = marcasDoEixo(6500);

    assert.deepEqual(marcas, [0, 2000, 4000, 6000, 8000]);
  });

  it('nenhuma marca se repete depois de arredondada para milhar', () => {
    // Era isto que produzia "0k, 2k, 3k, 5k, 6k": marcas distintas com rótulo igual ou
    // com saltos desiguais depois do arredondamento.
    const marcas = marcasDoEixo(6500);
    const emMilhares = marcas.map((v) => Math.round(v / 1000));

    assert.equal(new Set(emMilhares).size, emMilhares.length);
  });

  it('o passo entre as marcas é sempre o mesmo', () => {
    for (const maximo of [300, 6500, 20688, 32925, 1_250_000]) {
      const marcas = marcasDoEixo(maximo);
      const passos = marcas.slice(1).map((v, i) => v - marcas[i]);

      assert.equal(new Set(passos).size, 1, `passo irregular para máximo ${maximo}`);
    }
  });

  it('a última marca cobre o valor máximo da série', () => {
    for (const maximo of [1, 300, 6500, 20688, 32925]) {
      const marcas = marcasDoEixo(maximo);

      assert.ok(marcas[marcas.length - 1] >= maximo, `máximo ${maximo} ficou fora do eixo`);
    }
  });

  it('série sem movimento ainda rende um eixo válido', () => {
    assert.deepEqual(marcasDoEixo(0), [0, 1]);
    assert.deepEqual(marcasDoEixo(null), [0, 1]);
    assert.deepEqual(marcasDoEixo(-5), [0, 1]);
  });

  it('respeita a quantidade de marcas pedida, sem passar de uma a mais', () => {
    assert.ok(marcasDoEixo(6500, 5).length <= 7);
    assert.ok(marcasDoEixo(6500, 3).length <= 5);
  });
});
