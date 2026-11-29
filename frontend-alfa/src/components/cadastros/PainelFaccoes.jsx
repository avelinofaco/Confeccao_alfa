import { useCallback, useEffect, useState } from 'react';
import { Building2, Pencil, Trash2 } from 'lucide-react';
import api from '../../services/api';
import { useToast } from '../feedback/useToast';
import { useConfirm } from '../feedback/useConfirm';
import { mensagemDeErro } from '../feedback/mensagemErro';
import { formatarPecas } from '../../utils/numeros';
import './cadastros.css';

const FORM_VAZIO = { id_faccao: null, nome: '', telefone_whatsapp: '', ativo: true };

/** "120 enviadas · 117 voltaram · 3 de perda" — ou o que ainda não tem. */
function resumoDaFaccao(faccao) {
  if (!faccao.remessas) return 'Nenhuma remessa registrada';
  const partes = [
    `${faccao.remessas} remessa(s)`,
    `${formatarPecas(faccao.pecas_enviadas)} enviadas`,
    `${formatarPecas(faccao.pecas_retornadas)} voltaram`,
  ];
  if (faccao.perdas_pecas > 0) partes.push(`${formatarPecas(faccao.perdas_pecas)} de perda`);
  return partes.join(' · ');
}

/**
 * Cadastro de facções, com o que cada oficina produziu.
 *
 * O nome da facção era digitado em cada remessa: "Joao" e "João" eram parceiros distintos,
 * e não havia como responder quantas peças passaram por uma oficina e quantas voltaram. O
 * resumo de cada linha é o indicador que a entidade tornou possível.
 */
