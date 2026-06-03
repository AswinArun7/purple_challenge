import React from 'react';
import { Brain, TrendingUp, TrendingDown, Minus, ChevronRight, Star, Cpu, Zap } from 'lucide-react';
import Header from '../components/Header';
import LoadingSpinner from '../components/LoadingSpinner';
import AlertBadge from '../components/AlertBadge';
import { useApi } from '../hooks/useApi';
import { dashboardApi } from '../services/api';
import type { AlertSeverity } from '../types';

const AIInsights: React.FC = () => {
  const { data, loading, refetch } = useApi(() => dashboardApi.getInsights(), [], 60000);

  if (loading && !data) return (
    <>
      <Header title="AI Insights" />
      <div className="page-content"><LoadingSpinner message="Generating AI insights..." /></div>
    </>
  );

  const summary = data?.store_summary;
  const journey = data?.customer_journey_insights;

  return (
    <>
      <Header
        title="AI Store Manager"
        subtitle={`${data?.model} · ${new Date(data?.generated_at || '').toLocaleTimeString('en-IN')}`}
        onRefresh={refetch}
        loading={loading}
      />
      <div className="page-content">
        {/* AI Store Manager Summary */}
        <div className="card animate-fade-in" style={{
          marginBottom: '20px',
          background: 'linear-gradient(135deg, rgba(124,58,237,0.08), rgba(168,85,247,0.04))',
          border: '1px solid rgba(124,58,237,0.25)',
        }}>
          <div style={{ padding: '24px' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '20px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <div style={{
                  width: '48px', height: '48px',
                  background: 'linear-gradient(135deg, #7c3aed, #a855f7)',
                  borderRadius: '14px',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  boxShadow: '0 4px 16px rgba(124,58,237,0.4)',
                }}>
                  <Brain size={24} color="white" />
                </div>
                <div>
                  <h2 style={{ fontSize: '1.2rem', fontWeight: 800, color: 'var(--text-primary)' }}>
                    {summary?.title}
                  </h2>
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', margin: 0 }}>
                    {summary?.date}
                  </p>
                </div>
              </div>
              <div style={{ textAlign: 'center' }}>
                <div style={{
                  fontSize: '2.5rem', fontWeight: 900,
                  background: 'linear-gradient(135deg, #7c3aed, #a855f7)',
                  WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
                  lineHeight: 1,
                }}>
                  {summary?.overall_rating}
                </div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Overall</div>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {summary?.highlights.map((highlight, i) => (
                <div key={i} style={{
                  display: 'flex', alignItems: 'flex-start', gap: '10px',
                  padding: '10px 14px',
                  background: 'var(--bg-card)',
                  borderRadius: '8px',
                  border: '1px solid var(--border-secondary)',
                }}>
                  <div style={{
                    width: '20px', height: '20px', borderRadius: '50%',
                    background: 'rgba(124,58,237,0.15)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    flexShrink: 0,
                    fontSize: '0.65rem', fontWeight: 800, color: '#a855f7',
                  }}>
                    {i + 1}
                  </div>
                  <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>{highlight}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '20px' }}>
          {/* Zone Intelligence */}
          <div>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, marginBottom: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
              Zone Intelligence
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {data?.zone_intelligence.map(zone => (
                <div key={zone.zone} className="card" style={{ padding: '18px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <span style={{ fontSize: '1.4rem' }}>{zone.icon}</span>
                      <div>
                        <div style={{ fontWeight: 700, color: 'var(--text-primary)', fontSize: '0.95rem' }}>{zone.zone}</div>
                        <div style={{ display: 'flex', gap: '10px', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                          <span>{zone.visits} visits</span>
                          <span>·</span>
                          <span>{zone.avg_dwell} min avg</span>
                        </div>
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '0.78rem', fontWeight: 700,
                      color: zone.trend === 'up' ? '#22c55e' : zone.trend === 'down' ? '#ef4444' : '#6b6b8a'
                    }}>
                      {zone.trend === 'up' ? <TrendingUp size={14} /> : zone.trend === 'down' ? <TrendingDown size={14} /> : <Minus size={14} />}
                      {zone.trend !== 'stable' && `${zone.trend_pct > 0 ? '+' : ''}${zone.trend_pct}%`}
                    </div>
                  </div>
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '10px' }}>
                    {zone.insight}
                  </p>
                  <div style={{
                    display: 'flex', alignItems: 'center', gap: '8px',
                    padding: '8px 10px', borderRadius: '6px',
                    background: 'rgba(124,58,237,0.06)',
                    border: '1px solid rgba(124,58,237,0.15)',
                    fontSize: '0.75rem',
                  }}>
                    <ChevronRight size={12} color="#a855f7" />
                    <span style={{ color: '#a855f7', fontWeight: 600 }}>{zone.action}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Recommendations + Journey */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {/* Operational Recommendations */}
            <div>
              <h3 style={{ fontSize: '0.95rem', fontWeight: 700, marginBottom: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                Operational Recommendations
              </h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {data?.operational_recommendations.map((rec, i) => (
                  <div key={i} className="card" style={{
                    padding: '16px',
                    borderLeft: `3px solid ${
                      rec.priority === 'CRITICAL' ? '#ef4444' :
                      rec.priority === 'HIGH' ? '#f97316' :
                      rec.priority === 'MEDIUM' ? '#eab308' : '#22c55e'
                    }`,
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px' }}>
                      <span style={{ fontSize: '1.1rem' }}>{rec.icon}</span>
                      <AlertBadge severity={rec.priority as AlertSeverity} />
                    </div>
                    <h4 style={{ fontSize: '0.875rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '6px' }}>
                      {rec.title}
                    </h4>
                    <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '8px' }}>
                      {rec.description}
                    </p>
                    <div style={{
                      display: 'flex', alignItems: 'center', gap: '6px',
                      padding: '5px 8px', borderRadius: '5px',
                      background: 'rgba(34,197,94,0.08)',
                      border: '1px solid rgba(34,197,94,0.2)',
                      fontSize: '0.72rem', color: '#22c55e', fontWeight: 600,
                    }}>
                      <Star size={11} />
                      {rec.estimated_impact}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Customer Journey Patterns */}
            <div className="card">
              <div className="card-header">
                <span className="card-title">Journey Patterns</span>
                <Zap size={16} color="#eab308" />
              </div>
              <div className="card-body">
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '16px' }}>
                  <div style={{ padding: '12px', background: 'var(--bg-tertiary)', borderRadius: '8px', textAlign: 'center' }}>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, color: '#a855f7' }}>
                      {journey?.avg_zones_per_visit}
                    </div>
                    <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>Avg zones/visit</div>
                  </div>
                  <div style={{ padding: '12px', background: 'var(--bg-tertiary)', borderRadius: '8px', textAlign: 'center' }}>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, color: '#06b6d4' }}>
                      {journey?.multi_zone_visitors_pct}%
                    </div>
                    <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>Multi-zone visitors</div>
                  </div>
                </div>

                <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginBottom: '8px', fontWeight: 600, textTransform: 'uppercase' }}>
                  Most Common Paths
                </div>
                {journey?.popular_sequences.map((seq, i) => (
                  <div key={i} style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                    padding: '8px 0',
                    borderBottom: i < (journey.popular_sequences.length - 1) ? '1px solid var(--border-secondary)' : 'none',
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <div style={{
                        width: '20px', height: '20px', borderRadius: '6px',
                        background: 'rgba(124,58,237,0.15)',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        fontSize: '0.65rem', fontWeight: 800, color: '#a855f7',
                      }}>
                        {i + 1}
                      </div>
                      <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                        {seq.path}
                      </span>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--text-primary)' }}>{seq.count}</div>
                      <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>{seq.pct}%</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Pipeline Status */}
            <div className="card">
              <div className="card-header">
                <span className="card-title">AI Pipeline Status</span>
                <Cpu size={14} color="#22c55e" />
              </div>
              <div className="card-body">
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  {Object.entries(data?.pipeline_status || {}).slice(0, 7).map(([key, val]) => (
                    <div key={key} style={{
                      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                      padding: '6px 10px',
                      background: 'var(--bg-tertiary)',
                      borderRadius: '6px',
                    }}>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                        {key}
                      </span>
                      <span style={{
                        fontSize: '0.72rem', fontWeight: 600,
                        color: String(val).includes('ACTIVE') || String(val).includes('RUNNING') || String(val).includes('CONNECTED') ? '#22c55e' : 'var(--text-primary)',
                        fontFamily: 'var(--font-mono)',
                      }}>
                        {String(val)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
};

export default AIInsights;
