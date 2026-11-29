/**
 * Testes da leitura do rendimento. Rode com `npm test`.
 *
 * O card antigo mostrava um número só, rotulado "Rendimento Real Apurado", sem teórico ao
 * lado e sem desvio — e o número era média aritmética dos rendimentos das OPs de um tipo
 * de malha. Apurado e teórico são grandezas diferentes e precisam aparecer juntas, com o
 * desvio dito em palavras, para que ninguém leia um pelo outro.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { SEM_COMPARACAO, descreverComparacaoDeTecido, descreverDesvio } from './rendimento.js';

describe('descreverDesvio', () => {
  it('diz a direção em palavras, não só o sinal', () => {
    assert.equal(descreverDesvio('7.60'), '7,6% acima do previsto');
    assert.equal(descreverDesvio('-5.00'), '5,0% abaixo do previsto');
  });

  it('desvio zero não é "acima" nem "abaixo"', () => {
    assert.equal(descreverDesvio('0'), 'igual ao previsto');
  });

  it('sem apuração, não inventa desvio', () => {
    assert.equal(descreverDesvio(null), SEM_COMPARACAO);
    assert.equal(descreverDesvio(undefined), SEM_COMPARACAO);
    assert.equal(descreverDesvio('abc'), SEM_COMPARACAO);
  });
});

describe('descreverComparacaoDeTecido', () => {
  it('com dois tipos ou mais, nomeia o tipo campeão', () => {
    const texto = descreverComparacaoDeTecido({
      tipos_de_malha_comparados: 2,
      tecido_maior_rendimento: 'Dry Fit',
      rendimento_medio_tecido: '5.75',
    });

    assert.match(texto, /Dry Fit/);
    assert.match(texto, /5,75 peças\/kg/);
  });

  it('com um tipo só, não elege vencedor — informa a malha', () => {
    const texto = descreverComparacaoDeTecido({
      tipos_de_malha_comparados: 1,
      tecido_maior_rendimento: null,
      melhor_malha_codigo: 'MALHA-09',
      melhor_malha_cor: 'Rosa',
      melhor_malha_rendimento: '5.50',
    });

    assert.match(texto, /um tipo de malha/);
    assert.match(texto, /MALHA-09/);
    assert.match(texto, /Rosa/);
    assert.doesNotMatch(texto, /maior rendimento entre os tipos/);
  });

  it('sem corte registrado, diz que não há base', () => {
    assert.equal(descreverComparacaoDeTecido({ tipos_de_malha_comparados: 0 }), SEM_COMPARACAO);
    assert.equal(descreverComparacaoDeTecido(), SEM_COMPARACAO);
  });

  it('malha sem cor cadastrada não imprime separador solto', () => {
    const texto = descreverComparacaoDeTecido({
      tipos_de_malha_comparados: 1,
      melhor_malha_codigo: 'MALHA-99',
      melhor_malha_cor: null,
      melhor_malha_rendimento: '5.00',
    });

    assert.doesNotMatch(texto, /·\s*·|\(\s*\)/);
    assert.match(texto, /MALHA-99/);
  });
});
