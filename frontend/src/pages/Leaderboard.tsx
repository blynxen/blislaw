import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import Card from '../components/Card';
import Badge from '../components/Badge';
import ConfidenceRing from '../components/ConfidenceRing';
import { MOCK_LEADERBOARD, FAILURE_LABELS } from '../lib/mock-data';
import { getLeaderboard } from '../lib/api';
import type { ModelLeaderboardEntry } from '../lib/types';
import { ArrowUpDown, ChevronDown, ChevronUp, Loader2 } from 'lucide-react';

type SortKey = 'accuracy' | 'avg_latency_ms' | 'avg_cost_usd';

export default function Leaderboard() {
  const [data, setData] = useState<ModelLeaderboardEntry[]>(MOCK_LEADERBOARD);
  const [loading, setLoading] = useState(true);
  const [regimeFilter, setRegimeFilter] = useState<'all' | 'com_rag' | 'sem_rag'>('all');
  const [sortBy, setSortBy] = useState<SortKey>('accuracy');
  const [sortAsc, setSortAsc] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);

  useEffect(() => {
    getLeaderboard()
      .then((result) => {
        if (result.length > 0) setData(result);
      })
      .catch(() => {
        // Fallback to mock data — already set as default
      })
      .finally(() => setLoading(false));
  }, []);

  const filtered = data
    .filter((e) => regimeFilter === 'all' || e.regime === regimeFilter)
    .sort((a, b) => (a[sortBy] - b[sortBy]) * (sortAsc ? 1 : -1));

  const toggleSort = (key: SortKey) => {
    if (sortBy === key) {
      setSortAsc(!sortAsc);
    } else {
      setSortBy(key);
      setSortAsc(key === 'avg_latency_ms' || key === 'avg_cost_usd');
    }
  };

  const entryKey = (e: ModelLeaderboardEntry) => `${e.model_name}-${e.regime}`;

  return (
    <div style={{ maxWidth: 'var(--content-max)' }}>
      <div style={{ marginBottom: '28px' }}>
        <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-2xl)', fontWeight: 700, marginBottom: '6px' }}>
          Leaderboard
        </h1>
        <p style={{ color: 'var(--text-tertiary)', fontSize: 'var(--text-base)', maxWidth: '500px', lineHeight: 'var(--leading-relaxed)' }}>
          Ranking completo com diagnostico granular de falhas. Clique em uma linha para
          ver a distribuicao de erros por categoria.
        </p>
      </div>

      <hr className="section-rule" />

      {/* Loading */}
      {loading && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '20px 0', color: 'var(--text-tertiary)' }}>
          <Loader2 size={16} style={{ animation: 'spin 1s linear infinite' }} />
          <span style={{ fontSize: 'var(--text-sm)' }}>Carregando dados...</span>
        </div>
      )}

      {/* Filters */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '20px' }}>
        {[
          { value: 'all' as const, label: 'Todos' },
          { value: 'com_rag' as const, label: 'Com fontes' },
          { value: 'sem_rag' as const, label: 'Sem fontes' },
        ].map(({ value, label }) => (
          <button
            key={value}
            onClick={() => setRegimeFilter(value)}
            style={{
              padding: '5px 12px',
              background: regimeFilter === value ? 'var(--bg-tertiary)' : 'transparent',
              border: `1px solid ${regimeFilter === value ? 'var(--border-strong)' : 'transparent'}`,
              borderRadius: 'var(--radius-sm)',
              color: regimeFilter === value ? 'var(--text-primary)' : 'var(--text-tertiary)',
              fontFamily: 'var(--font-body)',
              fontSize: 'var(--text-sm)',
              cursor: 'pointer',
              transition: 'all 0.15s',
            }}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Table */}
      <Card>
        {/* Header */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '36px 2fr 90px 100px 90px 90px 70px',
            gap: '8px',
            padding: '10px 0',
            borderBottom: '1px solid var(--border-default)',
            alignItems: 'center',
          }}
        >
          <span className="label">#</span>
          <span className="label">Modelo</span>
          <span className="label">Regime</span>
          {[
            { key: 'accuracy' as const, label: 'Acuracia' },
            { key: 'avg_latency_ms' as const, label: 'Latencia' },
            { key: 'avg_cost_usd' as const, label: 'Custo' },
          ].map(({ key, label }) => (
            <button
              key={key}
              onClick={() => toggleSort(key)}
              className="label"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '3px',
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                color: sortBy === key ? 'var(--accent-300)' : 'var(--text-tertiary)',
                fontFamily: 'var(--font-mono)',
                fontSize: 'var(--text-xs)',
                textTransform: 'uppercase',
                letterSpacing: 'var(--tracking-wider)',
                fontWeight: 500,
                padding: 0,
              }}
            >
              {label}
              <ArrowUpDown size={9} />
            </button>
          ))}
          <span className="label">Falhas</span>
        </div>

        {/* Rows */}
        {filtered.map((entry, i) => {
          const key = entryKey(entry);
          const isExpanded = expanded === key;
          const totalFailures = Object.values(entry.failures_by_type).reduce((a, b) => a + b, 0);

          return (
            <motion.div
              key={key}
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.03 }}
            >
              <div
                onClick={() => setExpanded(isExpanded ? null : key)}
                style={{
                  display: 'grid',
                  gridTemplateColumns: '36px 2fr 90px 100px 90px 90px 70px',
                  gap: '8px',
                  padding: '14px 0',
                  borderBottom: '1px solid var(--border-subtle)',
                  alignItems: 'center',
                  cursor: 'pointer',
                  transition: 'background 0.1s',
                }}
              >
                <span
                  style={{
                    fontFamily: 'var(--font-display)',
                    fontSize: 'var(--text-md)',
                    fontWeight: 700,
                    color: i === 0 ? 'var(--accent-300)' : i < 3 ? 'var(--text-secondary)' : 'var(--text-tertiary)',
                    textAlign: 'center',
                  }}
                >
                  {i + 1}
                </span>

                <div>
                  <span style={{ fontSize: 'var(--text-base)', fontWeight: 500 }}>{entry.model_name}</span>
                  <span style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>
                    {entry.model_version}
                  </span>
                </div>

                <Badge variant={entry.regime === 'com_rag' ? 'success' : 'neutral'}>
                  {entry.regime === 'com_rag' ? 'RAG' : 'Puro'}
                </Badge>

                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <ConfidenceRing value={entry.accuracy} size={30} strokeWidth={2.5} />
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

                <span style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
                  {(entry.avg_latency_ms / 1000).toFixed(1)}s
                </span>

                <span style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--text-sm)', color: 'var(--text-secondary)' }}>
                  ${entry.avg_cost_usd.toFixed(3)}
                </span>

                <div style={{ display: 'flex', alignItems: 'center', gap: '3px' }}>
                  <span
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: 'var(--text-sm)',
                      color: totalFailures > 20 ? 'var(--error)' : 'var(--text-secondary)',
                    }}
                  >
                    {totalFailures}
                  </span>
                  {isExpanded ? (
                    <ChevronUp size={11} style={{ color: 'var(--text-tertiary)' }} />
                  ) : (
                    <ChevronDown size={11} style={{ color: 'var(--text-tertiary)' }} />
                  )}
                </div>
              </div>

              {/* Expanded detail */}
              {isExpanded && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  transition={{ duration: 0.2 }}
                  style={{
                    overflow: 'hidden',
                    padding: '14px 0 14px 44px',
                    borderBottom: '1px solid var(--border-default)',
                  }}
                >
                  <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)', marginBottom: '10px' }}>
                    Diagnostico — {entry.total_questions} questoes avaliadas
                  </p>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                    {Object.entries(entry.failures_by_type)
                      .sort(([, a], [, b]) => b - a)
                      .map(([type, count]) => (
                        <div
                          key={type}
                          style={{
                            padding: '6px 10px',
                            background: 'var(--bg-tertiary)',
                            borderRadius: 'var(--radius-sm)',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '6px',
                          }}
                        >
                          <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-secondary)' }}>
                            {FAILURE_LABELS[type] ?? type}
                          </span>
                          <span
                            style={{
                              fontFamily: 'var(--font-mono)',
                              fontSize: 'var(--text-xs)',
                              fontWeight: 600,
                              color: count > 10 ? 'var(--error)' : count > 5 ? 'var(--warning)' : 'var(--text-tertiary)',
                            }}
                          >
                            {count}
                          </span>
                        </div>
                      ))}
                  </div>
                </motion.div>
              )}
            </motion.div>
          );
        })}

        {filtered.length === 0 && !loading && (
          <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-tertiary)', fontSize: 'var(--text-sm)' }}>
            Nenhum resultado encontrado. Execute um benchmark para popular o leaderboard.
          </div>
        )}
      </Card>
    </div>
  );
}
