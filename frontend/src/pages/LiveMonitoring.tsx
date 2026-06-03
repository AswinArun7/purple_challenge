import React, { useState, useEffect } from 'react';
import { Video, Users, Cpu, Activity, AlertTriangle, Wifi, Eye } from 'lucide-react';
import Header from '../components/Header';
import AlertBadge from '../components/AlertBadge';
import { useApi } from '../hooks/useApi';
import { dashboardApi } from '../services/api';

const LiveMonitoring: React.FC = () => {
  const { data: alertsData } = useApi(() => dashboardApi.getAlerts(), [], 15000);
  const { data: dashData } = useApi(() => dashboardApi.getDashboard(), [], 5000);

  const [frameCount, setFrameCount] = useState(0);
  const [trackCount, setTrackCount] = useState(15);
  const [fps] = useState(25);

  useEffect(() => {
    const timer = setInterval(() => {
      setFrameCount(f => f + 1);
      setTrackCount(prev => Math.max(8, Math.min(30, prev + Math.round((Math.random() - 0.5) * 3))));
    }, 1000 / fps);
    return () => clearInterval(timer);
  }, [fps]);

  const activeAlerts = alertsData?.alerts.filter(a => !a.resolved).slice(0, 4) || [];

  return (
    <>
      <Header title="Live Monitoring" subtitle="Real-time CCTV feed analysis — YOLOv11 + ByteTrack" />
      <div className="page-content">
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: '20px' }}>
          {/* Main CCTV Feed */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div className="card" style={{ overflow: 'hidden' }}>
              {/* Camera header bar */}
              <div style={{
                padding: '12px 20px',
                background: 'rgba(0,0,0,0.4)',
                borderBottom: '1px solid var(--border-secondary)',
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <span className="status-dot critical" />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: '#ef4444', fontWeight: 600 }}>
                    ● REC
                  </span>
                  <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                    CAM-01 · Store Floor · Wide Angle
                  </span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    FRAME #{String(frameCount).padStart(6, '0')}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: '#22c55e' }}>
                    {fps} FPS
                  </span>
                </div>
              </div>

              {/* Video Feed Area */}
              <div style={{
                width: '100%', height: '420px',
                background: 'linear-gradient(135deg, #0a0a1a 0%, #0f0520 50%, #0a0a14 100%)',
                position: 'relative', overflow: 'hidden',
              }}>
                {/* Scanning line animation */}
                <div style={{
                  position: 'absolute', left: 0, right: 0, height: '2px',
                  background: 'linear-gradient(90deg, transparent, rgba(124,58,237,0.6), transparent)',
                  animation: 'scan-line 3s linear infinite',
                  zIndex: 2,
                }} />

                {/* Grid overlay */}
                <div style={{
                  position: 'absolute', inset: 0,
                  backgroundImage: `
                    linear-gradient(rgba(124,58,237,0.05) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(124,58,237,0.05) 1px, transparent 1px)
                  `,
                  backgroundSize: '60px 60px',
                  zIndex: 1,
                }} />

                {/* Zone Labels */}
                {[
                  { label: 'SKINCARE', x: '5%', y: '10%', color: '#8B5CF6' },
                  { label: 'MAKEUP', x: '38%', y: '10%', color: '#EC4899' },
                  { label: 'HAIRCARE', x: '70%', y: '10%', color: '#06B6D4' },
                  { label: 'FRAGRANCE', x: '5%', y: '60%', color: '#F59E0B' },
                  { label: 'PERSONAL CARE', x: '32%', y: '60%', color: '#10B981' },
                  { label: 'BILLING', x: '70%', y: '60%', color: '#EF4444' },
                ].map(({ label, x, y, color }) => (
                  <div key={label} style={{
                    position: 'absolute', left: x, top: y,
                    padding: '3px 8px',
                    background: `${color}22`,
                    border: `1px solid ${color}44`,
                    borderRadius: '4px',
                    fontSize: '0.65rem', fontWeight: 700,
                    color: color, fontFamily: 'var(--font-mono)',
                    zIndex: 3,
                    animation: 'blink 3s ease-in-out infinite',
                    animationDelay: `${Math.random() * 2}s`,
                  }}>
                    {label}
                  </div>
                ))}

                {/* Mock detection boxes */}
                {Array.from({ length: Math.min(trackCount, 8) }).map((_, i) => {
                  const x = 5 + (i * 11) % 80;
                  const y = 20 + (i * 17) % 60;
                  const colors = ['#8B5CF6', '#EC4899', '#06B6D4', '#22c55e', '#F59E0B'];
                  const color = colors[i % colors.length];
                  return (
                    <div key={i} style={{
                      position: 'absolute',
                      left: `${x}%`, top: `${y}%`,
                      width: '48px', height: '80px',
                      border: `1.5px solid ${color}`,
                      borderRadius: '3px',
                      zIndex: 4,
                    }}>
                      <div style={{
                        position: 'absolute', top: '-18px', left: '0',
                        fontSize: '0.6rem', fontFamily: 'var(--font-mono)',
                        color: color, background: `${color}22`,
                        padding: '1px 4px', borderRadius: '3px',
                        whiteSpace: 'nowrap',
                      }}>
                        ID:{1000 + i} {(0.92 - i * 0.02).toFixed(2)}
                      </div>
                    </div>
                  );
                })}

                {/* Corner indicators */}
                {['topleft', 'topright', 'bottomleft', 'bottomright'].map(corner => (
                  <div key={corner} style={{
                    position: 'absolute',
                    ...(corner.includes('top') ? { top: '12px' } : { bottom: '12px' }),
                    ...(corner.includes('left') ? { left: '12px' } : { right: '12px' }),
                    width: '20px', height: '20px',
                    borderTop: corner.includes('top') ? '2px solid rgba(124,58,237,0.6)' : 'none',
                    borderBottom: corner.includes('bottom') ? '2px solid rgba(124,58,237,0.6)' : 'none',
                    borderLeft: corner.includes('left') ? '2px solid rgba(124,58,237,0.6)' : 'none',
                    borderRight: corner.includes('right') ? '2px solid rgba(124,58,237,0.6)' : 'none',
                    zIndex: 5,
                  }} />
                ))}

                {/* AI Status Overlay */}
                <div style={{
                  position: 'absolute', bottom: '16px', left: '16px',
                  display: 'flex', flexDirection: 'column', gap: '6px',
                  zIndex: 5,
                }}>
                  {[
                    { label: 'YOLOv11', status: 'ACTIVE', color: '#22c55e' },
                    { label: 'ByteTrack', status: `${trackCount} tracks`, color: '#a855f7' },
                    { label: 'EventEngine', status: 'RUNNING', color: '#06b6d4' },
                  ].map(({ label, status, color }) => (
                    <div key={label} style={{
                      display: 'flex', alignItems: 'center', gap: '6px',
                      padding: '4px 10px',
                      background: 'rgba(0,0,0,0.7)',
                      border: `1px solid ${color}33`,
                      borderRadius: '6px',
                      fontSize: '0.7rem', fontFamily: 'var(--font-mono)',
                    }}>
                      <span style={{ color: color, fontSize: '0.6rem' }}>●</span>
                      <span style={{ color: 'var(--text-muted)' }}>{label}</span>
                      <span style={{ color: color, fontWeight: 600 }}>{status}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Tracking Stats Row */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '12px' }}>
              {[
                {
                  icon: <Eye size={20} color="#a855f7" />, label: 'Detected',
                  value: trackCount, sub: 'persons in frame'
                },
                {
                  icon: <Cpu size={20} color="#06b6d4" />, label: 'Active Tracks',
                  value: trackCount, sub: 'ByteTrack IDs'
                },
                {
                  icon: <Wifi size={20} color="#22c55e" />, label: 'Pipeline FPS',
                  value: fps, sub: 'frames/second'
                },
              ].map(({ icon, label, value, sub }) => (
                <div key={label} className="card" style={{ padding: '16px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    {icon}
                    <div>
                      <div style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--text-primary)' }}>{value}</div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{sub}</div>
                    </div>
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '8px', fontWeight: 500 }}>{label}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Right Panel - Alerts */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {/* Active Customer Count */}
            <div className="card" style={{ padding: '20px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px' }}>
                <div style={{
                  width: '40px', height: '40px',
                  background: 'rgba(124,58,237,0.15)',
                  borderRadius: '10px',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}>
                  <Users size={20} color="#a855f7" />
                </div>
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                    Customers In-Store
                  </div>
                  <div style={{ fontSize: '2.5rem', fontWeight: 800, color: 'var(--text-primary)', lineHeight: 1 }}>
                    {dashData?.kpis.active_customers ?? '--'}
                  </div>
                </div>
              </div>
              <div style={{
                display: 'flex', alignItems: 'center', gap: '6px',
                padding: '8px 12px',
                background: 'rgba(34,197,94,0.08)', border: '1px solid rgba(34,197,94,0.2)',
                borderRadius: '8px', fontSize: '0.78rem',
              }}>
                <Activity size={13} color="#22c55e" />
                <span style={{ color: '#22c55e', fontWeight: 600 }}>Tracking Active</span>
                <span style={{ color: 'var(--text-muted)', marginLeft: 'auto' }}>
                  Q: {dashData?.kpis.queue_length ?? 0}
                </span>
              </div>
            </div>

            {/* Live Alerts Panel */}
            <div className="card" style={{ flex: 1 }}>
              <div className="card-header">
                <span className="card-title">Active Alerts</span>
                <span style={{
                  fontSize: '0.72rem', padding: '2px 8px',
                  background: 'rgba(249,115,22,0.15)', color: '#f97316',
                  border: '1px solid rgba(249,115,22,0.3)', borderRadius: '4px',
                }}>
                  {activeAlerts.length} ACTIVE
                </span>
              </div>
              <div className="card-body">
                {activeAlerts.length === 0 ? (
                  <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '32px 0' }}>
                    <AlertTriangle size={32} style={{ opacity: 0.3, marginBottom: '8px' }} />
                    <p>No active alerts</p>
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                    {activeAlerts.map(alert => (
                      <div key={alert.alert_id} style={{
                        padding: '12px',
                        background: 'var(--bg-tertiary)',
                        border: '1px solid var(--border-secondary)',
                        borderRadius: '10px',
                        borderLeft: `3px solid ${
                          alert.severity === 'CRITICAL' ? '#ef4444' :
                          alert.severity === 'HIGH' ? '#f97316' :
                          alert.severity === 'MEDIUM' ? '#eab308' : '#22c55e'
                        }`,
                      }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
                          <AlertBadge severity={alert.severity} pulse />
                          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                            {alert.time_ago}
                          </span>
                        </div>
                        <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', margin: 0 }}>
                          {alert.message}
                        </p>
                        {alert.zone && (
                          <span style={{
                            fontSize: '0.68rem', color: 'var(--text-muted)',
                            marginTop: '4px', display: 'block',
                          }}>
                            📍 {alert.zone}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
};

export default LiveMonitoring;
