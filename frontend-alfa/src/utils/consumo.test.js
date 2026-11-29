/**
 * Testes da leitura do consumo previsto e do custo da malha. Rode com `npm test`.
 *
 * A tela mostrava "Previsão Teórica: 100 un." e mais nada. De onde saíram as 100 peças
 * ninguém sabia: o parâmetro que as calculou mora no cadastro do modelo e pode ter sido
 * editado depois. Agora a OP guarda o parâmetro do dia, e quando não guardou — OP aberta
 * antes da coluna existir — a tela diz a faixa que o dado permite afirmar, marcada como
 * inferida, em vez de um número de aparência exata.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { SEM_CONSUMO_REGISTRADO, descreverConsumoPrevisto, descreverCustoDaMalha } from './consumo.js';

describe('descreverConsumoPrevisto', () => {
  it('com instantâneo, mostra o parâmetro gravado na abertura', () => {
    const texto = descreverConsumoPrevisto({ consumo_teorico_kg_peca: '0.2000' });

    assert.equal(texto, '0,2000 kg/peça');
  });

  it('sem instantâneo, mostra a faixa e diz que é inferida', () => {
    const texto = descreverConsumoPrevisto({
      consumo_teorico_kg_peca: null,
      consumo_inferido_minimo: '0.19972',
      consumo_inferido_maximo: '0.20000',
    });

    assert.equal(texto, '0,19972–0,20000 kg/peça (inferido)');
  });

  it('o instantâneo tem precedência sobre a faixa', () => {
    const texto = descreverConsumoPrevisto({
      consumo_teorico_kg_peca: '0.1800',
      consumo_inferido_minimo: '0.19972',
      consumo_inferido_maximo: '0.20000',
    });

    assert.equal(texto, '0,1800 kg/peça');
  });

  it('sem nenhum dos dois, não inventa número', () => {
    assert.equal(descreverConsumoPrevisto({}), SEM_CONSUMO_REGISTRADO);
    assert.equal(descreverConsumoPrevisto(null), SEM_CONSUMO_REGISTRADO);
    assert.equal(descreverConsumoPrevisto({ consumo_inferido_minimo: '0.19972' }), SEM_CONSUMO_REGISTRADO);
  });
});

describe('descreverCustoDaMalha', () => {
  // `Intl` com `style: 'currency'` separa "R$" do número com espaço indivisível (U+00A0),
  // que não é o espaço do teclado. Escrito como `\u00a0` de propósito: um espaço comum aqui
  // faz a asserção falhar com duas strings de aparência idêntica.
  it('formata em reais', () => {
    assert.equal(descreverCustoDaMalha({ custo_malha_total: '1325.00' }), 'R$\u00a01.325,00');
  });

  it('sem preço gravado, fica vazio em vez de R$ 0,00', () => {
    assert.equal(descreverCustoDaMalha({ custo_malha_total: null }), '');
    assert.equal(descreverCustoDaMalha({}), '');
    assert.equal(descreverCustoDaMalha(null), '');
  });

  it('custo zero é um custo, e aparece', () => {
    assert.equal(descreverCustoDaMalha({ custo_malha_total: '0.00' }), 'R$\u00a00,00');
  });
});
