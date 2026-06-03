import React from 'react';
import {
  AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import {
  Users, Clock, AlertTriangle, TrendingUp,
  ShoppingBag, Percent, Activity
} from 'lucide-react';
import Header from '../components/Header';
import KPICard from '../components/KPICard';
import LoadingSpinner from '../components/LoadingSpinner';
import { useApi } from '../hooks/useApi';
import { dashboardApi } from '../services/api';

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: 'var(--bg-tertiary)', border: '1px solid var(--border-card)',
      borderRadius: '10px', padding: '12px 16px', boxShadow: 'var(--shadow-card)',
    }}>
      <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginBottom: '6px' }}>{label}</p>
      {payload.map((entry: any, i: number) => (
        <p key={i} style={{ color: entry.color, fontSize: '0.85rem', fontWeight: 600 }}>
          {entry.name}: {entry.value}
        </p>
      ))}
    </div>
  );
};

const Dashboard: React.FC = () => {
  const { data, loading, error, refetch } = useApi(
    () => dashboardApi.getDashboard(),
    [],
    30000 // auto-refresh every 30s
  );

  if (loading && !data) return (
    <>
      <Header title="Dashboard" subtitle="Store overview & real-time KPIs" />
      <div className="page-content"><LoadingSpinner message="Loading dashboard data..." /></div>
    </>
  );

  if (error) return (
    <>
      <Header title="Dashboard" />
      <div className="page-content">
        <div style={{
          padding: '24px', background: 'rgba(239,68,68,0.08)',
          border: '1px solid rgba(239,68,68,0.2)', borderRadius: '12px',
          color: '#ef4444', textAlign: 'center',
        }}>
          <AlertTriangle size={32} style={{ marginBottom: '8px' }} />
          <p>Failed to load dashboard: {error}</p>
          <p style={{ fontSize: '0.8rem', marginTop: '8px', color: 'var(--text-muted)' }}>
            Make sure the backend is running on http://localhost:8000
          </p>
        </div>
      </div>
    </>
  );

  const kpis = data?.kpis;

  return (
    <>
      <Header
        title="Dashboard"
        subtitle={`${data?.store_name} · ${data?.date}`}
        onRefresh={refetch}
        loading={loading}
      />
      <div className="page-content">
        {/* KPI Cards */}
        <div className="kpi-grid">
          <KPICard
            id="kpi-footfall"
            title="Total Footfall Today"
            value={kpis?.total_footfall_today ?? 0}
            change={kpis?.footfall_change_pct}
            changeSuffix="% vs yesterday"
            icon={<Users />}
            iconColor="#7c3aed"
            iconBg="rgba(124,58,237,0.15)"
            subtitle="vs yesterday"
          />
          <KPICard
            id="kpi-active"
            title="Active Customers"
            value={kpis?.active_customers ?? 0}
            icon={<Activity />}
            iconColor="#22c55e"
            iconBg="rgba(34,197,94,0.15)"
            subtitle="currently in store"
          />
          <KPICard
            id="kpi-dwell"
            title="Avg Dwell Time"
            value={kpis?.avg_dwell_time ?? 0}
            unit="min"
            change={kpis?.dwell_change_pct}
            changeSuffix="%"
            icon={<Clock />}
            iconColor="#06b6d4"
            iconBg="rgba(6,182,212,0.15)"
            subtitle="per customer"
          />
          <KPICard
            id="kpi-queue"
            title="Queue Length"
            value={kpis?.queue_length ?? 0}
            icon={<ShoppingBag />}
            iconColor={kpis && kpis.queue_length >= kpis.queue_threshold ? '#ef4444' : '#f97316'}
            iconBg={kpis && kpis.queue_length >= kpis.queue_threshold ? 'rgba(239,68,68,0.15)' : 'rgba(249,115,22,0.15)'}
            subtitle={`threshold: ${kpis?.queue_threshold}`}
            status={kpis && kpis.queue_length >= kpis.queue_threshold ? 'critical' : 'normal'}
          />
          <KPICard
            id="kpi-alerts"
            title="Active Alerts"
            value={kpis?.total_alerts ?? 0}
            icon={<AlertTriangle />}
            iconColor="#eab308"
            iconBg="rgba(234,179,8,0.15)"
            subtitle={`${kpis?.critical_alerts} critical`}
            status={kpis && kpis.critical_alerts > 0 ? 'warning' : 'normal'}
          />
          <KPICard
            id="kpi-conversion"
            title="Conversion Rate"
            value={`${kpis?.conversion_rate ?? 0}`}
            unit="%"
            icon={<Percent />}
            iconColor="#a855f7"
            iconBg="rgba(168,85,247,0.15)"
            subtitle="visitors → purchase"
          />
        </div>

        {/* Footfall Trend + Zone Occupancy */}
        <div className="charts-grid">
          {/* Area Chart - Footfall Trend */}
          <div className="card">
            <div className="card-header">
              <span className="card-title">Footfall Trend — Today vs Yesterday</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span className="status-dot active" />
                <span style={{ fontSize: '0.72rem', color: '#22c55e' }}>Live</span>
              </div>
            </div>
            <div className="card-body">
              <ResponsiveContainer width="100%" height={240}>
                <AreaChart data={data?.footfall_trend || []} margin={{ top: 5, right: 10, bottom: 5, left: 0 }}>
                  <defs>
                    <linearGradient id="todayGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#7c3aed" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#7c3aed" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="yestGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#a855f7" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="#a855f7" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-secondary)" />
                  <XAxis dataKey="hour" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                  <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                  <Tooltip content={<CustomTooltip />} />
                  <Legend wrapperStyle={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }} />
                  <Area type="monotone" dataKey="today" name="Today" stroke="#7c3aed" strokeWidth={2.5} fill="url(#todayGrad)" />
                  <Area type="monotone" dataKey="yesterday" name="Yesterday" stroke="#6b6b8a" strokeWidth={1.5} strokeDasharray="5 5" fill="url(#yestGrad)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Pie - Zone Occupancy */}
          <div className="card">
            <div className="card-header">
              <span className="card-title">Live Zone Occupancy</span>
            </div>
            <div className="card-body">
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie
                    data={data?.zone_occupancy || []}
                    dataKey="current_count"
                    nameKey="zone"
                    cx="50%" cy="50%"
                    outerRadius={80}
                    innerRadius={45}
                    paddingAngle={3}
                  >
                    {data?.zone_occupancy.map((entry, i) => (
                      <Cell key={i} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val: number, name: string) => [`${val} customers`, name]}
                    contentStyle={{
                      background: 'var(--bg-tertiary)',
                      border: '1px solid var(--border-card)',
                      borderRadius: '8px',
                      fontSize: '0.8rem',
                    }}
                  />
                  <Legend
                    formatter={(value) => (
                      <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>{value}</span>
                    )}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Dwell Time Bar Chart */}
        <div className="card">
          <div className="card-header">
            <span className="card-title">Avg Dwell Time by Zone (minutes)</span>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
              Higher dwell = stronger product engagement
            </span>
          </div>
          <div className="card-body">
            <ResponsiveContainer width="100%" height={200}>
              <BarChart
                data={data?.dwell_by_zone || []}
                margin={{ top: 5, right: 20, bottom: 5, left: 0 }}
                barSize={40}
              >
                <defs>
                  {data?.dwell_by_zone.map((zone, i) => (
                    <linearGradient key={i} id={`barGrad${i}`} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={zone.color} stopOpacity={0.9} />
                      <stop offset="100%" stopColor={zone.color} stopOpacity={0.4} />
                    </linearGradient>
                  ))}
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-secondary)" vertical={false} />
                <XAxis dataKey="zone" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 11 }} unit=" min" />
                <Tooltip
                  formatter={(val: number) => [`${val} min avg dwell`]}
                  contentStyle={{
                    background: 'var(--bg-tertiary)', border: '1px solid var(--border-card)',
                    borderRadius: '8px', fontSize: '0.8rem',
                  }}
                />
                <Bar dataKey="avg_dwell" name="Avg Dwell (min)" radius={[6, 6, 0, 0]}>
                  {data?.dwell_by_zone.map((_entry, i) => (
                    <Cell key={i} fill={`url(#barGrad${i})`} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </>
  );
};

export default Dashboard;
