import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  Video, Map, Users, AlertTriangle, Brain, Zap,
  ArrowRight, ChevronDown, Activity, Eye, Shield,
  BarChart3, Cpu, Layers, GitBranch
} from 'lucide-react';

/* ─── Feature Cards Data ─────────────────────────────────────────── */
const FEATURES = [
  {
    icon: Video,
    title: 'Real-Time Monitoring',
    color: '#ef4444',
    glow: 'rgba(239,68,68,0.25)',
    items: ['YOLO Detection', 'ByteTrack Tracking', 'Live Store Monitoring'],
  },
  {
    icon: Users,
    title: 'Customer Journey Analytics',
    color: '#a855f7',
    glow: 'rgba(168,85,247,0.25)',
    items: ['Visitor Tracking', 'Journey Reconstruction', 'Dwell Analysis'],
  },
  {
    icon: Map,
    title: 'Heatmap Intelligence',
    color: '#f97316',
    glow: 'rgba(249,115,22,0.25)',
    items: ['Zone Occupancy', 'Engagement Analysis', 'Store Optimization'],
  },
  {
    icon: BarChart3,
    title: 'Queue Analytics',
    color: '#eab308',
    glow: 'rgba(234,179,8,0.25)',
    items: ['Queue Detection', 'Wait Time Analysis', 'Abandonment Detection'],
  },
  {
    icon: AlertTriangle,
    title: 'Alerts & Anomaly Detection',
    color: '#3b82f6',
    glow: 'rgba(59,130,246,0.25)',
    items: ['Footfall Spikes', 'Congestion Detection', 'Operational Alerts'],
  },
  {
    icon: Brain,
    title: 'AI Store Manager',
    color: '#22c55e',
    glow: 'rgba(34,197,94,0.25)',
    items: ['Automated Insights', 'Recommendations', 'Performance Analysis'],
  },
];

/* ─── Pipeline Steps ─────────────────────────────────────────────── */
const PIPELINE = [
  { label: 'CCTV Feed',             icon: Video,      color: '#6b7280' },
  { label: 'YOLO Detection',        icon: Eye,        color: '#ef4444' },
  { label: 'ByteTrack Tracking',    icon: Activity,   color: '#f97316' },
  { label: 'Visitor Re-ID',         icon: Users,      color: '#eab308' },
  { label: 'Zone Intelligence',     icon: Map,        color: '#a855f7' },
  { label: 'Event Engine',          icon: Zap,        color: '#7c3aed' },
  { label: 'Analytics Layer',       icon: BarChart3,  color: '#3b82f6' },
  { label: 'AI Insights Dashboard', icon: Brain,      color: '#22c55e' },
];

/* ─── Tech Stack ─────────────────────────────────────────────────── */
const TECH = [
  { label: 'Frontend',          color: '#61dafb', items: ['React', 'TypeScript', 'Vite'] },
  { label: 'Backend',           color: '#009688', items: ['FastAPI', 'SQLAlchemy', 'PostgreSQL'] },
  { label: 'Computer Vision',   color: '#ef4444', items: ['YOLO v11', 'ByteTrack', 'ReID'] },
  { label: 'Infrastructure',    color: '#2496ed', items: ['Docker', 'Docker Compose', 'Nginx'] },
];

/* ─── Dashboard Pages Showcase ───────────────────────────────────── */
const PAGES = [
  { label: 'Dashboard',         path: '/dashboard',  color: '#7c3aed', icon: BarChart3,      image: '/Dashboard.png' },
  { label: 'Live Monitoring',   path: '/monitoring', color: '#ef4444', icon: Video,          image: '/Live Monitoring.png' },
  { label: 'Heatmap Analytics', path: '/heatmap',    color: '#f97316', icon: Map,            image: '/Heatmap Analytics.png' },
  { label: 'Customer Journey',  path: '/journey',    color: '#a855f7', icon: Users,          image: '/Customer Journey.png' },
  { label: 'Alerts & Anomalies',path: '/alerts',     color: '#eab308', icon: AlertTriangle,  image: '/Alerts & Anomalies.png' },
  { label: 'AI Insights',       path: '/insights',   color: '#22c55e', icon: Brain,          image: '/AI Insights  Store Manager.png' },
];

