import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import Card from '../components/Card';
import Badge from '../components/Badge';
import { healthCheck } from '../lib/api';
import { Key, Eye, EyeOff, Check, Trash2, Wifi, WifiOff } from 'lucide-react';

const API_KEY_CONFIGS = [
  { key: 'veritas_openai_key', label: 'OpenAI', placeholder: 'sk-...', header: 'X-OpenAI-Key' },
  { key: 'veritas_anthropic_key', label: 'Anthropic', placeholder: 'sk-ant-...', header: 'X-Anthropic-Key' },
  { key: 'veritas_deepseek_key', label: 'DeepSeek', placeholder: 'sk-...', header: 'X-DeepSeek-Key' },
] as const;

export default function Settings() {
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [visible, setVisible] = useState<Record<string, boolean>>({});
  const [saved, setSaved] = useState<string | null>(null);
  const [connectionStatus, setConnectionStatus] = useState<'idle' | 'testing' | 'ok' | 'error'>('idle');

  // Load from localStorage on mount
  useEffect(() => {
    const loaded: Record<string, string> = {};
    for (const config of API_KEY_CONFIGS) {
      loaded[config.key] = localStorage.getItem(config.key) ?? '';
    }
    setKeys(loaded);
  }, []);

  const handleSave = (configKey: string) => {
    const value = keys[configKey]?.trim() ?? '';
    if (value) {
      localStorage.setItem(configKey, value);
    } else {
      localStorage.removeItem(configKey);
    }
    setSaved(configKey);
    setTimeout(() => setSaved(null), 2000);
  };

  const handleRemove = (configKey: string) => {
    localStorage.removeItem(configKey);
    setKeys((prev) => ({ ...prev, [configKey]: '' }));
    setSaved(configKey);
    setTimeout(() => setSaved(null), 2000);
  };

  const handleTestConnection = async () => {
    setConnectionStatus('testing');
    try {
      await healthCheck();
      setConnectionStatus('ok');
    } catch {
      setConnectionStatus('error');
    }
    setTimeout(() => setConnectionStatus('idle'), 3000);
  };

  const inputStyle = {
    flex: 1,
    padding: '10px 14px',
    background: 'var(--bg-tertiary)',
    border: '1px solid var(--border-default)',
    borderRadius: 'var(--radius-md)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: 'var(--text-sm)',
    outline: 'none',
    transition: 'border-color 0.15s',
  };

  const btnStyle = (active: boolean = true) => ({
    display: 'flex' as const,
    alignItems: 'center' as const,
    gap: '4px',
    padding: '8px 14px',
    background: active ? 'var(--accent-400)' : 'var(--bg-tertiary)',
    color: active ? '#0c0f13' : 'var(--text-tertiary)',
    border: 'none',
    borderRadius: 'var(--radius-md)',
    fontSize: 'var(--text-sm)',
    fontWeight: 500,
    fontFamily: 'var(--font-body)',
    cursor: 'pointer',
    transition: 'all 0.15s',
  });

  return (
    <div style={{ maxWidth: 'var(--content-max)' }}>
      <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
        <h1
          style={{
            fontFamily: 'var(--font-display)',
            fontSize: 'var(--text-2xl)',
            fontWeight: 700,
            marginBottom: '6px',
          }}
        >
          Configuracoes
        </h1>
        <p
          style={{
            color: 'var(--text-tertiary)',
            fontSize: 'var(--text-base)',
            maxWidth: '540px',
            lineHeight: 'var(--leading-relaxed)',
          }}
        >
          Configure suas chaves de API para acessar os modelos. As chaves sao armazenadas
          apenas no seu navegador (localStorage) e enviadas via headers seguros a cada request.
          Nenhuma chave e persistida no servidor.
        </p>
      </motion.div>

      <hr className="section-rule" style={{ margin: '24px 0 28px' }} />

      {/* API Keys */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', marginBottom: '32px' }}>
        {API_KEY_CONFIGS.map((config, i) => (
          <motion.div
            key={config.key}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.08, duration: 0.3 }}
          >
            <Card>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
                <Key size={14} style={{ color: 'var(--accent-300)' }} />
                <span style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-md)', fontWeight: 600 }}>
                  {config.label}
                </span>
                {keys[config.key] && (
                  <Badge variant="success">Configurada</Badge>
                )}
              </div>

              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                <div style={{ position: 'relative', flex: 1 }}>
                  <input
                    type={visible[config.key] ? 'text' : 'password'}
                    value={keys[config.key] ?? ''}
                    onChange={(e) => setKeys((prev) => ({ ...prev, [config.key]: e.target.value }))}
                    placeholder={config.placeholder}
                    style={inputStyle}
                    onFocus={(e) => (e.target.style.borderColor = 'var(--accent-400)')}
                    onBlur={(e) => (e.target.style.borderColor = 'var(--border-default)')}
                  />
                </div>

                <button
                  onClick={() => setVisible((prev) => ({ ...prev, [config.key]: !prev[config.key] }))}
                  style={{
                    padding: '8px',
                    background: 'var(--bg-tertiary)',
                    border: '1px solid var(--border-default)',
                    borderRadius: 'var(--radius-md)',
                    color: 'var(--text-tertiary)',
                    cursor: 'pointer',
                  }}
                  title={visible[config.key] ? 'Ocultar' : 'Mostrar'}
                >
                  {visible[config.key] ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>

                <button onClick={() => handleSave(config.key)} style={btnStyle(!!keys[config.key])}>
                  {saved === config.key ? <Check size={14} /> : null}
                  Salvar
                </button>

                {keys[config.key] && (
                  <button
                    onClick={() => handleRemove(config.key)}
                    style={{
                      padding: '8px',
                      background: 'transparent',
                      border: '1px solid var(--border-default)',
                      borderRadius: 'var(--radius-md)',
                      color: 'var(--error)',
                      cursor: 'pointer',
                    }}
                    title="Remover chave"
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>

              <p style={{ marginTop: '8px', fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>
                Header: <code style={{ fontFamily: 'var(--font-mono)' }}>{config.header}</code>
              </p>
            </Card>
          </motion.div>
        ))}
      </div>

      {/* Test connection */}
      <Card>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div>
            <h3 style={{ fontFamily: 'var(--font-display)', fontSize: 'var(--text-md)', marginBottom: '4px' }}>
              Testar Conexao
            </h3>
            <p style={{ fontSize: 'var(--text-sm)', color: 'var(--text-tertiary)' }}>
              Verifica se o backend esta acessivel e respondendo.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            {connectionStatus === 'ok' && (
              <Badge variant="success">
                <Wifi size={11} /> Conectado
              </Badge>
            )}
            {connectionStatus === 'error' && (
              <Badge variant="error">
                <WifiOff size={11} /> Offline
              </Badge>
            )}

            <button
              onClick={handleTestConnection}
              disabled={connectionStatus === 'testing'}
              style={{
                ...btnStyle(true),
                opacity: connectionStatus === 'testing' ? 0.6 : 1,
              }}
            >
              {connectionStatus === 'testing' ? 'Testando...' : 'Testar'}
            </button>
          </div>
        </div>
      </Card>
    </div>
  );
}
