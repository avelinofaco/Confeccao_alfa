/**
 * Testes da leitura dos dois regimes. Rode com `npm test`.
 *
 * Duas honestidades sob teste: o CMV incompleto precisa dizer **o que** falta, e a diferença
 * entre caixa e competência precisa dizer **por que** existe. Sem isso, a tela passa a
 * mostrar dois números diferentes para a mesma pergunta e quem lê escolhe o que preferir.
 */
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  NAO_APURAVEL,
  avisoDoCmv,
  classeDoResultadoDeCompetencia,
  explicarDiferenca,
  textoDoResultadoDeCompetencia,
} from './financeiro.js';

describe('avisoDoCmv', () => {
  it('mês completo não ganha aviso', () => {
    assert.equal(avisoDoCmv({ cmv_completo: true }), '');
    assert.equal(avisoDoCmv(null), '');
  });

  it('diz quantas OPs e quantas remessas faltam', () => {
    const texto = avisoDoCmv({ cmv_completo: false, ops_sem_instantaneo: 5, remessas_sem_instantaneo: 2 });

    assert.match(texto, /5 OPs sem o preço da malha/);
    assert.match(texto, /2 remessas sem o custo dos aviamentos/);
    assert.match(texto, /maior do que o apurado/);
  });

  it('singular quando é uma só', () => {
    const texto = avisoDoCmv({ cmv_completo: false, ops_sem_instantaneo: 1, remessas_sem_instantaneo: 0 });

    assert.match(texto, /1 OP sem o preço da malha/);
    assert.doesNotMatch(texto, /remessa/);
  });
});

describe('explicarDiferenca', () => {
  it('competência acima do caixa: comprou estoque', () => {
    const texto = explicarDiferenca({ caixa_resultado: '-1000.00', competencia_resultado: '2188.00' });

    assert.match(texto, /3\.188,00/);
    assert.match(texto, /compra de estoque não é custo do período/);
  });

  it('competência abaixo do caixa: consumiu estoque antigo', () => {
    const texto = explicarDiferenca({ caixa_resultado: '500.00', competencia_resultado: '100.00' });

    assert.match(texto, /400,00/);
    assert.match(texto, /comprado antes/);
  });

  it('iguais, diz que coincidem em vez de calar', () => {
    assert.equal(explicarDiferenca({ caixa_resultado: '10.00', competencia_resultado: '10.00' }),
      'Os dois regimes coincidem neste mês.');
  });

  it('sem os dois números, não explica nada', () => {
    assert.equal(explicarDiferenca({ caixa_resultado: '10.00' }), '');
    assert.equal(explicarDiferenca(null), '');
  });
});

describe('textoDoResultadoDeCompetencia', () => {
  it('CMV completo: mostra o valor', () => {
    const texto = textoDoResultadoDeCompetencia({ cmv_completo: true, competencia_resultado: '2188.00' });

    assert.match(texto, /2\.188,00/);
  });

  it('CMV incompleto: recusa o total em vez de mostrar um lucro alto demais', () => {
    assert.equal(
      textoDoResultadoDeCompetencia({ cmv_completo: false, competencia_resultado: '15728.00' }),
      NAO_APURAVEL,
    );
  });

  it('sem dado nenhum, também não apura', () => {
    assert.equal(textoDoResultadoDeCompetencia(null), NAO_APURAVEL);
  });

  it('e aí a diferença entre os regimes também não é afirmada', () => {
    assert.equal(
      explicarDiferenca({ cmv_completo: false, caixa_resultado: '-32925.00', competencia_resultado: '15728.00' }),
      '',
    );
  });
});

describe('classeDoResultadoDeCompetencia', () => {
  it('cinza quando o CMV está incompleto, mesmo com número positivo', () => {
    assert.equal(classeDoResultadoDeCompetencia({ cmv_completo: false, competencia_resultado: '15728.00' }),
      'dre-valor-cinza');
  });

  it('verde no lucro e vermelho no prejuízo', () => {
    assert.equal(classeDoResultadoDeCompetencia({ cmv_completo: true, competencia_resultado: '10.00' }),
      'dre-valor-verde');
    assert.equal(classeDoResultadoDeCompetencia({ cmv_completo: true, competencia_resultado: '-10.00' }),
      'dre-valor-vermelho');
  });
});
