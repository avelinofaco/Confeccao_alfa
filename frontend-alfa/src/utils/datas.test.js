/**
 * Testes da data de hoje. Rode com `npm test`.
 *
 * O caso que motivou o módulo: 23h30 em Fortaleza (UTC−3) é o dia seguinte em UTC, e o
 * atalho `toISOString()` ofereceria no campo uma data que o servidor recusa por ser futura.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { dataDeHoje } from './datas.js';

describe('dataDeHoje', () => {
  it('usa os componentes locais, não o UTC', () => {
    // 29/11/2026 às 23h30 no horário local da máquina de teste.
    const fimDaNoite = new Date(2026, 10, 29, 23, 30);

    assert.equal(dataDeHoje(fimDaNoite), '2026-11-29');
  });

  it('preenche mês e dia com dois dígitos', () => {
    assert.equal(dataDeHoje(new Date(2026, 0, 5, 12, 0)), '2026-01-05');
  });

  it('sem argumento, devolve o dia corrente no formato do campo', () => {
    assert.match(dataDeHoje(), /^\d{4}-\d{2}-\d{2}$/);
  });
});
