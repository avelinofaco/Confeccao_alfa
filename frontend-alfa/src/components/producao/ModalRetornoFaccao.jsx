import { useState } from 'react';
import { Plus } from 'lucide-react';
import api from '../../services/api';
import { useToast } from '../feedback/useToast';
import { useConfirm } from '../feedback/useConfirm';
import { mensagemDeErro } from '../feedback/mensagemErro';
import { dataDeHoje } from '../../utils/datas';
import { chaveCelula, somarValores, valoresParaLista } from '../../utils/grade';
import { GradeQuantidades } from './GradeQuantidades';
import { ModalProducao } from './ModalProducao';

const enviadosDa = (remessa) => Object.fromEntries(remessa.itens.map((i) => [chaveCelula(i.id_cor, i.id_tamanho), i.qtd_enviada]));
const coresDosItens = (itens) => itens.reduce(
  (lista, i) => (lista.some((l) => l.id === i.id_cor) ? lista : [...lista, { id: i.id_cor, rotulo: i.nome_cor, hex: i.hex_cor }]), []);

function descreverPerda(perdas) {
  if (perdas > 0) return ` · perda de ${perdas}`;
  return perdas === 0 ? ' · sem perdas' : '';
}

/** Conferência do retorno da facção por cor e tamanho. Remessa antiga: escolhe as cores e distribui o total. */
export function ModalRetornoFaccao({ remessa, modelo, cores, onFechar, onSalvo }) {
  const toast = useToast();
  const confirmar = useConfirm();
  const [valores, setValores] = useState(() => enviadosDa(remessa));
  const [coresLivres, setCoresLivres] = useState([]);
  const [corParaIncluir, setCorParaIncluir] = useState('');
  const [dataRetorno, setDataRetorno] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const [salvando, setSalvando] = useState(false);

  const tamanhos = (modelo?.grade_tamanhos || []).map((t) => ({ id: t.id_tamanho, rotulo: t.rotulo }));
  const linhas = remessa.legada ? coresLivres : coresDosItens(remessa.itens);
  const colunas = remessa.legada ? tamanhos : tamanhos.filter((t) => remessa.itens.some((i) => i.id_tamanho === t.id));
  const enviados = enviadosDa(remessa);
  const maximos = remessa.legada ? {} : Object.fromEntries(
    linhas.flatMap((l) => colunas.map((c) => [chaveCelula(l.id, c.id), enviados[chaveCelula(l.id, c.id)] ?? 0])));
  const retornado = somarValores(valores);
  const perdas = remessa.quantidade_enviada - retornado;

  const incluirCor = () => {
    const cor = cores.find((c) => String(c.id_cor) === corParaIncluir);
    if (!cor || coresLivres.some((l) => l.id === cor.id_cor)) return;
    setCoresLivres((atuais) => [...atuais, { id: cor.id_cor, rotulo: cor.nome, hex: cor.hex }]);
    setCorParaIncluir('');
  };

  const corpo = (confirmarRetornoImediato) => ({
    itens: valoresParaLista(valores).map(({ linha, coluna, quantidade }) => ({ id_cor: linha, id_tamanho: coluna, quantidade })),
    ...(dataRetorno ? { data_retorno: dataRetorno } : {}),
    observacoes,
    confirmar_retorno_imediato: confirmarRetornoImediato,
  });

  /**
   * O servidor recusa (409) retorno com intervalo implausível desde o envio — o padrão de
   * quem lança as duas pontas na mesma sessão. O aviso pede a data real; quem confirma
   * fica registrado no log, que é o que torna o indicador auditável em vez de uma trava.
   */
  const registrarComConfirmacao = async () => {
    const url = `/camisetas/costura/${remessa.id_costura}/retornar`;
    try {
      return await api.put(url, corpo(false));
    } catch (err) {
      const detalhe = err.response?.status === 409 ? err.response.data?.detail : null;
      if (typeof detalhe !== 'string' || !detalhe.includes('minutos')) throw err;
      const confirmou = await confirmar({
        titulo: 'Esta remessa acabou de sair',
        mensagem: detalhe,
        textoConfirmar: 'Registrar assim mesmo',
        textoCancelar: 'Voltar e informar a data',
        perigo: true, // foco inicial em voltar: informar a data certa é quase sempre o certo
      });
      return confirmou ? api.put(url, corpo(true)) : null;
    }
  };

  const salvar = async (e) => {
    e.preventDefault();
    if (retornado > remessa.quantidade_enviada) {
      toast.aviso(`Voltaram ${retornado} peças, mas foram enviadas ${remessa.quantidade_enviada}.`);
      return;
    }
    if (Object.entries(maximos).some(([chave, maximo]) => (Number(valores[chave]) || 0) > maximo)) {
      toast.aviso('Há cor e tamanho com mais peças do que foram enviadas.');
      return;
    }
    try {
      setSalvando(true);
      const resposta = await registrarComConfirmacao();
      if (!resposta) return;
      toast.sucesso(`Retorno conferido: ${retornado} peças lançadas em Produtos Prontos${descreverPerda(perdas)}.`);
      onSalvo();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Erro ao registrar o retorno da facção.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <ModalProducao titulo="Conferir retorno da facção" idTitulo="titulo-retorno-faccao" onFechar={onFechar} largo>
      <p className="producao-resumo">
        {remessa.nome_faccao} · {remessa.codigo_op} · {remessa.nome_modelo} · {remessa.quantidade_enviada} peças enviadas
      </p>
      <form onSubmit={salvar}>
        {remessa.legada && (
          <>
            <p className="producao-aviso">Remessa anterior ao controle por cor e tamanho: informe como as peças voltaram.</p>
            <div className="painel-grade-novo">
              <select aria-label="Cor a incluir" value={corParaIncluir} onChange={(e) => setCorParaIncluir(e.target.value)}>
                <option value="">Incluir cor…</option>
                {cores.map((c) => <option key={c.id_cor} value={c.id_cor}>{c.nome}</option>)}
              </select>
              <button type="button" className="cadastro-btn secundario" onClick={incluirCor} disabled={!corParaIncluir}>
                <Plus size={16} aria-hidden="true" /> Incluir
              </button>
            </div>
          </>
        )}
        {linhas.length > 0 && colunas.length > 0 && (
          <GradeQuantidades idPrefixo="retorno" legenda="Peças que voltaram por cor e tamanho" linhas={linhas} colunas={colunas}
            valores={valores} onChange={setValores} maximos={maximos} />
        )}
        <p className={perdas > 0 ? 'producao-aviso' : 'producao-resumo'} aria-live="polite">
          Voltaram <strong>{retornado}</strong> de {remessa.quantidade_enviada} peças{descreverPerda(perdas)}.
        </p>
        <div className="cadastro-campo">
          <label htmlFor="retorno-data">Data do retorno</label>
          {/* Vazio = hoje. Lote que voltou ontem lançado hoje precisa da data de ontem,
              senão o prazo medido é o do lançamento, não o da oficina. */}
          <input id="retorno-data" type="date" max={dataDeHoje()} value={dataRetorno}
            onChange={(e) => setDataRetorno(e.target.value)} />
          <span className="form-help-hint">Vazio = hoje.</span>
        </div>
        <div className="cadastro-campo">
          <label htmlFor="retorno-observacoes">Observações do controle de qualidade</label>
          <textarea id="retorno-observacoes" rows="2" value={observacoes} onChange={(e) => setObservacoes(e.target.value)} />
        </div>
        <footer className="cadastro-modal-rodape">
          <button type="button" className="cadastro-btn secundario" onClick={onFechar}>Cancelar</button>
          <button type="submit" className="cadastro-btn primario" disabled={salvando}>Confirmar retorno</button>
        </footer>
      </form>
    </ModalProducao>
  );
}
