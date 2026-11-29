import { useState } from 'react';
import { Send } from 'lucide-react';
import api from '../../services/api';
import { useToast } from '../feedback/useToast';
import { useConfirm } from '../feedback/useConfirm';
import { mensagemDeErro } from '../feedback/mensagemErro';
import { chaveCelula, somarValores, valoresParaLista } from '../../utils/grade';
import { formatarPecas, formatarPercentual, formatarQuantidade } from '../../utils/numeros';
import { dataDeHoje } from '../../utils/datas';
import { GradeQuantidades } from './GradeQuantidades';

const MARGEM_PADRAO = '3.00';
// Valor da opção que abre o campo de nome. Facção nova é cadastrada pelo próprio envio —
// o que não vale é digitar o nome a cada remessa, que era como "Joao" e "João" viravam
// duas oficinas e nenhuma soma fechava.
const NOVA_FACCAO = 'nova';
const descreverFalta = (falta) =>
  `${falta.descricao} (${falta.codigo}): precisa ${formatarQuantidade(falta.necessario, falta.unidade)}, tem ${formatarQuantidade(falta.disponivel, falta.unidade)}`;
const disponiveisDa = (op) => Object.fromEntries(op.cortes.map((c) => [chaveCelula(c.id_cor, c.id_tamanho), c.disponivel]));
const idVariacao = (op, idCor, idTamanho) => op.cortes.find((c) => c.id_cor === idCor && c.id_tamanho === idTamanho)?.id_variacao;

function totalDoEnvio(op, valores, totalLegado) {
  if (!op) return 0;
  return op.legada ? Number(totalLegado) || 0 : somarValores(valores);
}

