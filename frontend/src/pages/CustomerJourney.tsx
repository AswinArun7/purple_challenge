import React, { useState } from 'react';
import { ChevronLeft, ChevronRight, Search, Filter } from 'lucide-react';
import Header from '../components/Header';
import LoadingSpinner from '../components/LoadingSpinner';
import { useApi } from '../hooks/useApi';
import { dashboardApi } from '../services/api';

const CustomerJourney: React.FC = () => {
  const [page, setPage] = useState(1);
  const [filter, setFilter] = useState<'ALL' | 'IN_STORE' | 'EXITED'>('ALL');
  const [search, setSearch] = useState('');

  const { data, loading, refetch } = useApi(
    () => dashboardApi.getCustomers(page, 15),
    [page],
    30000
  );

  const formatTime = (iso: string | null) => {
    if (!iso) return '—';
    return new Date(iso).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
  };

  const filteredCustomers = (data?.customers || []).filter(c => {
    const matchFilter = filter === 'ALL' || c.status === filter;
    const matchSearch = !search || c.customer_id.toLowerCase().includes(search.toLowerCase());
    return matchFilter && matchSearch;
  });

  if (loading && !data) return (
    <>
      <Header title="Customer Journey" />
      <div className="page-content"><LoadingSpinner message="Loading customer data..." /></div>
    </>
  );

  return (
    <>
      <Header
        title="Customer Journey"
        subtitle={`${data?.active_count ?? 0} customers currently in store`}
        onRefresh={refetch}
        loading={loading}
      />
      <div className="page-content">
        {/* Summary Row */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px', marginBottom: '20px' }}>
          {[
            { label: 'Total Today', value: data?.total, color: '#7c3aed' },
            { label: 'In-Store', value: data?.active_count, color: '#22c55e' },
            { label: 'Exited', value: (data?.total ?? 0) - (data?.active_count ?? 0), color: '#6b6b8a' },
            { label: 'Avg Zones/Visit', value: '2.4', color: '#06b6d4' },
          ].map(({ label, value, color }) => (
            <div key={label} className="card" style={{ padding: '16px' }}>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                {label}
              </div>
              <div style={{ fontSize: '1.8rem', fontWeight: 800, color }}>
                {value ?? '—'}
              </div>
            </div>
          ))}
        </div>

        {/* Filters */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px' }}>
          <div style={{
            display: 'flex', alignItems: 'center', gap: '8px',
            padding: '8px 14px',
            background: 'var(--bg-card)', border: '1px solid var(--border-secondary)',
            borderRadius: '8px', flex: 1, maxWidth: '280px',
          }}>
            <Search size={15} color="var(--text-muted)" />
            <input
              type="text"
              placeholder="Search customer ID..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              style={{
                background: 'none', border: 'none', outline: 'none',
                color: 'var(--text-primary)', fontSize: '0.875rem',
                width: '100%', fontFamily: 'var(--font-sans)',
              }}
            />
          </div>
          <div style={{ display: 'flex', gap: '6px' }}>
            {(['ALL', 'IN_STORE', 'EXITED'] as const).map(f => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`btn ${filter === f ? 'btn-primary' : 'btn-ghost'}`}
                style={{ padding: '6px 14px', fontSize: '0.78rem' }}
              >
                {f.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        {/* Table */}
        <div className="card">
          <div className="table-container" style={{ margin: '0' }}>
            <table>
              <thead>
                <tr>
                  <th>Customer ID</th>
                  <th>Track ID</th>
                  <th>Entry Time</th>
                  <th>Exit Time</th>
                  <th>Dwell Time</th>
                  <th>Customer Journey Path</th>
                  <th>Zones</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredCustomers.map(customer => (
                  <tr key={customer.customer_id}>
                    <td>
                      <span style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.8rem',
                        color: 'var(--text-accent)', fontWeight: 600,
                      }}>
                        {customer.customer_id}
                      </span>
                    </td>
                    <td>
                      <span style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.78rem',
                        color: 'var(--text-muted)',
                      }}>
                        #{customer.track_id}
                      </span>
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem' }}>
                      {formatTime(customer.entry_time)}
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem' }}>
                      {formatTime(customer.exit_time)}
                    </td>
                    <td>
                      <span style={{
                        fontFamily: 'var(--font-mono)', fontWeight: 600,
                        color: customer.dwell_time > 20 ? '#f97316' : 'var(--text-primary)',
                      }}>
                        {customer.dwell_time.toFixed(1)} min
                      </span>
                    </td>
                    <td>
                      <div className="journey-path">
                        {customer.journey_path.map((zone, i) => (
                          <React.Fragment key={`${zone}-${i}`}>
                            <span className="journey-step"
                              style={{
                                color: zone === 'Billing' ? '#22c55e' :
                                       zone === customer.current_zone ? '#a855f7' :
                                       'var(--text-secondary)',
                                borderColor: zone === customer.current_zone ? 'rgba(168,85,247,0.4)' : undefined,
                              }}>
                              {zone}
                            </span>
                            {i < customer.journey_path.length - 1 && (
                              <span className="journey-arrow">→</span>
                            )}
                          </React.Fragment>
                        ))}
                      </div>
                    </td>
                    <td>
                      <span style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.82rem',
                        color: 'var(--text-muted)',
                      }}>
                        {customer.zones_visited}
                      </span>
                    </td>
                    <td>
                      <span className={customer.status === 'IN_STORE' ? 'badge badge-active' : 'badge badge-exited'}>
                        {customer.status === 'IN_STORE' ? '● In Store' : 'Exited'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div style={{
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            padding: '14px 20px',
            borderTop: '1px solid var(--border-secondary)',
          }}>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              Page {page} of {data?.total_pages ?? 1} · {data?.total ?? 0} total customers
            </span>
            <div style={{ display: 'flex', gap: '6px' }}>
              <button
                className="btn btn-ghost"
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page <= 1}
                style={{ padding: '6px 10px', opacity: page <= 1 ? 0.4 : 1 }}
              >
                <ChevronLeft size={15} />
              </button>
              <button
                className="btn btn-ghost"
                onClick={() => setPage(p => Math.min(data?.total_pages ?? 1, p + 1))}
                disabled={page >= (data?.total_pages ?? 1)}
                style={{ padding: '6px 10px', opacity: page >= (data?.total_pages ?? 1) ? 0.4 : 1 }}
              >
                <ChevronRight size={15} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
};

export default CustomerJourney;