/* ─── Component ──────────────────────────────────────────────────── */
const LandingPage: React.FC = () => {
  const [tick, setTick] = useState(0);
  const [searchQuery, setSearchQuery] = useState('');
  const [isFocused, setIsFocused] = useState(false);

  // Animate pipeline sequentially
  useEffect(() => {
    const id = setInterval(() => setTick(t => (t + 1) % PIPELINE.length), 800);
    return () => clearInterval(id);
  }, []);

  const filteredPages = PAGES.filter(p =>
    p.label.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div style={{
      minHeight: '100vh',
      background: '#f8f7ff',
      overflowX: 'hidden',
      fontFamily: 'var(--font-sans)',
      color: '#1a1033',
    }}>
      <style>{`
        @keyframes scrollDot {
          0% { transform: translateY(0); opacity: 1; }
          50% { transform: translateY(6px); opacity: 0.3; }
          100% { transform: translateY(0); opacity: 1; }
        }
        .hover-lift {
          transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .hover-lift:hover {
          transform: translateY(-2px);
        }
        .btn-free-trial {
          transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .btn-free-trial:hover {
          transform: translateY(-2px);
          box-shadow: 0 10px 25px rgba(59, 130, 246, 0.45) !important;
        }
        .btn-see-more {
          transition: all 0.2s ease;
        }
        .btn-see-more:hover {
          background: rgba(26, 16, 51, 0.05) !important;
          border-color: rgba(26, 16, 51, 0.35) !important;
        }
        .search-input-field {
          transition: all 0.3s ease;
        }
        .search-input-field:focus {
          border-color: rgba(124, 58, 237, 0.6) !important;
          box-shadow: 0 4px 24px rgba(124, 58, 237, 0.15) !important;
          background: #ffffff !important;
        }
        .search-result-item {
          transition: background 0.2s ease;
        }
        .search-result-item:hover {
          background-color: rgba(124, 58, 237, 0.06) !important;
        }
        @media (max-width: 992px) {
          .hero-grid {
            grid-template-columns: 1fr !important;
          }
          .left-column {
            padding: 40px 24px 20px 24px !important;
            text-align: center;
            align-items: center;
          }
          .right-column {
            padding: 20px 24px 40px 24px !important;
            align-items: center !important;
          }
          .welcome-heading {
            font-size: 3.8rem !important;
            margin-bottom: 24px !important;
          }
          .search-container {
            max-width: 100% !important;
          }
          .buttons-container {
            justify-content: center;
          }
          .card-nav-links {
            display: none !important;
          }
        }
        .showcase-image {
          transition: transform 0.4s ease;
        }
        .showcase-card:hover .showcase-image {
          transform: scale(1.05);
        }
      `}</style>

      {/* ───── HERO WRAPPER CONTAINER ───── */}
      <section style={{
        padding: '32px 24px 48px',
        background: 'linear-gradient(180deg, #eae6fa 0%, #f8f7ff 100%)',
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        position: 'relative',
        minHeight: '95vh',
      }}>
        {/* Floating outer layout card */}
        <div style={{
          width: '100%',
          maxWidth: '1200px',
          background: '#ffffff',
          borderRadius: '32px',
          border: '1.5px solid rgba(124, 58, 237, 0.12)',
          boxShadow: '0 25px 60px rgba(124, 58, 237, 0.08)',
          overflow: 'hidden',
          position: 'relative',
          display: 'flex',
          flexDirection: 'column',
          minHeight: '720px',
        }}>

          {/* 1️⃣ NAVBAR INTEGRATED IN CARD */}
          <header style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '24px 40px',
            borderBottom: '1px solid rgba(124, 58, 237, 0.08)',
            position: 'relative',
            zIndex: 10,
          }}>
            {/* Logo */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <svg width="28" height="28" viewBox="0 0 100 100">
                <defs>
                  <linearGradient id="logoGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#7c3aed" />
                    <stop offset="100%" stopColor="#a855f7" />
                  </linearGradient>
                </defs>
                <polygon points="15,20 65,50 15,80" fill="url(#logoGrad)" />
                <circle cx="82" cy="50" r="15" fill="url(#logoGrad)" />
              </svg>
              <div style={{ display: 'flex', flexDirection: 'column', lineHeight: 1 }}>
                <span style={{ fontWeight: 900, fontSize: '0.85rem', letterSpacing: '0.12em', color: '#1a1033' }}>PURPLLE</span>
                <span style={{ fontWeight: 500, fontSize: '0.62rem', letterSpacing: '0.22em', color: '#a855f7', marginTop: '2px' }}>SYSTEM</span>
              </div>
            </div>

            {/* Nav links */}
            <div className="card-nav-links" style={{ display: 'flex', gap: '28px', alignItems: 'center' }}>
              <a href="#pipeline" style={{ fontSize: '0.72rem', fontWeight: 800, color: '#655e8a', textDecoration: 'none', letterSpacing: '0.08em' }}>PIPELINE</a>
              <a href="#features" style={{ fontSize: '0.72rem', fontWeight: 800, color: '#655e8a', textDecoration: 'none', letterSpacing: '0.08em' }}>FEATURES</a>
              <a href="#showcase" style={{ fontSize: '0.72rem', fontWeight: 800, color: '#655e8a', textDecoration: 'none', letterSpacing: '0.08em' }}>SHOWCASE</a>
              <a href="#tech" style={{ fontSize: '0.72rem', fontWeight: 800, color: '#655e8a', textDecoration: 'none', letterSpacing: '0.08em' }}>TECH STACK</a>
            </div>

            {/* CTAs */}
            <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
              <Link to="/dashboard" style={{ textDecoration: 'none' }}>
                <button style={{
                  padding: '8px 20px',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  background: 'linear-gradient(135deg, #7c3aed, #a855f7)',
                  color: 'white',
                  border: 'none',
                  borderRadius: '9999px',
                  cursor: 'pointer',
                  boxShadow: '0 4px 15px rgba(124, 58, 237, 0.25)',
                  letterSpacing: '0.05em',
                }}
                className="hover-lift"
                >
                  LAUNCH DASHBOARD
                </button>
              </Link>
              {/* Menu icon */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', cursor: 'pointer', width: '20px' }}>
                <div style={{ height: '2px', width: '100%', background: '#1a1033', borderRadius: '2px' }} />
                <div style={{ height: '2px', width: '14px', background: '#1a1033', borderRadius: '2px', alignSelf: 'flex-end' }} />
                <div style={{ height: '2px', width: '20px', background: '#1a1033', borderRadius: '2px' }} />
              </div>
            </div>
          </header>

          {/* 2️⃣ CARD CONTENT GRID */}
          <div style={{
            display: 'grid',
            gridTemplateColumns: '1.1fr 0.9fr',
            flex: 1,
            position: 'relative',
          }}
          className="hero-grid"
          >
            {/* LEFT COLUMN: Welcome & Search */}
            <div style={{
              padding: '56px 56px 80px 56px',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              alignItems: 'flex-start',
              position: 'relative',
              zIndex: 5,
            }}
            className="left-column"
            >
              <h1 style={{
                fontSize: 'clamp(3.5rem, 6.5vw, 5.5rem)',
                fontWeight: 900,
                color: '#1a1033',
                margin: '0 0 24px 0',
                lineHeight: 0.9,
                letterSpacing: '-0.04em',
              }}
              className="welcome-heading"
              >
                Purplle.
              </h1>

              {/* Pill Search input */}
              <div style={{
                position: 'relative',
                width: '100%',
                maxWidth: '400px',
                marginBottom: '36px',
              }}
              className="search-container"
              >
                <input
                  type="text"
                  placeholder="Search modules or features..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onFocus={() => setIsFocused(true)}
                  onBlur={() => setTimeout(() => setIsFocused(false), 200)}
                  style={{
                    width: '100%',
                    padding: '16px 56px 16px 24px',
                    borderRadius: '9999px',
                    border: '1.5px solid rgba(124, 58, 237, 0.2)',
                    background: 'rgba(255, 255, 255, 0.9)',
                    backdropFilter: 'blur(8px)',
                    fontSize: '0.9rem',
                    fontWeight: 500,
                    color: '#1a1033',
                    outline: 'none',
                    boxShadow: '0 4px 20px rgba(0, 0, 0, 0.02)',
                  }}
                  className="search-input-field"
                />
                <div style={{
                  position: 'absolute',
                  right: '20px',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  color: '#7c3aed',
                  display: 'flex',
                  alignItems: 'center',
                  pointerEvents: 'none',
                }}>
                  <svg width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                    <circle cx="11" cy="11" r="8" />
                    <line x1="21" y1="21" x2="16.65" y2="16.65" />
                  </svg>
                </div>

                {/* Dropdown Quick Nav list */}
                {isFocused && (
                  <div style={{
                    position: 'absolute',
                    top: 'calc(100% + 8px)',
                    left: 0,
                    width: '100%',
                    background: '#ffffff',
                    border: '1px solid rgba(124, 58, 237, 0.12)',
                    borderRadius: '16px',
                    boxShadow: '0 12px 30px rgba(124, 58, 237, 0.1)',
                    zIndex: 100,
                    maxHeight: '220px',
                    overflowY: 'auto',
                    textAlign: 'left',
                    padding: '8px 0',
                  }}>
                    {filteredPages.map(page => {
                      const PageIcon = page.icon;
                      return (
                        <Link
                          key={page.path}
                          to={page.path}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '12px',
                            padding: '10px 16px',
                            textDecoration: 'none',
                            color: '#1a1033',
                          }}
                          className="search-result-item"
                        >
                          <div style={{
                            width: 28, height: 28, borderRadius: 8,
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            background: `${page.color}15`,
                          }}>
                            <PageIcon size={14} color={page.color} />
                          </div>
                          <span style={{ fontSize: '0.82rem', fontWeight: 600 }}>{page.label}</span>
                        </Link>
                      );
                    })}
                    {filteredPages.length === 0 && (
                      <div style={{ padding: '12px 16px', fontSize: '0.8rem', color: '#8888aa' }}>
                        No modules match your search.
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Column 1 Action buttons */}
              <div style={{ display: 'flex', gap: '14px', flexWrap: 'wrap' }} className="buttons-container">
                <Link to="/dashboard" style={{ textDecoration: 'none' }}>
                  <button style={{
                    padding: '14px 32px',
                    fontSize: '0.8rem',
                    fontWeight: 800,
                    background: '#3b82f6',
                    color: 'white',
                    border: 'none',
                    borderRadius: '9999px',
                    cursor: 'pointer',
                    boxShadow: '0 8px 25px rgba(59, 130, 246, 0.3)',
                    letterSpacing: '0.08em',
                  }}
                  className="btn-free-trial"
                  >
                    FREE TRIAL
                  </button>
                </Link>
                <a href="#pipeline" style={{ textDecoration: 'none' }}>
                  <button style={{
                    padding: '14px 28px',
                    fontSize: '0.8rem',
                    fontWeight: 700,
                    background: 'transparent',
                    color: '#1a1033',
                    border: '1.5px solid rgba(26, 16, 51, 0.12)',
                    borderRadius: '9999px',
                    cursor: 'pointer',
                    letterSpacing: '0.05em',
                  }}
                  className="btn-see-more"
                  >
                    see more
                  </button>
                </a>
              </div>
            </div>

            {/* RIGHT COLUMN: Descriptive & Abstract Contours */}
            <div style={{
              padding: '56px 56px 80px 24px',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              alignItems: 'flex-start',
              position: 'relative',
            }}
            className="right-column"
            >
              {/* Outline logo */}
              <svg width="60" height="60" viewBox="0 0 100 100" style={{ marginBottom: '24px', position: 'relative', zIndex: 5 }}>
                <defs>
                  <linearGradient id="logoOutlineGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#7c3aed" />
                    <stop offset="100%" stopColor="#a855f7" />
                  </linearGradient>
                </defs>
                <polygon points="15,20 65,50 15,80" fill="none" stroke="url(#logoOutlineGrad)" strokeWidth="4" />
                <circle cx="82" cy="50" r="15" fill="none" stroke="url(#logoOutlineGrad)" strokeWidth="4" />
              </svg>

              {/* Title */}
              <h2 style={{
                fontSize: '2rem',
                fontWeight: 300,
                color: '#1a1033',
                margin: '0 0 16px 0',
                letterSpacing: '-0.01em',
                position: 'relative',
                zIndex: 5,
              }}>
                Store Intelligence.
              </h2>

              {/* Description */}
              <p style={{
                fontSize: '0.85rem',
                color: '#655e8a',
                lineHeight: 1.6,
                maxWidth: '360px',
                margin: 0,
                position: 'relative',
                zIndex: 5,
              }}>
                Transform CCTV footage into actionable retail insights using computer vision, queue intelligence, heatmaps, and AI-powered journey analytics.
              </p>

              {/* 3️⃣ SVG CONTOUR LINES */}
              <svg
                width="100%"
                height="100%"
                style={{
                  position: 'absolute',
                  right: 0,
                  top: 0,
                  width: '100%',
                  height: '100%',
                  pointerEvents: 'none',
                  zIndex: 1,
                  opacity: 0.18,
                }}
                viewBox="0 0 600 500"
                preserveAspectRatio="xMidYMid slice"
              >
                <defs>
                  <linearGradient id="contourGrad1" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#7c3aed" />
                    <stop offset="100%" stopColor="#ec4899" />
                  </linearGradient>
                  <linearGradient id="contourGrad2" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#3b82f6" />
                    <stop offset="100%" stopColor="#7c3aed" />
                  </linearGradient>
                </defs>
                {/* Peak 1 */}
                <path d="M 420 220 Q 425 215 430 220 Q 425 225 420 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 400 220 Q 420 180 450 220 Q 420 260 400 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 380 220 Q 415 140 470 220 Q 415 300 380 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 360 220 Q 410 100 490 220 Q 410 340 360 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 340 220 Q 405 60 510 220 Q 405 380 340 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 320 220 Q 400 20 530 220 Q 400 420 320 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 300 220 Q 395 -20 550 220 Q 395 460 300 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />
                <path d="M 280 220 Q 390 -60 570 220 Q 390 500 280 220 Z" fill="none" stroke="url(#contourGrad1)" strokeWidth="2" />

                {/* Peak 2 */}
                <path d="M 480 360 Q 485 355 490 360 Q 485 365 480 360 Z" fill="none" stroke="url(#contourGrad2)" strokeWidth="2" />
                <path d="M 460 360 Q 480 330 500 360 Q 480 390 460 360 Z" fill="none" stroke="url(#contourGrad2)" strokeWidth="2" />
                <path d="M 440 360 Q 475 300 520 360 Q 475 420 440 360 Z" fill="none" stroke="url(#contourGrad2)" strokeWidth="2" />
                <path d="M 420 360 Q 470 270 540 360 Q 470 450 420 360 Z" fill="none" stroke="url(#contourGrad2)" strokeWidth="2" />
                <path d="M 400 360 Q 465 240 560 360 Q 465 480 400 360 Z" fill="none" stroke="url(#contourGrad2)" strokeWidth="2" />
              </svg>
            </div>
          </div>

          {/* 4️⃣ MOUSE SCROLL INDICATOR */}
          <div style={{
            position: 'absolute',
            bottom: '20px',
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 10,
            display: 'flex',
            justifyContent: 'center',
          }}>
            <div style={{
              width: '18px',
              height: '28px',
              borderRadius: '9px',
              border: '1.5px solid rgba(124, 58, 237, 0.3)',
              display: 'flex',
              justifyContent: 'center',
              paddingTop: '6px',
            }}>
              <div style={{
                width: '3px',
                height: '6px',
                borderRadius: '99px',
                background: '#7c3aed',
                animation: 'scrollDot 1.6s infinite ease-in-out',
              }} />
            </div>
          </div>

        </div>
      </section>

      {/* ───── AI PIPELINE ───── */}
      <section id="pipeline" style={{ padding: '80px 48px', background: '#f8f7ff' }}>
        <div style={{ maxWidth: 900, margin: '0 auto', textAlign: 'center' }}>
          <p style={{ fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.12em',
            color: '#7c3aed', textTransform: 'uppercase', marginBottom: 12 }}>
            Under The Hood
          </p>
          <h2 style={{ fontSize: 'clamp(1.8rem,4vw,2.8rem)', fontWeight: 800, marginBottom: 48, letterSpacing: '-0.02em' }}>
            End-to-End AI Pipeline
          </h2>

          <div style={{
            display: 'flex', flexWrap: 'wrap', gap: 0,
            justifyContent: 'center', alignItems: 'center',
          }}>
            {PIPELINE.map((step, i) => {
              const Icon = step.icon;
              const isActive = i === tick;
              return (
                <React.Fragment key={step.label}>
                  <div style={{
                    display: 'flex', flexDirection: 'column', alignItems: 'center',
                    gap: 10, padding: '20px 16px', borderRadius: 16,
                    background: isActive ? 'rgba(124,58,237,0.08)' : '#ffffff',
                    border: isActive ? '1px solid rgba(124,58,237,0.45)' : '1px solid rgba(0,0,0,0.07)',
                    boxShadow: isActive ? `0 0 24px ${step.color}35` : '0 2px 8px rgba(0,0,0,0.05)',
                    transition: 'all 0.4s ease',
                    minWidth: 100,
                  }}>
                    <div style={{
                      width: 44, height: 44, borderRadius: 12,
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      background: isActive ? `${step.color}18` : '#f3f0ff',
                      border: `1px solid ${isActive ? step.color + '60' : 'rgba(124,58,237,0.12)'}`,
                      transition: 'all 0.4s ease',
                    }}>
                      <Icon size={20} color={isActive ? step.color : 'var(--text-muted)'} />
                    </div>
                    <span style={{
                      fontSize: '0.72rem', fontWeight: isActive ? 700 : 500,
                      color: isActive ? step.color : '#4a4470',
                      textAlign: 'center', lineHeight: 1.3,
                      transition: 'all 0.4s ease',
                    }}>
                      {step.label}
                    </span>
                  </div>
                  {i < PIPELINE.length - 1 && (
                    <div style={{
                      width: 24, display: 'flex', alignItems: 'center', justifyContent: 'center',
                      color: i < tick ? '#7c3aed' : 'var(--text-muted)',
                      fontSize: '1.2rem', transition: 'color 0.4s ease',
                    }}>↓</div>
                  )}
                </React.Fragment>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───── FEATURES ───── */}
      <section id="features" style={{ padding: '80px 48px', background: '#ffffff' }}>
        <div style={{ maxWidth: 1100, margin: '0 auto' }}>
          <p style={{ fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.12em',
            color: '#7c3aed', textTransform: 'uppercase', textAlign: 'center', marginBottom: 12 }}>
            Capabilities
          </p>
          <h2 style={{ fontSize: 'clamp(1.8rem,4vw,2.8rem)', fontWeight: 800,
            textAlign: 'center', marginBottom: 52, letterSpacing: '-0.02em' }}>
            Everything You Need
          </h2>
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))',
            gap: 20,
          }}>
            {FEATURES.map(f => {
              const Icon = f.icon;
              return (
                <div key={f.title} style={{ padding: 28, cursor: 'default', borderRadius: 16, background: '#ffffff', border: '1px solid rgba(124,58,237,0.12)', boxShadow: '0 4px 20px rgba(0,0,0,0.05)', transition: 'all 250ms ease' }}
                  onMouseEnter={e => { (e.currentTarget as HTMLDivElement).style.transform='translateY(-4px)'; (e.currentTarget as HTMLDivElement).style.boxShadow=`0 12px 32px ${f.glow}`; }}
                  onMouseLeave={e => { (e.currentTarget as HTMLDivElement).style.transform=''; (e.currentTarget as HTMLDivElement).style.boxShadow='0 4px 20px rgba(0,0,0,0.05)'; }}
                >
                  <div style={{
                    width: 48, height: 48, borderRadius: 14,
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    background: `${f.color}18`,
                    border: `1px solid ${f.color}40`,
                    marginBottom: 16,
                    boxShadow: `0 0 20px ${f.glow}`,
                  }}>
                    <Icon size={22} color={f.color} />
                  </div>
                  <h3 style={{ fontSize: '1rem', fontWeight: 700, marginBottom: 12, color: '#1a1033' }}>
                    {f.title}
                  </h3>
                  <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {f.items.map(item => (
                      <li key={item} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <div style={{ width: 6, height: 6, borderRadius: '50%', background: f.color, flexShrink: 0 }} />
                        <span style={{ fontSize: '0.875rem', color: '#4a4470' }}>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───── SCREENSHOT SHOWCASE ───── */}
      <section id="showcase" style={{ padding: '80px 48px', background: '#f8f7ff' }}>
        <div style={{ maxWidth: 1100, margin: '0 auto' }}>
          <p style={{ fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.12em',
            color: '#7c3aed', textTransform: 'uppercase', textAlign: 'center', marginBottom: 12 }}>
            Product Tour
          </p>
          <h2 style={{ fontSize: 'clamp(1.8rem,4vw,2.8rem)', fontWeight: 800,
            textAlign: 'center', marginBottom: 52, letterSpacing: '-0.02em' }}>
            Explore Every View
          </h2>
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))',
            gap: 20,
          }}>
            {PAGES.map(page => {
              const Icon = page.icon;
              return (
                <Link key={page.path} to={page.path} style={{ textDecoration: 'none' }}>
                  <div
                    className="showcase-card"
                    style={{
                      borderRadius: 16, overflow: 'hidden',
                      border: '1px solid rgba(0,0,0,0.08)',
                      background: '#ffffff',
                      boxShadow: '0 2px 12px rgba(0,0,0,0.05)',
                      transition: 'all 250ms ease',
                      cursor: 'pointer',
                    }}
                    onMouseEnter={e => {
                      (e.currentTarget as HTMLDivElement).style.transform = 'translateY(-6px)';
                      (e.currentTarget as HTMLDivElement).style.boxShadow = `0 20px 48px ${page.color}30`;
                      (e.currentTarget as HTMLDivElement).style.borderColor = `${page.color}50`;
                    }}
                    onMouseLeave={e => {
                      (e.currentTarget as HTMLDivElement).style.transform = '';
                      (e.currentTarget as HTMLDivElement).style.boxShadow = '';
                      (e.currentTarget as HTMLDivElement).style.borderColor = '';
                    }}
                  >
                    {/* Screenshot image container */}
                    <div style={{
                      height: 170,
                      overflow: 'hidden',
                      borderBottom: '1px solid rgba(0,0,0,0.06)',
                      position: 'relative',
                    }}>
                      <img
                        src={page.image}
                        alt={page.label}
                        style={{
                          width: '100%',
                          height: '100%',
                          objectFit: 'cover',
                          objectPosition: 'top center',
                        }}
                        className="showcase-image"
                      />
                    </div>
                    <div style={{ padding: '16px 20px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.9rem', color: '#1a1033' }}>
                          {page.label}
                        </div>
                        <div style={{ fontSize: '0.75rem', color: '#8888aa', marginTop: 2 }}>
                          Click to explore →
                        </div>
                      </div>
                      <ArrowRight size={16} color={page.color} />
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───── TECH STACK ───── */}
      <section id="tech" style={{ padding: '80px 48px', background: '#ffffff' }}>
        <div style={{ maxWidth: 900, margin: '0 auto' }}>
          <p style={{ fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.12em',
            color: '#7c3aed', textTransform: 'uppercase', textAlign: 'center', marginBottom: 12 }}>
            Built With
          </p>
          <h2 style={{ fontSize: 'clamp(1.8rem,4vw,2.8rem)', fontWeight: 800,
            textAlign: 'center', marginBottom: 52, letterSpacing: '-0.02em' }}>
            Modern Tech Stack
          </h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(200px,1fr))', gap: 20 }}>
            {TECH.map(t => (
              <div key={t.label} style={{ padding: 24, borderRadius: 16, background: '#ffffff', border: '1px solid rgba(124,58,237,0.12)', boxShadow: '0 4px 16px rgba(0,0,0,0.05)' }}>
                <div style={{
                  display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16,
                }}>
                  <div style={{
                    width: 10, height: 10, borderRadius: '50%',
                    background: t.color,
                    boxShadow: `0 0 8px ${t.color}`,
                  }} />
                  <span style={{ fontSize: '0.75rem', fontWeight: 700, color: t.color,
                    textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                    {t.label}
                  </span>
                </div>
                <ul style={{ listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {t.items.map(item => (
                    <li key={item} style={{ fontSize: '0.875rem', color: '#4a4470',
                      display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span style={{ color: t.color, fontSize: '1rem' }}>›</span> {item}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ───── CTA SECTION ───── */}
      <section style={{
        padding: '100px 48px',
        background: 'radial-gradient(ellipse 80% 60% at 50% 50%, rgba(124,58,237,0.10) 0%, #f8f7ff 70%)',
        textAlign: 'center',
      }}>
        <div style={{ maxWidth: 640, margin: '0 auto' }}>
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: 8,
            padding: '5px 14px', borderRadius: 100,
            background: 'rgba(34,197,94,0.12)',
            border: '1px solid rgba(34,197,94,0.35)',
            marginBottom: 28, fontSize: '0.75rem', fontWeight: 600,
            color: '#22c55e',
          }}>
            <span className="status-dot active" style={{ width: 7, height: 7 }} />
            SYSTEM READY
          </div>
          <h2 style={{
            fontSize: 'clamp(2rem,5vw,3.2rem)', fontWeight: 900, letterSpacing: '-0.03em',
            marginBottom: 20, lineHeight: 1.1,
          }}>
            Ready to Explore<br />
            <span style={{
              background: 'linear-gradient(135deg,#a855f7,#7c3aed)',
              WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
            }}>
              Retail Intelligence?
            </span>
          </h2>
          <p style={{ fontSize: '1.05rem', color: '#4a4470', marginBottom: 40, lineHeight: 1.7 }}>
            Dive into real-time analytics, customer journeys, heatmaps, queue intelligence, and AI-driven insights.
          </p>
          <Link to="/dashboard" style={{ textDecoration: 'none' }}>
            <button className="btn btn-primary" style={{
              padding: '16px 48px', fontSize: '1.1rem', fontWeight: 700, borderRadius: 14,
              boxShadow: '0 12px 40px rgba(124,58,237,0.5)',
            }}>
              Launch Dashboard <ArrowRight size={20} />
            </button>
          </Link>
        </div>
      </section>

      {/* ───── FOOTER ───── */}
      <footer style={{
        padding: '24px 48px',
        borderTop: '1px solid rgba(124,58,237,0.1)',
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        background: '#f8f7ff',
        flexWrap: 'wrap', gap: 12,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Zap size={14} color="#7c3aed" />
          <span style={{ fontSize: '0.8rem', color: '#8888aa' }}>
            Purplle Store Intelligence System
          </span>
        </div>
        <span style={{ fontSize: '0.78rem', color: '#8888aa' }}>
          Built for Purplle Hiring Challenge · YOLOv11 · ByteTrack · FastAPI · React
        </span>
      </footer>
    </div>
  );
};

export default LandingPage;
