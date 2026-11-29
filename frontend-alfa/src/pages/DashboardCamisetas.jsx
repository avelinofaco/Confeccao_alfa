import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  Shirt, 
  DollarSign, 
  Layers, 
  Package, 
  FileText, 
  ShoppingCart, 
  Scissors, 
  RefreshCw,
  Menu,
  X
} from 'lucide-react';
import {
  BarChart, Bar, LabelList, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts';
import api from '../services/api';
import { useToast } from '../components/feedback/useToast';
import Sidebar from '../components/Sidebar';
import { formatarMoedaCurta, formatarPecas, formatarPecasPorKg, formatarPesoCurto } from '../utils/numeros';
import { resumirEstadoDoEstoque } from '../utils/estoque';
import { descreverComparacaoDeTecido, descreverDesvio } from '../utils/rendimento';
import { maiorValorDasSeries, marcasDoEixo } from '../utils/grafico';
import './DashboardCamisetas.css';

function DashboardCamisetas() {
  const navigate = useNavigate();
  const toast = useToast();
  const [loading, setLoading] = useState(true);
  const [menuMobileAberto, setMenuMobileAberto] = useState(false);
  const [metricas, setMetricas] = useState({
    cards: {
      producao_total_acumulada: 0,
      estoque_critico_quantidade: 0,
      insumos_esgotados: 0,
      insumos_criticos: 0,
      insumos_saldo_negativo: 0,
      tecido_maior_rendimento: null,
      rendimento_medio_tecido: null,
      rendimento_apurado_pecas_kg: null,
      rendimento_teorico_pecas_kg: null,
      desvio_rendimento_percentual: null,
      peso_enfestado_kg: 0,
      pecas_cortadas_apuradas: 0,
      tipos_de_malha_comparados: 0,
      melhor_malha_codigo: null,
      melhor_malha_cor: null,
      melhor_malha_rendimento: null
    },
    grafico_financeiro_12_meses: []
  });

  const carregarDashboard = async () => {
    try {
      setLoading(true);
      const res = await api.get('/camisetas/dashboard/');
      if (res.data) {
        setMetricas(res.data);
      }
    } catch (err) {
      console.error('Erro ao buscar métricas do dashboard:', err);
      toast.erro('Não foi possível carregar o dashboard. Verifique a conexão e clique em atualizar.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    carregarDashboard();
  }, []);

  const formatarMoeda = (valor) => {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(valor || 0);
  };

  // Mapeamento e ordenação dos 12 meses canônicos (Janeiro a Dezembro em ordem crescente)
  const NOMES_MESES_CANONICOS = [
    'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
    'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
  ];

  const obterDadosMes = (item) => {
    // 1. Prioridade: Se tiver mes_ano no formato YYYY-MM (ex: "2026-04" -> mês 4 = Abril)
    if (item.mes_ano && item.mes_ano.includes('-')) {
      const partes = item.mes_ano.split('-');
      const mesNum = parseInt(partes[1], 10);
      if (!isNaN(mesNum) && mesNum >= 1 && mesNum <= 12) {
        return {
          idx: mesNum - 1,
          nome: NOMES_MESES_CANONICOS[mesNum - 1]
        };
      }
    }

    // 2. Busca por nome textual em português
    const s = String(item.mes_nome || item.mes_ano || '').toLowerCase();
    const mapaNomes = [
      { nomes: ['janeiro', 'jan'], idx: 0 },
      { nomes: ['fevereiro', 'fev'], idx: 1 },
      { nomes: ['março', 'marco', 'mar'], idx: 2 },
      { nomes: ['abril', 'abr'], idx: 3 },
      { nomes: ['maio', 'mai'], idx: 4 },
      { nomes: ['junho', 'jun'], idx: 5 },
      { nomes: ['julho', 'jul'], idx: 6 },
      { nomes: ['agosto', 'ago'], idx: 7 },
      { nomes: ['setembro', 'set'], idx: 8 },
      { nomes: ['outubro', 'out'], idx: 9 },
      { nomes: ['novembro', 'nov'], idx: 10 },
      { nomes: ['dezembro', 'dez'], idx: 11 },
    ];

    for (const m of mapaNomes) {
      if (m.nomes.some(n => s.includes(n))) {
        return {
          idx: m.idx,
          nome: NOMES_MESES_CANONICOS[m.idx]
        };
      }
    }

    return {
      idx: 99,
      nome: item.mes_nome || item.mes_ano || 'Mês'
    };
  };

  const dadosGraficoFormatados = (metricas.grafico_financeiro_12_meses || [])
    .map(item => {
      const { idx, nome } = obterDadosMes(item);
      return {
        ...item,
        mes_idx: idx,
        mes_exibicao: nome,
        faturamento: Number(item.faturamento || 0),
        materiais_gastos: Number(item.materiais_gastos || 0)
      };
    })
    .sort((a, b) => a.mes_idx - b.mes_idx);

  const graficoSemMovimento = dadosGraficoFormatados.every(
    (m) => m.faturamento === 0 && m.materiais_gastos === 0
  );

  // Marcas fixas em valores redondos. Sem isto o Recharts escolhe marcas como 1.600 e
  // 4.900, que o rótulo arredonda para "2k" e "5k" — e o eixo passa a parecer uma escala
  // não linear com 1k e 4k faltando.
  const marcasDoValor = marcasDoEixo(
    maiorValorDasSeries(dadosGraficoFormatados, ['faturamento', 'materiais_gastos'])
  );
  const rotuloDaBarra = (valor) => (Number(valor) > 0 ? formatarMoedaCurta(valor) : '');

  // Componente de Tooltip do Conceito Ateliê Artesanal (Nítido, Fundo Claro e Altamente Legível)
  const TooltipFinanceiroAtelie = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      const gasto = payload.find(p => p.dataKey === 'materiais_gastos')?.value || 0;
      const ganho = payload.find(p => p.dataKey === 'faturamento')?.value || 0;
      const lucro = ganho - gasto;

      return (
        <div style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid #D5CCC0',
          borderRadius: '8px',
          padding: '12px 16px',
          boxShadow: '0 6px 22px rgba(44, 37, 35, 0.14)',
          fontFamily: 'var(--font-sans-humanist, "Plus Jakarta Sans", sans-serif)',
          color: '#2C2523',
          minWidth: '240px'
        }}>
          <div style={{
            fontFamily: 'var(--font-serif-editorial, "Lora", serif)',
            fontSize: '15px',
            fontWeight: 700,
            color: '#2C2523',
            borderBottom: '1px solid #EAE4DD',
            paddingBottom: '6px',
            marginBottom: '8px',
            letterSpacing: '-0.01em'
          }}>
            Mês: {label}
          </div>
          
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '14px', marginBottom: '6px', fontSize: '13px' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '6px', color: '#6E635F' }}>
              <span style={{ width: '9px', height: '9px', borderRadius: '2px', backgroundColor: '#B94A3E', display: 'inline-block' }}></span>
              Saída (Matéria-Prima):
            </span>
            <strong style={{ color: '#B94A3E', fontVariantNumeric: 'tabular-nums' }}>{formatarMoeda(gasto)}</strong>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '14px', marginBottom: '8px', fontSize: '13px' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '6px', color: '#6E635F' }}>
              <span style={{ width: '9px', height: '9px', borderRadius: '2px', backgroundColor: '#387D56', display: 'inline-block' }}></span>
              Entrada (Vendas):
            </span>
            <strong style={{ color: '#387D56', fontVariantNumeric: 'tabular-nums' }}>{formatarMoeda(ganho)}</strong>
          </div>

          <div style={{
            borderTop: '1px dashed #D5CCC0',
            paddingTop: '6px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '13px'
          }}>
            <span style={{ color: '#2C2523', fontWeight: 600 }}>Lucro Líquido:</span>
            <strong style={{
              color: lucro >= 0 ? '#236342' : '#9B281E',
              fontWeight: 700,
              fontVariantNumeric: 'tabular-nums'
            }}>
              {formatarMoeda(lucro)}
            </strong>
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="dashboard-camisetas-container">
      {/* CABEÇALHO MOBILE (Só aparece no celular) */}
      <div className="mobile-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div className="logo-box-sm">
            <Scissors size={20} color="#2563eb" strokeWidth={2} />
          </div>
          <h2 style={{ fontSize: '16px', fontWeight: 'bold', color: '#1f2937' }}>Confecção Alfa</h2>
        </div>
        <button 
          type="button"
          className="btn-menu-mobile" 
          onClick={() => setMenuMobileAberto(!menuMobileAberto)}
          aria-label="Abrir menu de navegação"
        >
          {menuMobileAberto ? <X size={24} color="#1f2937" /> : <Menu size={24} color="#1f2937" />}
        </button>
      </div>

      {/* Backdrop escuro para fechar ao tocar fora no mobile */}
      {menuMobileAberto && (
        <div className="sidebar-backdrop" onClick={() => setMenuMobileAberto(false)} aria-hidden="true" />
      )}

      <Sidebar menuMobileAberto={menuMobileAberto} setMenuMobileAberto={setMenuMobileAberto} />

      <main className="dashboard-camisetas-main">
        {/* Cabeçalho */}
        <header className="dashboard-header">
          <div className="dashboard-header-title">
            <span className="badge-segmento-camisetas">
              <Shirt size={14} />
              Segmento Ativo: Camisetas
            </span>
            <h1>Dashboard Geral Executivo</h1>
            <p>Indicadores consolidados de desempenho operacional, rendimento têxtil e fluxo financeiro da fábrica.</p>
          </div>

          <div className="dashboard-header-actions">
            <button 
              className="btn-seed-dados" 
              onClick={carregarDashboard}
              title="Atualizar dados do painel"
              aria-label="Atualizar dados do painel"
            >
              <RefreshCw size={15} className={loading ? 'spin' : ''} />
              <span>Atualizar</span>
            </button>
          </div>
        </header>

        {/* 1. OS 3 CARDS DE DESTAQUE (SEM ÍCONES CONFORME IHC / FEEDBACK) */}
        <section className="cards-destaque-grid" aria-label="Indicadores principais de desempenho">
          {/* Card 1: Produção Total */}
          <div className="card-destaque card-producao">
            <div className="card-destaque-top">
              <span className="card-destaque-title">Produção Total</span>
            </div>
            <div className="card-destaque-valor">
              {formatarPecas(metricas.cards.producao_total_acumulada)}
            </div>
            <div className="card-destaque-subtexto">
              Volume disponível em fábrica (abatido das entregas realizadas aos clientes)
            </div>
          </div>

          {/* Card 2: Estoque Crítico */}
          <div className="card-destaque card-estoque-critico">
            <div className="card-destaque-top">
              <span className="card-destaque-title">Estoque Crítico</span>
            </div>
            <div className="card-destaque-valor">
              {metricas.cards.estoque_critico_quantidade || 0}
            </div>
            <div className="card-destaque-subtexto">
              {metricas.cards.estoque_critico_quantidade > 0 ? (
                <span className="tag-alerta-critico">
                  {resumirEstadoDoEstoque(metricas.cards)}
                </span>
              ) : (
                <span className="tag-sucesso">Nenhum insumo em nível crítico</span>
              )}
            </div>
          </div>

          {/* Card 3: rendimento têxtil. Antes era "Tecido de Maior Rendimento / Lucro" e
              mostrava um número só, rotulado "Rendimento Real Apurado", que era média
              aritmética dos rendimentos das OPs de um tipo. Agora: apurado (Σ peças ÷ Σ kg
              das linhas de enfesto), teórico (previsão gravada nas OPs) e o desvio entre
              os dois, sempre os três juntos. */}
          <div className="card-destaque card-tecido-lucro">
            <div className="card-destaque-top">
              <span className="card-destaque-title">Rendimento têxtil apurado</span>
            </div>
            <div className="card-destaque-valor">
              {metricas.cards.rendimento_apurado_pecas_kg != null
                ? formatarPecasPorKg(metricas.cards.rendimento_apurado_pecas_kg)
                : '—'}
            </div>
            <div className="card-destaque-subtexto">
              {metricas.cards.rendimento_apurado_pecas_kg != null ? (
                <>
                  <span className="rendimento-base">
                    {formatarPesoCurto(metricas.cards.peso_enfestado_kg)} enfestados ·{' '}
                    {formatarPecas(metricas.cards.pecas_cortadas_apuradas)} cortadas
                  </span>
                  <span className="rendimento-teorico">
                    Teórico das OPs:{' '}
                    <strong>
                      {metricas.cards.rendimento_teorico_pecas_kg != null
                        ? formatarPecasPorKg(metricas.cards.rendimento_teorico_pecas_kg)
                        : '—'}
                    </strong>{' '}
                    · {descreverDesvio(metricas.cards.desvio_rendimento_percentual)}
                  </span>
                  <span className="rendimento-comparacao">
                    {descreverComparacaoDeTecido(metricas.cards)}
                  </span>
                </>
              ) : (
                'Nenhum corte registrado ainda'
              )}
            </div>
          </div>
        </section>

        {/* 2. GRÁFICO DE BARRAS FINANCEIRO (Entradas de Faturamento e Saídas de Matéria-Prima - 12 Meses) */}
        <section className="secao-grafico-financeiro" aria-label="Gráfico Financeiro dos Últimos 12 Meses">
          <div className="grafico-financeiro-header">
            <div className="grafico-financeiro-title">
              <h2>Gráfico de Barras Financeiro (Ano Atual)</h2>
              <p>Comparação mensal entre o gasto com a compra de matéria-prima (saídas) e o faturamento dos pedidos entregues (entradas). O resultado consolidado do mês, com despesas operacionais e contas a pagar e a receber, está no módulo Registro Financeiro.</p>
            </div>

            <div className="legendas-grafico-custom" role="region" aria-label="Legenda do gráfico">
              <div className="legenda-item">
                <span className="legenda-cor-saidas" aria-hidden="true"></span>
                <span>Saídas (Compra de Matéria-Prima)</span>
              </div>
              <div className="legenda-item">
                <span className="legenda-cor-entradas" aria-hidden="true"></span>
                <span>Entradas (Total Ganho no Mês - Vendas)</span>
              </div>
            </div>
          </div>

          {graficoSemMovimento && (
            <p className="grafico-vazio-aviso">
              Ainda não há entregas nem notas fiscais registradas neste ano. O gráfico se preenche sozinho conforme você usa o sistema.
            </p>
          )}

          <div className="grafico-wrapper">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={dadosGraficoFormatados}
                margin={{ top: 20, right: 30, left: 10, bottom: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EAE4DD" />
                <XAxis 
                  dataKey="mes_exibicao" 
                  tick={{ fill: '#5C524D', fontSize: 12, fontWeight: 600, fontFamily: 'var(--font-sans-humanist, sans-serif)' }} 
                  axisLine={{ stroke: '#D5CCC0' }}
                />
                <YAxis
                  tick={{ fill: '#6E635F', fontSize: 12, fontFamily: 'var(--font-sans-humanist, sans-serif)' }}
                  axisLine={{ stroke: '#D5CCC0' }}
                  ticks={marcasDoValor}
                  domain={[0, marcasDoValor.at(-1)]}
                  tickFormatter={formatarMoedaCurta}
                  width={82}
                />
                <Tooltip 
                  content={<TooltipFinanceiroAtelie />} 
                  cursor={{ fill: 'rgba(213, 204, 192, 0.25)' }} 
                />
                {/* Rótulo em cada barra com valor: sem ele, o único jeito de ler o
                    gráfico fora da tela é medir a altura da barra em pixels. O mês sem
                    movimento fica sem rótulo, senão a faixa de zeros vira uma fileira
                    de "R$ 0". */}
                <Bar
                  dataKey="materiais_gastos"
                  name="materiais_gastos"
                  fill="#B94A3E"
                  radius={[4, 4, 0, 0]}
                  barSize={18}
                >
                  <LabelList
                    dataKey="materiais_gastos"
                    position="top"
                    formatter={rotuloDaBarra}
                    fill="#8A4035"
                    fontSize={10}
                    fontWeight={700}
                  />
                </Bar>
                <Bar
                  dataKey="faturamento"
                  name="faturamento"
                  fill="#387D56"
                  radius={[4, 4, 0, 0]}
                  barSize={18}
                >
                  <LabelList
                    dataKey="faturamento"
                    position="top"
                    formatter={rotuloDaBarra}
                    fill="#2A6042"
                    fontSize={10}
                    fontWeight={700}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        {/* 3. ATALHOS RÁPIDOS PARA O FLUXO COMPLETO */}
        <section className="secao-atalhos-fluxo">
          <h3>Navegação Rápida do Fluxo de Camisetas</h3>
          <div className="atalhos-grid">
            <button className="card-atalho-btn" onClick={() => navigate('/camisetas/pedidos')}>
              <ShoppingCart size={22} className="atalho-icon" />
              <span className="atalho-label">Pedidos de clientes</span>
              <span className="atalho-desc">Cadastrar grade P, M, G, GG e prazos</span>
            </button>

            <button className="card-atalho-btn" onClick={() => navigate('/camisetas/estoque')}>
              <Package size={22} className="atalho-icon" />
              <span className="atalho-label">Gestão de insumos</span>
              <span className="atalho-desc">Rolos de tecido em kg e aviamentos</span>
            </button>

            <button className="card-atalho-btn" onClick={() => navigate('/camisetas/ficha-tecnica')}>
              <FileText size={22} className="atalho-icon" />
              <span className="atalho-label">Ficha técnica</span>
              <span className="atalho-desc">Consumo teórico por camiseta</span>
            </button>

            <button className="card-atalho-btn" onClick={() => navigate('/camisetas/corte-rendimento')}>
              <Layers size={22} className="atalho-icon" />
              <span className="atalho-label">Corte e rendimento</span>
              <span className="atalho-desc">OPs, pesagem e peças / kg</span>
            </button>

            <button className="card-atalho-btn" onClick={() => navigate('/camisetas/financeiro')}>
              <DollarSign size={22} className="atalho-icon" />
              <span className="atalho-label">Registro financeiro</span>
              <span className="atalho-desc">Lançar matérias-primas e lucros</span>
            </button>

            <button className="card-atalho-btn" onClick={() => navigate('/camisetas/costura-faccoes')}>
              <Scissors size={22} className="atalho-icon" />
              <span className="atalho-label">Costura e facções</span>
              <span className="atalho-desc">Envio, retorno e saldo aprovado</span>
            </button>
          </div>
        </section>
      </main>
    </div>
  );
}

export default DashboardCamisetas;
