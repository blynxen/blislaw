import { NavLink, Outlet } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  LayoutDashboard,
  Search,
  Scale,
  BarChart3,
  Trophy,
  Settings,
  Menu,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { healthCheck } from '../lib/api';

const NAV_ITEMS = [
  { to: '/', icon: LayoutDashboard, label: 'Painel' },
  { to: '/classificar', icon: Search, label: 'Classificar' },
  { to: '/resolver', icon: Scale, label: 'Resolver' },
  { to: '/benchmark', icon: BarChart3, label: 'Benchmark' },
  { to: '/leaderboard', icon: Trophy, label: 'Leaderboard' },
  { to: '/settings', icon: Settings, label: 'Configuracoes' },
];

export default function Layout() {
  const [apiStatus, setApiStatus] = useState<'online' | 'offline' | 'checking'>('checking');
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const check = () =>
      healthCheck()
        .then(() => setApiStatus('online'))
        .catch(() => setApiStatus('offline'));
    check();
    const interval = setInterval(check, 30000);
    return () => clearInterval(interval);
  }, []);

  const sidebar = (
    <nav
      style={{
        width: 'var(--nav-width)',
        minWidth: 'var(--nav-width)',
        background: 'var(--bg-primary)',
        borderRight: '1px solid var(--border-subtle)',
        display: 'flex',
        flexDirection: 'column',
        position: 'fixed',
        top: 0,
        left: 0,
        bottom: 0,
        zIndex: 100,
      }}
    >
      {/* Logo */}
      <div style={{ padding: '24px 20px 18px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: 'var(--text-xl)',
              fontWeight: 800,
              color: 'var(--text-primary)',
              letterSpacing: '-0.03em',
              textTransform: 'uppercase',
            }}
          >
            Veritas
          </span>
          <span
            style={{
              fontFamily: 'var(--font-mono)',
              fontSize: 'var(--text-xs)',
              color: 'var(--text-tertiary)',
              background: 'var(--bg-tertiary)',
              padding: '2px 6px',
              borderRadius: 'var(--radius-sm)',
            }}
          >
            v1
          </span>
        </div>
      </div>

      <div style={{ height: '1px', background: 'var(--border-subtle)', margin: '0 16px' }} />

      {/* Navigation */}
      <div style={{ flex: 1, padding: '12px 10px', display: 'flex', flexDirection: 'column', gap: '1px' }}>
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            onClick={() => setMobileOpen(false)}
            style={({ isActive }) => ({
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              padding: '9px 12px',
              borderRadius: 'var(--radius-md)',
              color: isActive ? 'var(--text-primary)' : 'var(--text-tertiary)',
              background: isActive ? 'var(--bg-tertiary)' : 'transparent',
              textDecoration: 'none',
              fontSize: 'var(--text-base)',
              fontWeight: isActive ? 500 : 400,
              transition: 'all 0.15s ease',
            })}
          >
            <item.icon size={16} strokeWidth={1.5} />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </div>

      {/* API Status */}
      <div
        style={{
          padding: '14px 18px',
          borderTop: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          gap: '6px',
        }}
      >
        <div
          style={{
            width: 6,
            height: 6,
            borderRadius: '50%',
            background:
              apiStatus === 'online'
                ? 'var(--success)'
                : apiStatus === 'offline'
                  ? 'var(--error)'
                  : 'var(--text-tertiary)',
          }}
        />
        <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-tertiary)' }}>
          API {apiStatus === 'checking' ? '...' : apiStatus}
        </span>
      </div>
    </nav>
  );

  return (
    <div style={{ display: 'flex', minHeight: '100vh' }}>
      {/* Mobile hamburger */}
      <button
        onClick={() => setMobileOpen(!mobileOpen)}
        style={{
          display: 'none',
          position: 'fixed',
          top: 16,
          left: 16,
          zIndex: 200,
          background: 'var(--bg-secondary)',
          border: '1px solid var(--border-default)',
          borderRadius: 'var(--radius-md)',
          padding: '8px',
          color: 'var(--text-primary)',
          cursor: 'pointer',
        }}
        className="mobile-nav-toggle"
      >
        {mobileOpen ? <X size={18} /> : <Menu size={18} />}
      </button>

      {/* Sidebar — hidden on mobile via CSS */}
      <div className="sidebar-wrapper">{sidebar}</div>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          onClick={() => setMobileOpen(false)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0, 0, 0, 0.5)',
            zIndex: 90,
          }}
        />
      )}

      {/* Main content */}
      <main
        style={{
          flex: 1,
          marginLeft: 'var(--nav-width)',
          padding: '32px 36px',
          minHeight: '100vh',
          maxWidth: `calc(var(--content-max) + var(--nav-width) + 72px)`,
        }}
      >
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25 }}
        >
          <Outlet />
        </motion.div>
      </main>

      <style>{`
        @media (max-width: 768px) {
          .sidebar-wrapper { display: none; }
          .mobile-nav-toggle { display: block !important; }
          main { margin-left: 0 !important; padding: 24px 16px !important; }
        }
      `}</style>
    </div>
  );
}
