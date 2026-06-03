import React, { useState, useEffect } from 'react';
import { Sun, Moon, Bell, RefreshCw, Wifi } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';

interface HeaderProps {
  title: string;
  subtitle?: string;
  onRefresh?: () => void;
  loading?: boolean;
}

const Header: React.FC<HeaderProps> = ({ title, subtitle, onRefresh, loading }) => {
  const { theme, toggleTheme, isDark } = useTheme();
  const [currentTime, setCurrentTime] = useState(new Date());

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const formatTime = (date: Date) =>
    date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

  const formatDate = (date: Date) =>
    date.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });

  return (
    <header style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '0 24px',
      height: '72px',
      borderBottom: '1px solid var(--border-secondary)',
      background: 'var(--bg-secondary)',
      backdropFilter: 'blur(12px)',
      WebkitBackdropFilter: 'blur(12px)',
      position: 'sticky',
      top: 0,
      zIndex: 50,
      flexShrink: 0,
    }}>
      {/* Page Title */}
      <div>
        <h1 style={{
          fontSize: '1.2rem',
          fontWeight: 700,
          color: 'var(--text-primary)',
          letterSpacing: '-0.02em',
          lineHeight: 1.2,
        }}>
          {title}
        </h1>
        {subtitle && (
          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '1px' }}>
            {subtitle}
          </p>
        )}
      </div>

      {/* Right Controls */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        {/* Live Clock */}
        <div style={{
          display: 'flex', alignItems: 'center', gap: '8px',
          padding: '6px 14px',
          background: 'var(--bg-input)',
          border: '1px solid var(--border-secondary)',
          borderRadius: '8px',
        }}>
          <Wifi size={12} color="#22c55e" />
          <span style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.8rem',
            color: 'var(--text-secondary)',
          }}>
            {formatTime(currentTime)}
          </span>
          <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
            {formatDate(currentTime)}
          </span>
        </div>

        {/* Refresh */}
        {onRefresh && (
          <button
            id="header-refresh-btn"
            onClick={onRefresh}
            className="btn btn-ghost"
            style={{ padding: '6px 10px' }}
            title="Refresh data"
          >
            <RefreshCw
              size={15}
              style={{ animation: loading ? 'rotate 1s linear infinite' : 'none' }}
            />
          </button>
        )}

        {/* Notification Bell */}
        <button
          id="header-notifications-btn"
          className="btn btn-ghost"
          style={{ padding: '6px 10px', position: 'relative' }}
          title="Notifications"
        >
          <Bell size={15} />
          <span style={{
            position: 'absolute', top: '4px', right: '4px',
            width: '8px', height: '8px',
            background: '#ef4444',
            borderRadius: '50%',
            border: '2px solid var(--bg-secondary)',
          }} />
        </button>

        {/* Theme Toggle */}
        <button
          id="header-theme-toggle"
          onClick={toggleTheme}
          className="btn btn-ghost"
          style={{ padding: '6px 10px' }}
          title={`Switch to ${isDark ? 'light' : 'dark'} mode`}
        >
          {isDark
            ? <Sun size={15} color="#eab308" />
            : <Moon size={15} color="#7c3aed" />
          }
        </button>
      </div>
    </header>
  );
};

export default Header;
