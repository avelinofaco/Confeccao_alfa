/**
 * Testes da leitura do log de bloqueios. Rode com `npm test`.
 *
 * O ponto sob teste é a separação dos dois tipos. Antes não havia log nenhum; com log,
 * o risco passa a ser apresentar "o sistema impediu" e "o gestor assumiu a falta" com a
 * mesma cara, o que daria um indicador que mistura duas decisões diferentes.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  TIPO_AVISO,
  TIPO_BLOQUEIO,
  estadoDoTipo,
  formatarMomento,
  rotuloDaOperacao,
  rotuloDoTipo,
} from './bloqueios.js';

describe('rótulos do log', () => {
  it('traduz a operação', () => {
    assert.equal(rotuloDaOperacao('ABERTURA_OP'), 'Abertura de OP');
    assert.equal(rotuloDaOperacao('ENVIO_FACCAO'), 'Envio para facção');
  });

  it('código desconhecido aparece como veio, em vez de sumir', () => {
    assert.equal(rotuloDaOperacao('OPERACAO_NOVA'), 'OPERACAO_NOVA');
    assert.equal(rotuloDaOperacao(null), '—');
  });

  it('distingue impedir de avisar', () => {
    assert.equal(rotuloDoTipo(TIPO_BLOQUEIO), 'Impediu');
    assert.equal(rotuloDoTipo(TIPO_AVISO), 'Avisou e seguiu');
    assert.notEqual(estadoDoTipo(TIPO_BLOQUEIO), estadoDoTipo(TIPO_AVISO));
  });
});

describe('formatarMomento', () => {
  it('data e hora em pt-BR', () => {
    const texto = formatarMomento('2026-11-29T18:42:00Z');

    assert.match(texto, /29\/11\/2026/);
  });

  it('sem momento, não imprime "Invalid Date"', () => {
    assert.equal(formatarMomento(null), '');
    assert.equal(formatarMomento('nem data'), '');
  });
});
