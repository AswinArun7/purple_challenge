import React from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

interface KPICardProps {
  id: string;
  title: string;
  value: string | number;
  unit?: string;
  change?: number;
  changeSuffix?: string;
  icon: React.ReactNode;
  iconColor: string;
  iconBg: string;
  status?: 'normal' | 'warning' | 'critical';
  subtitle?: string;
}

const KPICard: React.FC<KPICardProps> = ({
  id, title, value, unit, change, changeSuffix = '%',
  icon, iconColor, iconBg, status = 'normal', subtitle
}) => {
  const isPositive = change !== undefined && change > 0;
  const isNegative = change !== undefined && change < 0;
  const isNeutral  = change === undefined || change === 0;

  const changeColor = isPositive ? '#22c55e' : isNegative ? '#ef4444' : 'var(--text-muted)';
  const statusBorder = status === 'critical'
    ? '1px solid rgba(239,68,68,0.3)'
    : status === 'warning'
    ? '1px solid rgba(249,115,22,0.3)'
    : 'var(--border-card)';

  return (
    <div
      id={id}
      className="card animate-fade-in"
      style={{
        padding: '20px',
        border: statusBorder,
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Background accent */}
      <div style={{
        position: 'absolute', top: 0, right: 0,
        width: '80px', height: '80px',
        background: `radial-gradient(circle at 70% 30%, ${iconBg}33, transparent 70%)`,
        borderRadius: '0 16px 0 0',
        pointerEvents: 'none',
      }} />

      {/* Header row */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '16px' }}>
        <span style={{
          fontSize: '0.78rem', fontWeight: 600,
          color: 'var(--text-muted)',
          textTransform: 'uppercase', letterSpacing: '0.06em',
        }}>
          {title}
        </span>
        <div style={{
          width: '36px', height: '36px',
          background: iconBg,
          borderRadius: '10px',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          flexShrink: 0,
        }}>
          {React.cloneElement(icon as React.ReactElement<any>, { size: 18, color: iconColor })}
        </div>
      </div>

      {/* Value */}
      <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px', marginBottom: '8px' }}>
        <span style={{
          fontSize: '2rem', fontWeight: 800,
          color: 'var(--text-primary)',
          letterSpacing: '-0.03em',
          lineHeight: 1,
        }}>
          {typeof value === 'number' ? value.toLocaleString() : value}
        </span>
        {unit && (
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)', fontWeight: 500 }}>
            {unit}
          </span>
        )}
      </div>

      {/* Change indicator */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
        {!isNeutral && (
          <div style={{
            display: 'flex', alignItems: 'center', gap: '3px',
            color: changeColor, fontSize: '0.78rem', fontWeight: 600,
          }}>
            {isPositive ? <TrendingUp size={13} /> : <TrendingDown size={13} />}
            {isPositive ? '+' : ''}{change}{changeSuffix}
          </div>
        )}
        {isNeutral && <Minus size={13} color="var(--text-muted)" />}
        {subtitle && (
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            {subtitle}
          </span>
        )}
      </div>
    </div>
  );
};

export default KPICard;
