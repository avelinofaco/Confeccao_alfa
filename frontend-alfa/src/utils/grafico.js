/**
 * Marcas do eixo de valor dos gráficos.
 *
 * Por que existe: o Recharts, deixado por conta própria, escolhe marcas igualmente
 * espaçadas em valores quaisquer — 0, 1.600, 3.200, 4.900, 6.500. Com um formatador que
 * arredonda para milhar, o eixo imprime "0k, 2k, 3k, 5k, 6k": parece escala quebrada,
 * sem 1k nem 4k, quando na verdade só os rótulos estão arredondados. Fixando as marcas em
 * valores redondos, o rótulo volta a ser exato e o gráfico volta a ser citável como dado.
 */

/** Passos "redondos" aceitáveis dentro de uma década: 1, 2, 2,5, 5 e 10. */
const PASSOS_REDONDOS = [1, 2, 2.5, 5, 10];

const EIXO_VAZIO = [0, 1];
const QUANTIDADE_PADRAO_DE_MARCAS = 5;

/** Arredonda o passo bruto para cima, até o próximo valor redondo da mesma década. */
const passoRedondo = (bruto) => {
  const decada = 10 ** Math.floor(Math.log10(bruto));
  const normalizado = bruto / decada;
  const passo = PASSOS_REDONDOS.find((candidato) => normalizado <= candidato) ?? 10;
  return passo * decada;
};

/**
 * Marcas de 0 até cobrir `valorMaximo`, todas múltiplas de um mesmo passo redondo.
 *
 * Série sem movimento (zero, nulo ou negativo) devolve um domínio mínimo válido: um eixo
 * de 0 a 0 faz o Recharts desenhar uma grade sem referência nenhuma.
 */
export const marcasDoEixo = (valorMaximo, quantidadeDeMarcas = QUANTIDADE_PADRAO_DE_MARCAS) => {
  const maximo = Number(valorMaximo);
  if (!Number.isFinite(maximo) || maximo <= 0) return [...EIXO_VAZIO];

  const passo = passoRedondo(maximo / Math.max(1, quantidadeDeMarcas));
  const total = Math.ceil(maximo / passo);
  // Índice × passo em vez de somar em laço: somar acumula erro de ponto flutuante e
  // devolveria marcas como 4000.0000000000005, que não são redondas na hora de formatar.
  return Array.from({ length: total + 1 }, (_, i) => i * passo);
};

/** Maior valor entre as séries informadas, para alimentar `marcasDoEixo`. */
export const maiorValorDasSeries = (dados, chaves) =>
  (dados || []).reduce(
    (maior, linha) => chaves.reduce((parcial, chave) => Math.max(parcial, Number(linha?.[chave]) || 0), maior),
    0,
  );
