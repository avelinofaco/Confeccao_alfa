import { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Pencil, Trash2, X } from 'lucide-react';
import api from '../../services/api';
import { useToast } from '../feedback/useToast';
import { useConfirm } from '../feedback/useConfirm';
import { mensagemDeErro } from '../feedback/mensagemErro';
import { formatarMoeda, formatarQuantidade } from '../../utils/numeros';
import './cadastros.css';

function dataParaInput(iso) {
  if (!iso) return '';
  return String(iso).slice(0, 10);
}

function dataParaTabela(iso) {
  if (!iso) return '—';
  const [ano, mes, dia] = String(iso).slice(0, 10).split('-');
  return ano && mes && dia ? `${dia}/${mes}/${ano}` : '—';
}

/**
 * Histórico de notas fiscais / entradas de estoque, com edição e estorno.
 * @param {{ insumos: object[], refreshKey: number, onAlterado: () => void }} props
 */
export function PainelEntradasInsumo({ insumos, refreshKey, onAlterado }) {
  const toast = useToast();
  const { confirmar } = useConfirm();
  const [entradas, setEntradas] = useState([]);
  const [carregando, setCarregando] = useState(false);
  const [aberta, setAberta] = useState(false);
  const [editando, setEditando] = useState(null);
  const [form, setForm] = useState({
    numero_nota_fiscal: '',
    fornecedor: '',
    quantidade: '',
    valor_total: '',
    data_entrada: '',
  });
  const [salvando, setSalvando] = useState(false);

  const mapaInsumos = new Map(insumos.map((i) => [i.id_insumo, i]));

  const carregar = useCallback(async () => {
    try {
      setCarregando(true);
      const { data } = await api.get('/camisetas/insumos/entradas/');
      setEntradas((data || []).slice().reverse());
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível carregar o histórico de entradas.'));
    } finally {
      setCarregando(false);
    }
  }, [toast]);

  useEffect(() => {
    carregar();
  }, [carregar, refreshKey]);

  const abrirEdicao = (ent) => {
    setEditando(ent);
    setForm({
      numero_nota_fiscal: ent.numero_nota_fiscal || '',
      fornecedor: ent.fornecedor || '',
      quantidade: String(ent.quantidade ?? ''),
      valor_total: String(ent.valor_total ?? ''),
      data_entrada: dataParaInput(ent.data_entrada),
    });
  };

  const salvarEdicao = async (e) => {
    e.preventDefault();
    const qtd = Number(form.quantidade);
    const val = Number(form.valor_total);
    if (!Number.isFinite(qtd) || qtd <= 0) {
      toast.aviso('Informe uma quantidade maior que zero.');
      return;
    }
    if (!Number.isFinite(val) || val < 0) {
      toast.aviso('Informe um valor total válido.');
      return;
    }
    try {
      setSalvando(true);
      await api.put(`/camisetas/insumos/entradas/${editando.id_entrada}`, {
        numero_nota_fiscal: form.numero_nota_fiscal.trim() || null,
        fornecedor: form.fornecedor.trim() || null,
        quantidade: qtd,
        valor_total: val,
        data_entrada: form.data_entrada || null,
      });
      toast.sucesso('Lançamento atualizado e saldo recalculado.');
      setEditando(null);
      await carregar();
      onAlterado?.();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível atualizar o lançamento.'));
    } finally {
      setSalvando(false);
    }
  };

  const excluir = async (ent) => {
    const insumo = mapaInsumos.get(ent.id_insumo);
    const ok = await confirmar({
      titulo: `Estornar lançamento #${ent.id_entrada}?`,
      mensagem: `Remover a entrada de ${ent.quantidade} (${formatarMoeda(ent.valor_total)}) de ${insumo?.codigo || 'insumo'}? A quantidade será descontada do saldo atual e o valor sairá do financeiro.`,
      textoConfirmar: 'Estornar',
      perigo: true,
    });
    if (!ok) return;
    try {
      await api.delete(`/camisetas/insumos/entradas/${ent.id_entrada}`);
      toast.sucesso('Lançamento estornado.');
      await carregar();
      onAlterado?.();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível estornar o lançamento.'));
    }
  };

  return (
    <section className="card-estoque-tabela" style={{ marginTop: '24px' }}>
      <div
        className="filtros-estoque-bar"
        style={{ cursor: 'pointer', justifyContent: 'space-between', alignItems: 'center' }}
        onClick={() => setAberta((v) => !v)}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: '1.05rem', color: '#1e293b' }}>
            Histórico de Lançamentos / Notas ({entradas.length})
          </h2>
          <p style={{ margin: '4px 0 0', fontSize: '0.85rem', color: '#64748b' }}>
            Edite ou estorne notas lançadas com quantidade, valor ou data incorretos.
          </p>
        </div>
        <button type="button" className="btn-editar-insumo">
          {aberta ? 'Ocultar' : 'Mostrar lançamentos'}
        </button>
      </div>

      {aberta && (
        <div className="table-responsive">
          <table className="estoque-table">
            <thead>
              <tr>
                <th scope="col">Data</th>
                <th scope="col">Insumo</th>
                <th scope="col">NF / Fornecedor</th>
                <th scope="col">Uso na Produção</th>
                <th scope="col" style={{ textAlign: 'right' }}>Quantidade</th>
                <th scope="col" style={{ textAlign: 'right' }}>Valor Total</th>
                <th scope="col" style={{ textAlign: 'right' }}>Unitário</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              {carregando ? (
                <tr><td colSpan="8" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>Carregando lançamentos...</td></tr>
              ) : entradas.length === 0 ? (
                <tr><td colSpan="8" style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>Nenhum lançamento registrado.</td></tr>
              ) : (
                entradas.map((ent) => {
                  const ins = mapaInsumos.get(ent.id_insumo);
                  const qtd = Number(ent.quantidade || 0);
                  const val = Number(ent.valor_total || 0);
                  const unit = qtd > 0 ? val / qtd : 0;
                  return (
                    <tr key={ent.id_entrada}>
                      <td>{dataParaTabela(ent.data_entrada)}</td>
                      <td>
                        <strong className="codigo-insumo-destaque">{ins?.codigo || `#${ent.id_insumo}`}</strong>
                        {ins ? <span style={{ display: 'block', fontSize: '0.78rem', color: '#64748b' }}>{ins.tipo_malha_ou_aviamento}</span> : null}
                      </td>
                      <td>
                        <span>{ent.numero_nota_fiscal || '—'}</span>
                        {ent.fornecedor ? <span style={{ display: 'block', fontSize: '0.78rem', color: '#64748b' }}>{ent.fornecedor}</span> : null}
                      </td>
                      <td>
                        {ent.usos_producao?.length > 0 ? (
                          <span style={{ fontSize: '0.78rem', color: '#0369a1', fontWeight: 600 }}>
                            {ent.usos_producao.join(' · ')}
                          </span>
                        ) : (
                          <span style={{ fontSize: '0.78rem', color: '#64748b' }}>Sem uso em OP</span>
                        )}
                      </td>
                      <td style={{ textAlign: 'right' }}>{formatarQuantidade(qtd, ins?.unidade_medida || '')}</td>
                      <td style={{ textAlign: 'right', fontWeight: 700 }}>{formatarMoeda(val)}</td>
                      <td style={{ textAlign: 'right' }}>{formatarMoeda(unit)}</td>
                      <td className="td-acoes">
                        <div style={{ display: 'flex', gap: '6px' }}>
                          <button type="button" className="btn-editar-insumo" onClick={() => abrirEdicao(ent)} title="Editar lançamento">
                            <Pencil size={13} /> Editar
                          </button>
                          <button type="button" className="btn-excluir-insumo" onClick={() => excluir(ent)} title="Estornar lançamento">
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      )}

      {editando && createPortal(
        <div className="cadastro-modal-fundo" onMouseDown={(e) => { if (e.target === e.currentTarget) setEditando(null); }}>
          <form className="cadastro-modal compacto" onSubmit={salvarEdicao} role="dialog" aria-modal="true" noValidate>
            <header className="cadastro-modal-cabecalho">
              <h2>Editar lançamento #{editando.id_entrada}</h2>
              <button type="button" className="cadastro-btn-icone" onClick={() => setEditando(null)} aria-label="Fechar"><X size={18} /></button>
            </header>
            <div className="cadastro-grid">
              <div className="cadastro-campo">
                <label htmlFor="ent-qtd">Quantidade *</label>
                <input id="ent-qtd" type="number" min="0.001" step="0.001" value={form.quantidade} onChange={(e) => setForm({ ...form, quantidade: e.target.value })} required />
              </div>
              <div className="cadastro-campo">
                <label htmlFor="ent-val">Valor Total (R$) *</label>
                <input id="ent-val" type="number" min="0" step="0.01" value={form.valor_total} onChange={(e) => setForm({ ...form, valor_total: e.target.value })} required />
              </div>
              <div className="cadastro-campo">
                <label htmlFor="ent-data">Data da Nota</label>
                <input id="ent-data" type="date" value={form.data_entrada} onChange={(e) => setForm({ ...form, data_entrada: e.target.value })} />
              </div>
              <div className="cadastro-campo">
                <label htmlFor="ent-nf">Nº Nota Fiscal</label>
                <input id="ent-nf" value={form.numero_nota_fiscal} onChange={(e) => setForm({ ...form, numero_nota_fiscal: e.target.value })} />
              </div>
              <div className="cadastro-campo cadastro-campo-largo">
                <label htmlFor="ent-forn">Fornecedor</label>
                <input id="ent-forn" value={form.fornecedor} onChange={(e) => setForm({ ...form, fornecedor: e.target.value })} />
              </div>
            </div>
            <footer className="cadastro-modal-rodape">
              <button type="button" className="cadastro-btn-secundario" onClick={() => setEditando(null)} disabled={salvando}>Cancelar</button>
              <button type="submit" className="cadastro-btn-primario" disabled={salvando}>{salvando ? 'Salvando...' : 'Salvar alteração'}</button>
            </footer>
          </form>
        </div>,
        document.body
      )}
    </section>
  );
}
