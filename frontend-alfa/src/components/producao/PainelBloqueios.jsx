import { useCallback, useEffect, useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import api from '../../services/api';
import { useToast } from '../feedback/useToast';
import { mensagemDeErro } from '../feedback/mensagemErro';
import { estadoDoTipo, formatarMomento, rotuloDaOperacao, rotuloDoTipo } from '../../utils/bloqueios';
import './producao.css';

const LIMITE_EXIBIDO = 20;

/**
 * Registro das vezes em que o estoque impediu — ou avisou e deixou passar — uma operação.
 *
 * Antes disso nada ficava: o usuário via a mensagem de erro e o evento desaparecia. Os
 * dois totais aparecem separados porque medem decisões diferentes: "o sistema impediu uma
 * produção sem material" e "o gestor foi avisado da falta e decidiu produzir".
 */
export function PainelBloqueios() {
  const toast = useToast();
  const [dados, setDados] = useState(null);

  const carregar = useCallback(async () => {
    try {
      const { data } = await api.get('/camisetas/bloqueios/', { params: { limite: LIMITE_EXIBIDO } });
      setDados(data);
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível carregar o registro de bloqueios.'));
    }
  }, [toast]);

  useEffect(() => {
    carregar();
  }, [carregar]);

  if (!dados) return null;

  const registros = dados.registros || [];

  return (
    <section className="painel-bloqueios" aria-labelledby="titulo-painel-bloqueios">
      <h2 id="titulo-painel-bloqueios">
        <ShieldAlert size={20} color="#b45309" aria-hidden="true" />
        Falta de material: o que o sistema impediu e o que foi assumido
      </h2>

      <div className="painel-bloqueios-totais">
        <div>
          <span>Operações impedidas</span>
          <strong className="bloqueio">{dados.total_bloqueios}</strong>
          <small>sem material, não havia como prosseguir</small>
        </div>
        <div>
          <span>Faltas assumidas</span>
          <strong className="aviso">{dados.total_avisos_confirmados}</strong>
          <small>o sistema avisou e a produção seguiu</small>
        </div>
      </div>

      {registros.length === 0 ? (
        <p className="producao-resumo">
          Nenhum registro: nenhuma operação foi impedida nem seguiu com falta desde que o registro existe.
        </p>
      ) : (
        <ul className="painel-bloqueios-lista">
          {registros.map((r) => (
            <li key={r.id_bloqueio} className={`painel-bloqueio-item ${estadoDoTipo(r.tipo)}`}>
              <div className="painel-bloqueio-cabecalho">
                <span className={`etiqueta-bloqueio ${estadoDoTipo(r.tipo)}`}>{rotuloDoTipo(r.tipo)}</span>
                <strong>{rotuloDaOperacao(r.operacao)}</strong>
                {r.codigo_insumo && <span className="cadastro-etiqueta">{r.codigo_insumo}</span>}
              </div>
              <p>{r.descricao}</p>
              <small>
                {formatarMomento(r.momento)}
                {r.login_usuario ? ` · ${r.login_usuario}` : ''}
              </small>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default PainelBloqueios;