/** Envio à facção: escolhe a OP e confere a grade cor × tamanho (OP antiga: só o total). */
export function FormEnvioFaccao({ ops, faccoes = [], onEnviado }) {
  const toast = useToast();
  const confirmar = useConfirm();
  const [idOp, setIdOp] = useState('');
  const [idFaccao, setIdFaccao] = useState('');
  const [faccao, setFaccao] = useState('');
  const [margem, setMargem] = useState(MARGEM_PADRAO);
  const [valorPorPeca, setValorPorPeca] = useState('');
  const [dataEnvio, setDataEnvio] = useState('');
  const [prazoRetorno, setPrazoRetorno] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const [valores, setValores] = useState({});
  const [totalLegado, setTotalLegado] = useState('');
  const [salvando, setSalvando] = useState(false);

  const op = ops.find((o) => String(o.id_op) === idOp);
  const cadastrandoFaccao = idFaccao === NOVA_FACCAO;
  const faccaoEscolhida = faccoes.find((f) => String(f.id_faccao) === idFaccao);
  const nomeDaFaccao = cadastrandoFaccao ? faccao.trim() : (faccaoEscolhida?.nome || '');
  const total = totalDoEnvio(op, valores, totalLegado);
  const maximos = op && !op.legada ? disponiveisDa(op) : {};
  const excede = Object.entries(maximos).some(([chave, maximo]) => (Number(valores[chave]) || 0) > maximo);

  const escolherOp = (id) => {
    const alvo = ops.find((o) => String(o.id_op) === id);
    setIdOp(id);
    setValores(alvo && !alvo.legada ? disponiveisDa(alvo) : {});
    setTotalLegado(alvo ? String(alvo.saldo_disponivel_envio) : '');
  };

  const corpo = (confirmarSaldoInsuficiente) => ({
    id_op: op.id_op,
    // Facção do cadastro pelo id; nova, pelo nome — o servidor cadastra e consolida nome
    // equivalente no registro que já existe.
    ...(cadastrandoFaccao ? { nome_faccao: faccao.trim() } : { id_faccao: Number(idFaccao) }),
    margem_seguranca_aviamentos_percentual: parseFloat(margem || MARGEM_PADRAO),
    ...(parseFloat(valorPorPeca) > 0 ? { valor_por_peca: parseFloat(valorPorPeca) } : {}),
    ...(dataEnvio ? { data_envio: dataEnvio } : {}),
    ...(prazoRetorno ? { data_prevista_retorno: prazoRetorno } : {}),
    observacoes,
    confirmar_saldo_insuficiente: confirmarSaldoInsuficiente,
    ...(op.legada
      ? { quantidade_enviada: total }
      : { itens: valoresParaLista(valores).map(({ linha, coluna, quantidade }) => ({ id_variacao: idVariacao(op, linha, coluna), quantidade })) }),
  });

  const enviarComConfirmacao = async () => {
    try {
      return await api.post('/camisetas/costura/enviar', corpo(false));
    } catch (err) {
      const faltas = err.response?.status === 409 ? err.response.data?.detail?.faltas : null;
      if (!faltas) throw err;
      const confirmou = await confirmar({
        titulo: 'Aviamentos insuficientes no estoque',
        mensagem: 'O estoque registrado não cobre este envio. Se o material existe na fábrica, envie mesmo assim: o saldo ficará negativo para você conferir o inventário depois.',
        detalhes: faltas.map(descreverFalta),
        textoConfirmar: 'Enviar mesmo assim',
        textoCancelar: 'Cancelar envio',
        perigo: true, // foco inicial em "Cancelar envio": Enter acidental não deixa estoque negativo
      });
      return confirmou ? api.post('/camisetas/costura/enviar', corpo(true)) : null;
    }
  };

  const limpar = () => {
    setIdOp('');
    setIdFaccao('');
    setFaccao('');
    setValorPorPeca('');
    setDataEnvio('');
    setPrazoRetorno('');
    setObservacoes('');
    setValores({});
    setTotalLegado('');
  };

  const enviar = async (e) => {
    e.preventDefault();
    if (!op || !nomeDaFaccao) { toast.aviso('Escolha a OP e a facção parceira.'); return; }
    if (total <= 0) { toast.aviso('Informe quantas peças vão para a facção.'); return; }
    if (excede || (op.legada && total > op.saldo_disponivel_envio)) {
      toast.aviso('Há quantidades acima do que foi cortado e ainda não enviado.');
      return;
    }
    try {
      setSalvando(true);
      const resposta = await enviarComConfirmacao();
      if (!resposta) return;
      const avisos = resposta.data?.avisos || [];
      toast.sucesso(avisos.length > 0
        ? `Lote de ${formatarPecas(total)} enviado para ${nomeDaFaccao}.`
        : `Lote de ${formatarPecas(total)} enviado para ${nomeDaFaccao}. Aviamentos baixados com margem de ${formatarPercentual(margem || MARGEM_PADRAO, 2)}.`);
      avisos.forEach((aviso) => toast.aviso(aviso));
      limpar();
      onEnviado();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Erro ao registrar a remessa de costura.'));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <form onSubmit={enviar} noValidate>
      <div className="producao-envio-grade">
        <div className="form-group">
          <label htmlFor="envio-op">OP cortada *</label>
          <select id="envio-op" value={idOp} onChange={(e) => escolherOp(e.target.value)}>
            <option value="">{ops.length === 0 ? 'Nenhuma OP com peças para enviar' : 'Selecione a OP…'}</option>
            {ops.map((o) => (
              <option key={o.id_op} value={o.id_op}>[{o.codigo_op}] {o.nome_modelo} — {o.saldo_disponivel_envio} peças para enviar</option>
            ))}
          </select>
        </div>
        <div className="form-group">
          <label htmlFor="envio-faccao">Facção parceira *</label>
          <select id="envio-faccao" value={idFaccao} onChange={(e) => setIdFaccao(e.target.value)}>
            <option value="">{faccoes.length === 0 ? 'Nenhuma facção cadastrada' : 'Selecione a facção…'}</option>
            {faccoes.map((f) => <option key={f.id_faccao} value={f.id_faccao}>{f.nome}</option>)}
            <option value={NOVA_FACCAO}>+ Nova facção…</option>
          </select>
        </div>
        {cadastrandoFaccao && (
          <div className="form-group">
            <label htmlFor="envio-faccao-nome">Nome da nova facção *</label>
            <input id="envio-faccao-nome" type="text" placeholder="Ex.: Facção Estrela" value={faccao}
              onChange={(e) => setFaccao(e.target.value)} />
            <span className="form-help-hint">Fica cadastrada para as próximas remessas.</span>
          </div>
        )}
        <div className="form-group">
          <label htmlFor="envio-margem">Margem de aviamentos (%)</label>
          <input id="envio-margem" type="number" step="0.1" min="0" max="100" value={margem} onChange={(e) => setMargem(e.target.value)} />
        </div>
        <div className="form-group">
          <label htmlFor="envio-valor-peca">Valor da costura por peça (R$)</label>
          {/* Sem este valor o retorno avisa que a despesa de facção não foi gerada — e o
              custo da mão de obra fica fora do resultado do mês, que era o defeito. */}
          <input id="envio-valor-peca" type="number" step="0.01" min="0" placeholder="Ex.: 2.50"
            value={valorPorPeca} onChange={(e) => setValorPorPeca(e.target.value)} />
          <span className="form-help-hint">Gera a despesa de facção quando o lote voltar.</span>
        </div>
        <div className="form-group">
          <label htmlFor="envio-data">Data do envio</label>
          {/* Vazio = hoje. O campo existe porque lançamento no dia seguinte era registrado
              com a data de hoje, e era isso que produzia remessa com prazo de segundos. */}
          <input id="envio-data" type="date" max={dataDeHoje()} value={dataEnvio} onChange={(e) => setDataEnvio(e.target.value)} />
          <span className="form-help-hint">Vazio = hoje.</span>
        </div>
        <div className="form-group">
          <label htmlFor="envio-prazo">Retorno prometido</label>
          <input id="envio-prazo" type="date" min={dataEnvio || dataDeHoje()} value={prazoRetorno}
            onChange={(e) => setPrazoRetorno(e.target.value)} />
          <span className="form-help-hint">É o que permite medir atraso.</span>
        </div>
        {op?.legada && (
          <div className="form-group">
            <label htmlFor="envio-total">Peças enviadas (OP antiga)</label>
            <input id="envio-total" type="number" min="1" max={op.saldo_disponivel_envio} value={totalLegado}
              onChange={(e) => setTotalLegado(e.target.value)} />
          </div>
        )}
      </div>
      {op && !op.legada && (
        <GradeQuantidades
          idPrefixo="envio"
          legenda="Peças enviadas por cor e tamanho"
          linhas={op.cores.map((c) => ({ id: c.id_cor, rotulo: c.nome_cor, hex: c.hex_cor }))}
          colunas={op.tamanhos.map((t) => ({ id: t.id_tamanho, rotulo: t.rotulo }))}
          valores={valores}
          onChange={setValores}
          maximos={maximos}
        />
      )}
      <div className="form-group">
        <label htmlFor="envio-observacoes">Observações / instruções de costura</label>
        <textarea id="envio-observacoes" rows="2" placeholder="Ex.: gola com ribana 1x1, barra 2 agulhas…" value={observacoes}
          onChange={(e) => setObservacoes(e.target.value)} />
      </div>
      <button type="submit" className="btn-acao-rapida" disabled={salvando}>
        <Send size={18} aria-hidden="true" />
        <span>Registrar remessa de {total} peças</span>
      </button>
    </form>
  );
}
