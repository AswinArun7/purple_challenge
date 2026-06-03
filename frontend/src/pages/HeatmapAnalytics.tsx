import React from 'react';
import { MapPin, TrendingUp, Users, Clock, Award } from 'lucide-react';
import Header from '../components/Header';
import LoadingSpinner from '../components/LoadingSpinner';
import { useApi } from '../hooks/useApi';
import { dashboardApi } from '../services/api';
import type { ZoneDensity } from '../types';

const HeatmapAnalytics: React.FC = () => {
  const { data, loading, refetch } = useApi(() => dashboardApi.getHeatmap(), [], 60000);

  if (loading && !data) return (
    <>
      <Header title="Heatmap Analytics" />
      <div className="page-content"><LoadingSpinner message="Loading heatmap data..." /></div>
    </>
  );

  const maxCount = Math.max(...(data?.zones.map(z => z.count) || [1]));

  const getHeatColor = (intensity: number) => {
    if (intensity > 0.85) return '#ef4444';
    if (intensity > 0.65) return '#f97316';
    if (intensity > 0.45) return '#eab308';
    if (intensity > 0.25) return '#22c55e';
    return '#3b82f6';
  };

  return (
    <>
      <Header
        title="Heatmap Analytics"
        subtitle="Zone-wise customer engagement and spatial intelligence"
        onRefresh={refetch}
        loading={loading}
      />
      <div className="page-content">
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: '20px', marginBottom: '20px' }}>
          {/* Store Floor Heatmap */}
          <div className="card">
            <div className="card-header">
              <span className="card-title">Store Floor Heatmap — Today</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                {[
                  { label: 'Low', color: '#3b82f6' },
                  { label: 'Medium', color: '#22c55e' },
                  { label: 'High', color: '#f97316' },
                  { label: 'Peak', color: '#ef4444' },
                ].map(({ label, color }) => (
                  <div key={label} style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <div style={{ width: '10px', height: '10px', background: color, borderRadius: '2px' }} />
                    <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>{label}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="card-body">
              {/* SVG Store Floor Plan */}
              <div style={{
                width: '100%',
                aspectRatio: '16/9',
                position: 'relative',
                background: 'var(--bg-tertiary)',
                borderRadius: '12px',
                overflow: 'hidden',
                border: '1px solid var(--border-secondary)',
              }}>
                <svg viewBox="0 0 100 60" style={{ width: '100%', height: '100%' }}>
                  {/* Store boundary */}
                  <rect x="1" y="1" width="98" height="58" fill="none" stroke="var(--border-primary)" strokeWidth="0.5" rx="1" />

                  {/* Zone rectangles */}
                  {data?.zones.map((zone: ZoneDensity, i) => {
                    const heatColor = getHeatColor(zone.intensity);
                    return (
                      <g key={zone.zone}>
                        <rect
                          x={zone.x + 0.5} y={zone.y * 0.6 + 1}
                          width={zone.w - 1} height={zone.h * 0.6 - 1}
                          fill={heatColor}
                          fillOpacity={0.15 + zone.intensity * 0.3}
                          stroke={heatColor}
                          strokeWidth="0.5"
                          strokeOpacity={0.5}
                          rx="1"
                        />
                        {/* Zone label */}
                        <text
                          x={zone.x + zone.w / 2}
                          y={zone.y * 0.6 + zone.h * 0.3}
                          textAnchor="middle"
                          fill={heatColor}
                          fontSize="3"
                          fontWeight="bold"
                          fontFamily="Inter, sans-serif"
                        >
                          {zone.zone.toUpperCase()}
                        </text>
                        <text
                          x={zone.x + zone.w / 2}
                          y={zone.y * 0.6 + zone.h * 0.3 + 4}
                          textAnchor="middle"
                          fill="var(--text-muted)"
                          fontSize="2.5"
                          fontFamily="Inter, sans-serif"
                        >
                          {zone.count} visits
                        </text>
                        {/* Intensity dots */}
                        {Array.from({ length: Math.round(zone.intensity * 8) }).map((_, di) => (
                          <circle
                            key={di}
                            cx={zone.x + 3 + (di % 4) * 6 + Math.random() * 4}
                            cy={zone.y * 0.6 + 10 + Math.floor(di / 4) * 6}
                            r="1.2"
                            fill={heatColor}
                            fillOpacity={0.6}
                          />
                        ))}
                      </g>
                    );
                  })}

                  {/* Entrance label */}
                  <text x="48" y="58" textAnchor="middle" fill="var(--text-muted)" fontSize="2.5" fontFamily="Inter, sans-serif">
                    ▲ ENTRANCE
                  </text>
                </svg>
              </div>
            </div>
          </div>

          {/* Zone Ranking */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {/* Most visited */}
            <div className="card">
              <div className="card-header">
                <span className="card-title">Most Visited Zones</span>
                <Award size={16} color="#eab308" />
              </div>
              <div className="card-body">
                {data?.most_visited.map((zone, i) => (
                  <div key={zone.zone} style={{
                    display: 'flex', alignItems: 'center', gap: '10px',
                    padding: '10px 0',
                    borderBottom: i < 2 ? '1px solid var(--border-secondary)' : 'none',
                  }}>
                    <div style={{
                      width: '28px', height: '28px', borderRadius: '8px',
                      background: `${zone.color}22`, border: `1px solid ${zone.color}44`,
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      fontSize: '0.8rem', fontWeight: 800, color: zone.color, flexShrink: 0,
                    }}>
                      {i + 1}
                    </div>
                    <div style={{ flex: 1 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                          {zone.zone}
                        </span>
                        <span style={{ fontSize: '0.78rem', fontWeight: 700, color: zone.color }}>
                          {zone.count}
                        </span>
                      </div>
                      <div style={{
                        height: '4px', background: 'var(--bg-tertiary)',
                        borderRadius: '2px', marginTop: '6px',
                      }}>
                        <div style={{
                          height: '100%', width: `${(zone.count / maxCount) * 100}%`,
                          background: zone.color, borderRadius: '2px',
                          transition: 'width 1s ease',
                        }} />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Engagement Summary */}
            <div className="card">
              <div className="card-header">
                <span className="card-title">Engagement Scores</span>
              </div>
              <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {data?.engagement_by_zone.map(z => (
                  <div key={z.zone}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                      <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>{z.zone}</span>
                      <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                        {z.engagement_score}
                      </span>
                    </div>
                    <div style={{ height: '6px', background: 'var(--bg-tertiary)', borderRadius: '3px' }}>
                      <div style={{
                        height: '100%',
                        width: `${z.engagement_score}%`,
                        background: `linear-gradient(90deg, #7c3aed, #a855f7)`,
                        borderRadius: '3px',
                        transition: 'width 1.2s ease',
                      }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Zone Analytics Table */}
        <div className="card">
          <div className="card-header">
            <span className="card-title">Zone-wise Analytics Summary</span>
          </div>
          <div className="table-container" style={{ margin: '0 20px 20px' }}>
            <table>
              <thead>
                <tr>
                  <th><MapPin size={12} style={{ marginRight: '4px' }} />Zone</th>
                  <th><Users size={12} style={{ marginRight: '4px' }} />Visit Count</th>
                  <th><Clock size={12} style={{ marginRight: '4px' }} />Avg Dwell (min)</th>
                  <th>Peak Hour</th>
                  <th><TrendingUp size={12} style={{ marginRight: '4px' }} />Engagement</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data?.engagement_by_zone.map(z => (
                  <tr key={z.zone}>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <div style={{
                          width: '8px', height: '8px', borderRadius: '2px',
                          background: data.zones.find(dz => dz.zone === z.zone)?.color || '#7c3aed',
                        }} />
                        <strong>{z.zone}</strong>
                      </div>
                    </td>
                    <td>
                      <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 600 }}>
                        {z.visits.toLocaleString()}
                      </span>
                    </td>
                    <td>
                      <span style={{ fontFamily: 'var(--font-mono)' }}>{z.avg_dwell}</span>
                    </td>
                    <td>
                      <span style={{
                        padding: '2px 8px', borderRadius: '4px',
                        background: 'var(--bg-tertiary)', fontSize: '0.78rem',
                        fontFamily: 'var(--font-mono)',
                      }}>
                        {z.peak_hour}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <div style={{ flex: 1, height: '6px', background: 'var(--bg-tertiary)', borderRadius: '3px', minWidth: '80px' }}>
                          <div style={{
                            height: '100%', width: `${z.engagement_score}%`,
                            background: 'linear-gradient(90deg, #7c3aed, #a855f7)',
                            borderRadius: '3px',
                          }} />
                        </div>
                        <span style={{ fontSize: '0.78rem', fontWeight: 700, minWidth: '30px' }}>
                          {z.engagement_score}
                        </span>
                      </div>
                    </td>
                    <td>
                      <span className={
                        z.engagement_score >= 70 ? 'badge badge-active' :
                        z.engagement_score >= 40 ? 'badge badge-info' : 'badge badge-medium'
                      }>
                        {z.engagement_score >= 70 ? 'Hot Zone' : z.engagement_score >= 40 ? 'Active' : 'Low Traffic'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
};

export default HeatmapAnalytics;
