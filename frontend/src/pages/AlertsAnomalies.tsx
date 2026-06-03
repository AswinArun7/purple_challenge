import React, { useState } from 'react';
import { AlertTriangle, CheckCircle, Clock, MapPin, Lightbulb } from 'lucide-react';
import Header from '../components/Header';
import AlertBadge from '../components/AlertBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { useApi } from '../hooks/useApi';
import { dashboardApi } from '../services/api';
import type { AlertSeverity } from '../types';

const AlertsAnomalies: React.FC = () => {
  const [filter, setFilter] = useState<'ALL' | AlertSeverity>('ALL');
  const [showResolved, setShowResolved] = useState(false);

  const { data, loading, refetch } = useApi(() => dashboardApi.getAlerts(), [], 15000);

  const ALERT_TYPE_LABELS: Record<string, string> = {
    QUEUE_CONGESTION: '🧾 Queue Congestion',
    FOOTFALL_SPIKE:   '📈 Footfall Spike',
    DWELL_ANOMALY:    '⏱ Dwell Anomaly',
    LOW_ACTIVITY:     '📉 Low Activity',
    ZONE_OVERCROWDING:'👥 Overcrowding',
    SYSTEM_ALERT:     '⚙️ System Alert',
  };

  const filtered = (data?.alerts || []).filter(a => {
    const matchSeverity = filter === 'ALL' || a.severity === filter;
    const matchResolved = showResolved ? true : !a.resolved;
    return matchSeverity && matchResolved;
  });

  if (loading && !data) return (
    <>
      <Header title="Alerts & Anomalies" />
      <div className="page-content"><LoadingSpinner message="Loading alerts..." /></div>
    </>
  );

  return (
    <>
      <Header
        title="Alerts & Anomalies"
        subtitle={`${data?.active ?? 0} active alerts · AI anomaly detection engine`}
        onRefresh={refetch}
        loading={loading}
      />
      <div className="page-content">
        {/* Severity Summary */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px', marginBottom: '20px' }}>
          {(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as AlertSeverity[]).map(severity => {
            const count = data?.by_severity[severity] ?? 0;
            const colors: Record<string, string> = {
              CRITICAL: '#ef4444', HIGH: '#f97316', MEDIUM: '#eab308', LOW: '#22c55e'
            };
            const color = colors[severity];
            return (
              <div
                key={severity}
                className="card"
                style={{
                  padding: '18px', cursor: 'pointer',
                  border: filter === severity ? `1px solid ${color}50` : undefined,
                  background: filter === severity ? `${color}0d` : undefined,
                }}
                onClick={() => setFilter(filter === severity ? 'ALL' : severity)}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                  <AlertBadge severity={severity} />
                  <div style={{
                    width: '8px', height: '8px', borderRadius: '50%',
                    background: color,
                    boxShadow: count > 0 ? `0 0 8px ${color}` : 'none',
                    animation: count > 0 && severity === 'CRITICAL' ? 'pulse-red 1.5s infinite' : 'none',
                  }} />
                </div>
                <div style={{ fontSize: '2rem', fontWeight: 800, color }}>{count}</div>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Active alerts</div>
              </div>
            );
          })}
        </div>

        {/* Filters */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '16px' }}>
          <button
            className={`btn ${filter === 'ALL' ? 'btn-primary' : 'btn-ghost'}`}
            style={{ padding: '6px 14px', fontSize: '0.78rem' }}
            onClick={() => setFilter('ALL')}
          >
            All Alerts
          </button>
          <div style={{ flex: 1 }} />
          <label style={{
            display: 'flex', alignItems: 'center', gap: '6px',
            fontSize: '0.8rem', color: 'var(--text-secondary)', cursor: 'pointer',
          }}>
            <input
              type="checkbox"
              checked={showResolved}
              onChange={e => setShowResolved(e.target.checked)}
              style={{ accentColor: 'var(--color-primary)' }}
            />
            Show resolved
          </label>
        </div>

        {/* Alert List */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {filtered.length === 0 ? (
            <div className="card" style={{ padding: '60px', textAlign: 'center' }}>
              <CheckCircle size={40} color="#22c55e" style={{ margin: '0 auto 12px' }} />
              <p style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>No alerts match your filters</p>
            </div>
          ) : (
            filtered.map(alert => {
              const severityColors: Record<string, string> = {
                CRITICAL: '#ef4444', HIGH: '#f97316', MEDIUM: '#eab308', LOW: '#22c55e'
              };
              const color = severityColors[alert.severity];
              return (
                <div
                  key={alert.alert_id}
                  className="card animate-fade-in"
                  style={{
                    padding: '20px',
                    borderLeft: `4px solid ${alert.resolved ? 'var(--border-secondary)' : color}`,
                    opacity: alert.resolved ? 0.65 : 1,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: '16px' }}>
                    <div style={{
                      width: '40px', height: '40px', flexShrink: 0,
                      background: `${color}15`,
                      border: `1px solid ${color}30`,
                      borderRadius: '10px',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                    }}>
                      <AlertTriangle size={18} color={color} />
                    </div>

                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap', marginBottom: '6px' }}>
                        <AlertBadge severity={alert.severity} pulse={!alert.resolved} />
                        <span style={{
                          fontSize: '0.78rem', fontWeight: 600,
                          color: 'var(--text-secondary)',
                          padding: '2px 8px', borderRadius: '4px',
                          background: 'var(--bg-tertiary)',
                        }}>
                          {ALERT_TYPE_LABELS[alert.alert_type] || alert.alert_type}
                        </span>
                        {alert.zone && (
                          <span style={{ display: 'flex', alignItems: 'center', gap: '3px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                            <MapPin size={11} />
                            {alert.zone}
                          </span>
                        )}
                        {alert.resolved && (
                          <span className="badge badge-active">
                            <CheckCircle size={10} style={{ marginRight: '2px' }} /> Resolved
                          </span>
                        )}
                        <span style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '4px', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                          <Clock size={11} /> {alert.time_ago}
                        </span>
                      </div>

                      <p style={{ fontSize: '0.875rem', color: 'var(--text-primary)', marginBottom: '10px', fontWeight: 500 }}>
                        {alert.message}
                      </p>

                      <div style={{
                        display: 'flex', alignItems: 'flex-start', gap: '8px',
                        padding: '10px 12px',
                        background: 'rgba(124,58,237,0.06)',
                        border: '1px solid rgba(124,58,237,0.15)',
                        borderRadius: '8px',
                      }}>
                        <Lightbulb size={14} color="#a855f7" style={{ flexShrink: 0, marginTop: '1px' }} />
                        <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', margin: 0 }}>
                          <strong style={{ color: '#a855f7' }}>AI Recommendation: </strong>
                          {alert.recommendation}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </>
  );
};

export default AlertsAnomalies;
