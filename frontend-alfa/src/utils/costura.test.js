/**
 * Testes da leitura do prazo da costura externa. Rode com `npm test`.
 *
 * A tela mostrava "Em costura" e nada mais: não dizia há quantos dias, nem se a oficina
 * tinha passado do prazo prometido — o prazo não existia como campo. Com ele, a frase tem
 * de distinguir três situações que não podem se confundir: sem prazo informado, dentro do
 * prazo, e atrasada.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { SEM_PRAZO, descreverPrazo, etiquetaDoPrazo } from './costura.js';

describe('descreverPrazo', () => {
  it('conta os dias em costura', () => {
    assert.equal(descreverPrazo({ dias_em_costura: 5, atraso_em_dias: 0 }), '5 dias em costura · no prazo');
  });

  it('um dia é singular', () => {
    assert.equal(descreverPrazo({ dias_em_costura: 1, atraso_em_dias: 0 }), '1 dia em costura · no prazo');
  });

  it('mesmo dia não é "0 dias"', () => {
    assert.equal(descreverPrazo({ dias_em_costura: 0, atraso_em_dias: 0 }), 'no mesmo dia · no prazo');
  });

  it('atraso aparece em dias e com a palavra', () => {
    assert.equal(descreverPrazo({ dias_em_costura: 9, atraso_em_dias: 2 }), '9 dias em costura · 2 dias de atraso');
  });

  it('sem prazo prometido, não afirma nada sobre atraso', () => {
    assert.equal(descreverPrazo({ dias_em_costura: 4, atraso_em_dias: null }), '4 dias em costura · prazo não informado');
  });

  it('sem nenhum dado, não inventa', () => {
    assert.equal(descreverPrazo({}), SEM_PRAZO);
    assert.equal(descreverPrazo(null), SEM_PRAZO);
  });
});

describe('etiquetaDoPrazo', () => {
  it('atrasada ganha o estado de alerta', () => {
    assert.deepEqual(etiquetaDoPrazo({ atrasada: true, atraso_em_dias: 3 }), { estado: 'atrasada', texto: '3 dias de atraso' });
  });

  it('no prazo, com prazo informado', () => {
    assert.deepEqual(etiquetaDoPrazo({ atrasada: false, atraso_em_dias: 0 }), { estado: 'no-prazo', texto: 'No prazo' });
  });

  it('sem prazo informado é um terceiro estado, não "no prazo"', () => {
    assert.deepEqual(etiquetaDoPrazo({ atraso_em_dias: null }), { estado: 'sem-prazo', texto: 'Sem prazo' });
  });
});
