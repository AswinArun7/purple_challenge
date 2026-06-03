import React from 'react';
import type { AlertSeverity } from '../types';

interface AlertBadgeProps {
  severity: AlertSeverity;
  pulse?: boolean;
}

const CONFIG: Record<AlertSeverity, { label: string; className: string }> = {
  CRITICAL: { label: 'Critical', className: 'badge badge-critical' },
  HIGH:     { label: 'High',     className: 'badge badge-high' },
  MEDIUM:   { label: 'Medium',   className: 'badge badge-medium' },
  LOW:      { label: 'Low',      className: 'badge badge-low' },
};

const AlertBadge: React.FC<AlertBadgeProps> = ({ severity, pulse = false }) => {
  const { label, className } = CONFIG[severity];
  return (
    <span className={className}>
      {pulse && severity === 'CRITICAL' && (
        <span className="status-dot critical" style={{ width: '6px', height: '6px' }} />
      )}
      {label}
    </span>
  );
};

export default AlertBadge;
