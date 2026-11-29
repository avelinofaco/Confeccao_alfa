import { Layers } from 'lucide-react';
import { formatarPecas, formatarPecasPorKg, formatarPesoCurto } from '../../utils/numeros';
import { descreverDesvio } from '../../utils/rendimento';
import './producao.css';

/**
 * Quadro de rendimento por malha e por tipo, em lugar de eleger um único vencedor.
 *
 * O card do Dashboard dizia "tecido de maior rendimento" comparando oito códigos que têm
 * o mesmo tipo comercial — o tecido contra ele mesmo. Quem decide compra precisa do quadro
 * inteiro: qual cor rende mais, em quantos quilos aquilo foi medido, e o desvio contra a
 * previsão. Um número só não sustenta decisão nenhuma.
 */
function Tabela({ titulo, legenda, linhas, rotuloDaChave }) {
  if (linhas.length === 0) return null;
  return (
    <div className="quadro-rendimento-tabela">
      <h4>{titulo}</h4>
      <p className="quadro-rendimento-legenda">{legenda}</p>
      <div className="quadro-rendimento-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">{rotuloDaChave}</th>
              <th scope="col">Enfestado</th>
              <th scope="col">Peças</th>
              <th scope="col">Rendimento</th>
            </tr>
          </thead>
          <tbody>
            {linhas.map((linha) => (
              <tr key={linha.chave}>
                <td>
                  <strong>{linha.codigo || linha.tipo || linha.chave}</strong>
                  {linha.cor ? <span className="quadro-rendimento-cor"> · {linha.cor}</span> : null}
                </td>
                <td>{formatarPesoCurto(linha.peso_kg)}</td>
                <td>{formatarPecas(linha.pecas)}</td>
                <td className="quadro-rendimento-valor">
                  {linha.rendimento_pecas_kg == null ? '—' : formatarPecasPorKg(linha.rendimento_pecas_kg)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function QuadroRendimento({ apuracao }) {
  if (!apuracao) return null;

  const semMedicao = apuracao.rendimento_apurado_pecas_kg == null;

  return (
    <section className="quadro-rendimento" aria-label="Rendimento têxtil por malha e por tipo">
      <h2>
        <Layers size={20} color="#2563eb" aria-hidden="true" />
        Rendimento têxtil apurado
      </h2>

      {semMedicao ? (
        <p className="quadro-rendimento-legenda">
          Nenhuma linha de enfesto com corte registrado. O quadro se preenche a partir do primeiro corte.
        </p>
      ) : (
        <>
          <div className="quadro-rendimento-resumo">
            <div>
              <span>Apurado no período</span>
              <strong>{formatarPecasPorKg(apuracao.rendimento_apurado_pecas_kg)}</strong>
              <small>
                {formatarPesoCurto(apuracao.peso_enfestado_kg)} · {formatarPecas(apuracao.pecas_cortadas)}
              </small>
            </div>
            <div>
              <span>Teórico das OPs</span>
              <strong>
                {apuracao.rendimento_teorico_pecas_kg == null
                  ? '—'
                  : formatarPecasPorKg(apuracao.rendimento_teorico_pecas_kg)}
              </strong>
              <small>previsão gravada na abertura · {formatarPecas(apuracao.pecas_previstas)}</small>
            </div>
            <div>
              <span>Desvio</span>
              <strong>{descreverDesvio(apuracao.desvio_rendimento_percentual)}</strong>
              <small>apurado contra previsto, ponderado por quilo</small>
            </div>
          </div>

          <Tabela
            titulo="Por rolo de malha"
            legenda="Cada linha de enfesto conta para o seu próprio rolo — uma OP de várias cores tem vários pesos."
            linhas={apuracao.por_malha || []}
            rotuloDaChave="Malha"
          />

          <Tabela
            titulo="Por tipo de malha"
            legenda={
              (apuracao.tipos_de_malha_comparados || 0) < 2
                ? 'Só um tipo cadastrado: sem base de comparação entre tipos. Compare pela linha de cima, por rolo.'
                : 'Agrupado pelo tipo comercial, somando todas as cores.'
            }
            linhas={apuracao.por_tipo || []}
            rotuloDaChave="Tipo"
          />
        </>
      )}
    </section>
  );
}

export default QuadroRendimento;
