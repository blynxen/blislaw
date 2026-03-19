import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import Card, { StatCard } from '../components/Card';
import ConfidenceRing from '../components/ConfidenceRing';
import { MOCK_LEADERBOARD, FAILURE_LABELS } from '../lib/mock-data';
import { getLeaderboard } from '../lib/api';
import type { ModelLeaderboardEntry } from '../lib/types';
import { ArrowRight, AlertTriangle, Loader2 } from 'lucide-react';

export default function Dashboard() {
  const [data, setData] = useState<ModelLeaderboardEntry[]>(MOCK_LEADERBOARD);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getLeaderboard()
      .then((result) => {
        if (result.length > 0) setData(result);
      })
      .catch(() => {
        // Fallback to mock — already set as default
      })
      .finally(() => setLoading(false));
  }, []);

  const topModel = data[0];
  const ragModels = data.filter((m) => m.regime === 'com_rag');
  const noRagModels = data.filter((m) => m.regime === 'sem_rag');

  // Aggregate failure types across all models
  const aggregated: Record<string, number> = {};
  data.forEach((m) => {
    Object.entries(m.failures_by_type).forEach(([k, v]) => {
      aggregated[k] = (aggregated[k] ?? 0) + v;
    });
  });
  const sortedFailures = Object.entries(aggregated).sort(([, a], [, b]) => b - a);
  const totalFailures = Object.values(aggregated).reduce((a, b) => a + b, 0);

  const fade = {
    hidden: { opacity: 0, y: 6 },
    show: (i: number) => ({
      opacity: 1,
      y: 0,
      transition: { delay: i * 0.06, duration: 0.3 },
    }),
  };

  if (!topModel) {
    return (
      <div style={{ maxWidth: 'var(--content-max)', padding: '40px 0', textAlign: 'center' }}>
        <p style={{ color: 'var(--text-tertiary)' }}>Nenhum dado disponivel. Execute um benchmark primeiro.</p>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 'var(--content-max)' }}>
      {/* Headline */}
      <motion.div custom={0} variants={fade} initial="hidden" animate="show">
        <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-3xl)', fontWeight: 700, marginBottom: '6px' }}>
          Briefing
        </h1>
        <p style={{ color: 'var(--text-tertiary)', fontSize: 'var(--text-base)', maxWidth: '520px', lineHeight: 'var(--leading-relaxed)' }}>
          Sintese da avaliacao comparativa de modelos em tarefas juridicas brasileiras.
          {' '}{topModel.total_questions} questoes avaliadas, {data.length} configuracoes.
        </p>
        {loading && (
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', marginTop: '8px', color: 'var(--text-tertiary)', fontSize: 'var(--text-xs)' }}>
            <Loader2 size={12} style={{ animation: 'spin 1s linear infinite' }} /> Atualizando...
          </div>
        )}
      </motion.div>

      <hr className="section-rule" style={{ margin: '24px 0 28px' }} />

      {/* Hero: best model spotlight */}
      <motion.div
        custom={1}
        variants={fade}
        initial="hidden"
        animate="show"
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 280px',
          gap: '24px',
          marginBottom: '36px',
        }}
      >
        {/* Left: spotlight */}
        <Card variant="accent">
          <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
            <div>
              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)', marginBottom: '4px' }}>
                Modelo lider — com RAG
              </p>
              <h2
                style={{
                  fontFamily: 'var(--font-display)',
                  fontSize: 'var(--text-2xl)',
                  fontWeight: 700,
                  color: 'var(--text-primary)',
                  marginBottom: '2px',
                }}
              >
                {topModel.model_name}
              </h2>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>
                {topModel.model_version}
              </span>
            </div>
            <ConfidenceRing value={topModel.accuracy} size={72} strokeWidth={4} label="acuracia" />
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr 1fr',
              gap: '20px',
              marginTop: '20px',
              paddingTop: '16px',
              borderTop: '1px solid var(--border-subtle)',
            }}
          >
            <div>
              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>Latencia media</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-md)', fontWeight: 600 }}>
                {(topModel.avg_latency_ms / 1000).toFixed(1)}s
              </p>
            </div>
            <div>
              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>Custo / questao</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-md)', fontWeight: 600 }}>
                ${topModel.avg_cost_usd.toFixed(3)}
              </p>
            </div>
            <div>
              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>Falhas</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-md)', fontWeight: 600, color: 'var(--error)' }}>
                {Object.values(topModel.failures_by_type).reduce((a, b) => a + b, 0)}
              </p>
            </div>
          </div>
        </Card>

        {/* Right: key numbers */}
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <StatCard
            label="Questoes avaliadas"
            value={topModel.total_questions * data.length}
            detail={`${data.length} configuracoes`}
          />
          <StatCard
            label="Total de falhas"
            value={totalFailures}
            detail={`${sortedFailures[0]?.[0] ? FAILURE_LABELS[sortedFailures[0][0]] : ''} e a mais comum`}
            color="var(--error)"
          />
          <StatCard
            label="Delta RAG vs. sem RAG"
            value={`+${Math.round(((ragModels[0]?.accuracy ?? 0) - (noRagModels[0]?.accuracy ?? 0)) * 100)}pp`}
            detail="Ganho do melhor modelo"
            color="var(--success)"
          />
        </div>
      </motion.div>

      {/* Two columns: ranking + failure diagnosis */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px', marginBottom: '36px' }}>
        {/* Ranking */}
        <motion.div custom={2} variants={fade} initial="hidden" animate="show">
          <Card>
            <h3 style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-lg)', marginBottom: '16px' }}>
              Ranking — Com RAG
            </h3>

            {ragModels.map((entry, i) => (
              <div
                key={entry.model_name}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '12px',
                  padding: '12px 0',
                  borderBottom: i < ragModels.length - 1 ? '1px solid var(--border-subtle)' : 'none',
                }}
              >
                <span
                  style={{
                    fontFamily: 'var(--font-display)',
                    fontSize: 'var(--text-lg)',
                    fontWeight: 700,
                    color: i === 0 ? 'var(--accent-300)' : 'var(--text-tertiary)',
                    width: '28px',
                    textAlign: 'center',
                  }}
                >
                  {i + 1}
                </span>
                <div style={{ flex: 1 }}>
                  <span style={{ fontSize: 'var(--text-base)', fontWeight: 500 }}>{entry.model_name}</span>
                  <span
                    style={{
                      display: 'block',
                      fontFamily: 'var(--font-mono)',
                      fontSize: 'var(--text-xs)',
                      color: 'var(--text-tertiary)',
                    }}
                  >
                    {entry.model_version}
                  </span>
                </div>
                <span
                  style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: 'var(--text-base)',
                    fontWeight: 600,
                    color: entry.accuracy >= 0.8 ? 'var(--success)' : entry.accuracy >= 0.7 ? 'var(--accent-300)' : 'var(--error)',
                  }}
                >
                  {Math.round(entry.accuracy * 100)}%
                </span>
              </div>
            ))}

            <Link
              to="/leaderboard"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                marginTop: '16px',
                fontSize: 'var(--text-sm)',
                color: 'var(--accent-300)',
              }}
            >
              Ver ranking completo <ArrowRight size={14} />
            </Link>
          </Card>
        </motion.div>

        {/* Failure diagnosis */}
        <motion.div custom={3} variants={fade} initial="hidden" animate="show">
          <Card>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
              <AlertTriangle size={15} style={{ color: 'var(--warning)' }} />
              <h3 style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-lg)' }}>
                Diagnostico de Falhas
              </h3>
            </div>

            <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-tertiary)', marginBottom: '16px', lineHeight: 'var(--leading-relaxed)' }}>
              Distribuicao agregada de {totalFailures} falhas identificadas em todos os modelos e regimes.
            </p>

            {sortedFailures.map(([key, val]) => {
              const pct = totalFailures > 0 ? Math.round((val / totalFailures) * 100) : 0;
              const isHallucination = key.includes('alucinacao');
              return (
                <div key={key} style={{ marginBottom: '14px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '5px' }}>
                    <span style={{ fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
                      {FAILURE_LABELS[key] ?? key}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>
                      {val} ({pct}%)
                    </span>
                  </div>
                  <div
                    style={{
                      height: '4px',
                      background: 'var(--bg-tertiary)',
                      borderRadius: '2px',
                      overflow: 'hidden',
                    }}
                  >
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${pct}%` }}
                      transition={{ delay: 0.4, duration: 0.5, ease: 'easeOut' as const }}
                      style={{
                        height: '100%',
                        borderRadius: '2px',
                        background: isHallucination ? 'var(--error)' : key.includes('raciocinio') ? 'var(--warning)' : 'var(--accent-400)',
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </Card>
        </motion.div>
      </div>

      {/* Quick nav */}
      <motion.div custom={4} variants={fade} initial="hidden" animate="show">
        <div
          style={{
            display: 'flex',
            gap: '12px',
            padding: '16px 0',
            borderTop: '1px solid var(--border-subtle)',
          }}
        >
          {[
            { to: '/classificar', label: 'Classificar questao' },
            { to: '/resolver', label: 'Resolver com trace' },
            { to: '/benchmark', label: 'Novo benchmark' },
          ].map(({ to, label }) => (
            <Link
              key={to}
              to={to}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                padding: '8px 16px',
                background: 'var(--bg-secondary)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-md)',
                fontSize: 'var(--text-sm)',
                color: 'var(--text-secondary)',
                transition: 'border-color 0.15s, color 0.15s',
              }}
            >
              {label}
              <ArrowRight size={12} style={{ opacity: 0.4 }} />
            </Link>
          ))}
        </div>
      </motion.div>
    </div>
  );
}
