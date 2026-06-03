# CCTV Coverage Report

This report aggregates and summarizes the CCTV camera coverage across all stores.

## 1. Consolidated Dataset Metrics

- **Total Consolidated Cameras:** 8
- **Total Consolidated Duration:** 984.1 seconds (16.40 minutes)
- **Total Consolidated Size:** 775.82 MB

## 2. Camera-by-Camera Details
| Store | Camera ID | Type | Resolution | FPS | Duration | File Size | Valid? |
|-------|-----------|------|------------|-----|----------|-----------|--------|
| STORE_A | CAM 1 - ZONE | floor | 1920x1080 | 29.97 | 139.9s | 180.3 MB | ✅ |
| STORE_A | CAM 2 - ZONE | floor | 1920x1080 | 29.97 | 125.9s | 162.2 MB | ✅ |
| STORE_A | CAM 3 - ENTRY | entry | 1920x1080 | 29.97 | 148.0s | 190.8 MB | ✅ |
| STORE_A | CAM 5 - BILLING | billing | 1920x1080 | 24.98 | 138.7s | 73.3 MB | ✅ |
| STORE_B | BILLING_AREA | billing | 960x1080 | 25.0 | 125.0s | 49.4 MB | ✅ |
| STORE_B | ENTRY 1 | entry | 960x1080 | 25.0 | 105.4s | 27.4 MB | ✅ |
| STORE_B | ENTRY 2 | entry | 960x1080 | 25.0 | 85.2s | 41.4 MB | ✅ |
| STORE_B | ZONE | floor | 960x1080 | 25.0 | 115.9s | 51.1 MB | ✅ |

## 3. Coverage Analysis
- **Entry/Exit Coverage:** Both stores have dedicated entry cameras (`CAM 3 - entry.mp4` / `entry 1.mp4` / `entry 2.mp4`) enabling line-crossing calculations.
- **Billing Coverage:** Both stores have billing cameras enabling queue dynamics tracking.
- **Floor/Zone Coverage:** Zone and floor cameras capture visitor dwell times in specific retail categories (skincare, cosmetics, personal care).