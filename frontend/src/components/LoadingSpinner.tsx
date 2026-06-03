import React from 'react';
import { Loader2 } from 'lucide-react';

interface LoadingSpinnerProps {
  message?: string;
  size?: number;
}

const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({
  message = 'Loading data...',
  size = 32,
}) => (
  <div style={{
    display: 'flex', flexDirection: 'column',
    alignItems: 'center', justifyContent: 'center',
    minHeight: '300px', gap: '16px',
  }}>
    <Loader2
      size={size}
      color="var(--color-primary-light)"
      style={{ animation: 'rotate 1s linear infinite' }}
    />
    <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>{message}</p>
  </div>
);

export default LoadingSpinner;
