/**
 * Testes do resumo de estado do estoque. Rode com `npm test`.
 *
 * O caso que originou o módulo: o card dizia "N insumos abaixo do limite de segurança" e
 * contava junto item com saldo 0,000, que já está *em* ruptura. Dois itens esgotados
 * apareciam como dois itens "antes da ruptura" — afirmação que a própria tela de Estoque
 * desmentia.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { SEM_ALERTA_DE_ESTOQUE, estadoDoInsumo, resumirEstadoDoEstoque } from './estoque.js';

describe('estadoDoInsumo', () => {
  it('saldo zero é esgotado, não crítico: já está na ruptura', () => {
    assert.equal(estadoDoInsumo('0.000', '10.000'), 'esgotado');
  });

  it('saldo entre zero e o mínimo é crítico', () => {
    assert.equal(estadoDoInsumo('5.000', '10.000'), 'critico');
  });

  it('saldo exatamente no mínimo ainda é crítico', () => {
    assert.equal(estadoDoInsumo('10.000', '10.000'), 'critico');
  });

  it('saldo acima do mínimo é normal', () => {
    assert.equal(estadoDoInsumo('50.000', '10.000'), 'normal');
  });

  it('saldo negativo tem estado próprio: é nota não lançada', () => {
    assert.equal(estadoDoInsumo('-3.000', '10.000'), 'negativo');
  });

  it('sem mínimo definido, saldo positivo é normal', () => {
    assert.equal(estadoDoInsumo('500.000', '0.000'), 'normal');
  });

  it('campo vazio ou ausente não derruba a linha da tabela', () => {
    assert.equal(estadoDoInsumo(null, null), 'esgotado');
    assert.equal(estadoDoInsumo('', ''), 'esgotado');
  });
});

describe('resumirEstadoDoEstoque', () => {
  it('não chama item esgotado de "antes da ruptura"', () => {
    const resumo = resumirEstadoDoEstoque({ insumos_esgotados: 2, insumos_criticos: 0 });

    assert.match(resumo, /2 esgotados/);
    assert.doesNotMatch(resumo, /antes da ruptura/);
  });

  it('reserva "antes da ruptura" para quem ainda tem saldo', () => {
    const resumo = resumirEstadoDoEstoque({ insumos_esgotados: 0, insumos_criticos: 1 });

    assert.match(resumo, /1 abaixo do mínimo, antes da ruptura/);
  });

  it('separa os estados quando os dois existem', () => {
    const resumo = resumirEstadoDoEstoque({ insumos_esgotados: 2, insumos_criticos: 1 });

    assert.equal(resumo, '2 esgotados · 1 abaixo do mínimo');
  });

  it('põe o saldo negativo na frente, porque é erro de lançamento e não falta de material', () => {
    const resumo = resumirEstadoDoEstoque({ insumos_saldo_negativo: 1, insumos_esgotados: 1 });

    assert.ok(resumo.indexOf('saldo negativo') < resumo.indexOf('esgotado'));
  });

  it('concorda o singular', () => {
    assert.match(resumirEstadoDoEstoque({ insumos_esgotados: 1 }), /^1 esgotado$/);
  });

  it('sem nenhum alerta, diz que não há', () => {
    assert.equal(resumirEstadoDoEstoque({}), SEM_ALERTA_DE_ESTOQUE);
    assert.equal(resumirEstadoDoEstoque(), SEM_ALERTA_DE_ESTOQUE);
  });
});