export function PainelFaccoes({ onAlterado }) {
  const toast = useToast();
  const confirmar = useConfirm();
  const [faccoes, setFaccoes] = useState([]);
  const [form, setForm] = useState(FORM_VAZIO);
  const [salvando, setSalvando] = useState(false);

  const carregar = useCallback(async () => {
    try {
      const { data } = await api.get('/camisetas/faccoes/', { params: { incluir_inativas: true } });
      setFaccoes(data);
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível carregar as facções.'));
    }
  }, [toast]);

  useEffect(() => {
    carregar();
  }, [carregar]);

  const recarregar = () => {
    carregar();
    if (onAlterado) onAlterado();
  };

  const salvar = async (e) => {
    e.preventDefault();
    if (form.nome.trim().length < 2) {
      toast.aviso('Informe o nome da facção.');
      return;
    }
    const corpo = {
      nome: form.nome.trim(),
      telefone_whatsapp: form.telefone_whatsapp.trim() || null,
      ativo: form.ativo,
    };
    try {
      setSalvando(true);
      if (form.id_faccao) await api.put(`/camisetas/faccoes/${form.id_faccao}`, corpo);
      else await api.post('/camisetas/faccoes/', corpo);
      toast.sucesso(`Facção ${corpo.nome} salva.`);
      setForm(FORM_VAZIO);
      recarregar();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível salvar a facção.'));
    } finally {
      setSalvando(false);
    }
  };

  const inativar = async (faccao) => {
    try {
      await api.put(`/camisetas/faccoes/${faccao.id_faccao}`, {
        nome: faccao.nome, telefone_whatsapp: faccao.telefone_whatsapp, ativo: false,
      });
      toast.sucesso(`Facção ${faccao.nome} inativada.`);
      recarregar();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível inativar a facção.'));
    }
  };

  const excluir = async (faccao) => {
    // Facção com histórico não é excluída: o 409 do servidor protege as remessas, e a
    // saída certa é inativar — o nome continua na remessa antiga, e sai das escolhas.
    if (faccao.remessas > 0) {
      const confirmou = await confirmar({
        titulo: 'Facção com histórico',
        mensagem: `${faccao.nome} tem ${faccao.remessas} remessa(s) registrada(s) e não pode ser excluída sem apagar o histórico. Inativar? Ela deixa de aparecer nas escolhas de envio.`,
        textoConfirmar: 'Inativar facção',
      });
      if (confirmou) await inativar(faccao);
      return;
    }
    const confirmou = await confirmar({
      titulo: `Excluir a facção ${faccao.nome}?`,
      mensagem: 'Nenhuma remessa foi enviada para ela; o cadastro será removido.',
      textoConfirmar: 'Excluir',
      perigo: true,
    });
    if (!confirmou) return;
    try {
      await api.delete(`/camisetas/faccoes/${faccao.id_faccao}`);
      toast.sucesso(`Facção ${faccao.nome} excluída.`);
      setForm(FORM_VAZIO);
      recarregar();
    } catch (err) {
      toast.erro(mensagemDeErro(err, 'Não foi possível excluir a facção.'));
    }
  };

  return (
    <section className="painel-cadastro" aria-labelledby="titulo-painel-faccoes">
      <header className="painel-cadastro-cabecalho">
        <h2 id="titulo-painel-faccoes">
          <Building2 size={20} aria-hidden="true" /> Facções parceiras
        </h2>
      </header>

      <form className="painel-cadastro-form" onSubmit={salvar}>
        <div className="cadastro-campo">
          <label htmlFor="faccao-nome">{form.id_faccao ? 'Editando facção' : 'Nova facção'}</label>
          <input id="faccao-nome" value={form.nome} maxLength={150} placeholder="Ex: Facção Estrela"
            onChange={(e) => setForm({ ...form, nome: e.target.value })} />
        </div>
        <div className="cadastro-campo">
          <label htmlFor="faccao-whatsapp">WhatsApp</label>
          <input id="faccao-whatsapp" type="tel" value={form.telefone_whatsapp} placeholder="85999990000"
            onChange={(e) => setForm({ ...form, telefone_whatsapp: e.target.value })} />
        </div>
        {form.id_faccao && (
          <label className="cadastro-campo cadastro-campo-check" htmlFor="faccao-ativa">
            <input id="faccao-ativa" type="checkbox" checked={form.ativo}
              onChange={(e) => setForm({ ...form, ativo: e.target.checked })} />
            Ativa
          </label>
        )}
        <div className="painel-cadastro-form-acoes">
          <button type="submit" className="cadastro-btn primario" disabled={salvando}>
            {form.id_faccao ? 'Salvar alterações' : 'Cadastrar facção'}
          </button>
          {form.id_faccao && (
            <button type="button" className="cadastro-btn secundario" onClick={() => setForm(FORM_VAZIO)}>
              Cancelar
            </button>
          )}
        </div>
      </form>

      {faccoes.length === 0 ? (
        <p className="painel-cadastro-vazio">
          Nenhuma facção cadastrada. A primeira pode ser criada aqui ou no próprio envio de peças.
        </p>
      ) : (
        <ul className="painel-grades-lista">
          {faccoes.map((f) => (
            <li key={f.id_faccao} className="painel-grade-item">
              <div>
                <strong>{f.nome}</strong>
                {!f.ativo && <span className="cadastro-etiqueta inativo">Inativa</span>}
                {f.telefone_whatsapp && (
                  <div className="painel-grade-etiquetas">
                    <span className="cadastro-etiqueta">{f.telefone_whatsapp}</span>
                  </div>
                )}
                <small>{resumoDaFaccao(f)}</small>
              </div>
              <div className="painel-grade-acoes">
                <button type="button" className="cadastro-btn-icone" aria-label={`Editar ${f.nome}`}
                  onClick={() => setForm({
                    id_faccao: f.id_faccao, nome: f.nome,
                    telefone_whatsapp: f.telefone_whatsapp || '', ativo: f.ativo,
                  })}>
                  <Pencil size={16} />
                </button>
                <button type="button" className="cadastro-btn-icone" aria-label={`Excluir ${f.nome}`}
                  onClick={() => excluir(f)}>
                  <Trash2 size={16} />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default PainelFaccoes;
