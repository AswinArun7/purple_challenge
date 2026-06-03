import React, { useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, Video, Map, Users, AlertTriangle,
  Brain, ChevronLeft, ChevronRight, Zap, Activity
} from 'lucide-react';

const NAV_ITEMS = [
  { path: '/',             icon: LayoutDashboard, label: 'Dashboard',         badge: null },
  { path: '/monitoring',   icon: Video,           label: 'Live Monitoring',   badge: 'LIVE' },
  { path: '/heatmap',      icon: Map,             label: 'Heatmap Analytics', badge: null },
  { path: '/journey',      icon: Users,           label: 'Customer Journey',  badge: null },
  { path: '/alerts',       icon: AlertTriangle,   label: 'Alerts & Anomalies',badge: '4' },
  { path: '/insights',     icon: Brain,           label: 'AI Insights',       badge: 'AI' },
];

const Sidebar: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();

  return (
    <aside
      className="glass-sidebar sidebar"
      style={{
        width: collapsed ? '72px' : '240px',
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        transition: 'width 300ms cubic-bezier(0.4, 0, 0.2, 1)',
        position: 'sticky',
        top: 0,
        zIndex: 100,
        flexShrink: 0,
      }}
    >
      {/* Brand */}
      <div style={{
        padding: collapsed ? '20px 14px' : '20px 20px',
        borderBottom: '1px solid var(--border-secondary)',
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        minHeight: '72px',
      }}>
        <div style={{
          width: '36px', height: '36px', flexShrink: 0,
          background: 'linear-gradient(135deg, #7c3aed, #a855f7)',
          borderRadius: '10px',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          boxShadow: '0 4px 12px rgba(124,58,237,0.4)',
        }}>
          <Zap size={18} color="white" fill="white" />
        </div>
        {!collapsed && (
          <div style={{ overflow: 'hidden' }}>
            <div style={{
              fontWeight: 800, fontSize: '0.95rem',
              background: 'linear-gradient(135deg, #a855f7, #7c3aed)',
              WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
              whiteSpace: 'nowrap',
            }}>
              Purplle SIS
            </div>
            <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
              Store Intelligence
            </div>
          </div>
        )}
      </div>

      {/* Pipeline Status */}
      {!collapsed && (
        <div style={{ padding: '12px 16px', borderBottom: '1px solid var(--border-secondary)' }}>
          <div style={{
            display: 'flex', alignItems: 'center', gap: '8px',
            padding: '8px 10px',
            background: 'rgba(34,197,94,0.08)',
            border: '1px solid rgba(34,197,94,0.2)',
            borderRadius: '8px',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
              <span className="status-dot active" />
              <Activity size={12} color="#22c55e" />
            </div>
            <div>
              <div style={{ fontSize: '0.68rem', fontWeight: 600, color: '#22c55e' }}>AI Pipeline Active</div>
              <div style={{ fontSize: '0.62rem', color: 'var(--text-muted)' }}>YOLOv11 + ByteTrack</div>
            </div>
          </div>
        </div>
      )}

      {/* Nav Items */}
      <nav style={{ flex: 1, padding: '12px 8px', overflow: 'hidden' }}>
        {NAV_ITEMS.map(({ path, icon: Icon, label, badge }) => {
          const isActive = path === '/'
            ? location.pathname === '/'
            : location.pathname.startsWith(path);

          return (
            <NavLink
              key={path}
              to={path}
              style={{ textDecoration: 'none', display: 'block', marginBottom: '4px' }}
            >
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: '12px',
                padding: collapsed ? '10px 14px' : '10px 14px',
                borderRadius: '10px',
                cursor: 'pointer',
                transition: 'all 200ms ease',
                background: isActive
                  ? 'linear-gradient(135deg, rgba(124,58,237,0.2), rgba(168,85,247,0.1))'
                  : 'transparent',
                border: isActive
                  ? '1px solid rgba(124,58,237,0.3)'
                  : '1px solid transparent',
                boxShadow: isActive ? '0 2px 12px rgba(124,58,237,0.15)' : 'none',
                justifyContent: collapsed ? 'center' : 'flex-start',
              }}>
                <Icon
                  size={18}
                  color={isActive ? '#a855f7' : 'var(--text-muted)'}
                  style={{ flexShrink: 0 }}
                />
                {!collapsed && (
                  <>
                    <span style={{
                      fontSize: '0.875rem',
                      fontWeight: isActive ? 600 : 400,
                      color: isActive ? 'var(--text-primary)' : 'var(--text-secondary)',
                      flex: 1,
                      whiteSpace: 'nowrap',
                    }}>
                      {label}
                    </span>
                    {badge && (
                      <span style={{
                        fontSize: '0.65rem',
                        fontWeight: 700,
                        padding: '2px 6px',
                        borderRadius: '4px',
                        background: badge === 'LIVE'
                          ? 'rgba(239,68,68,0.15)'
                          : badge === 'AI'
                          ? 'rgba(124,58,237,0.15)'
                          : 'rgba(249,115,22,0.15)',
                        color: badge === 'LIVE'
                          ? '#ef4444'
                          : badge === 'AI'
                          ? '#a855f7'
                          : '#f97316',
                        border: badge === 'LIVE'
                          ? '1px solid rgba(239,68,68,0.3)'
                          : badge === 'AI'
                          ? '1px solid rgba(124,58,237,0.3)'
                          : '1px solid rgba(249,115,22,0.3)',
                      }}>
                        {badge === 'LIVE' && <span className="status-dot critical" style={{ width: '5px', height: '5px', display: 'inline-block', marginRight: '3px' }} />}
                        {badge}
                      </span>
                    )}
                  </>
                )}
              </div>
            </NavLink>
          );
        })}
      </nav>

      {/* Collapse Toggle */}
      <div style={{ padding: '12px 8px', borderTop: '1px solid var(--border-secondary)' }}>
        <button
          onClick={() => setCollapsed(!collapsed)}
          style={{
            width: '100%', padding: '8px',
            display: 'flex', alignItems: 'center',
            justifyContent: collapsed ? 'center' : 'flex-end',
            background: 'none', border: 'none',
            color: 'var(--text-muted)', cursor: 'pointer',
            borderRadius: '8px',
            transition: 'background 150ms ease',
          }}
          onMouseEnter={e => (e.currentTarget.style.background = 'var(--bg-input)')}
          onMouseLeave={e => (e.currentTarget.style.background = 'none')}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
        </button>
      </div>
    </aside>
  );
};

export default Sidebar;
