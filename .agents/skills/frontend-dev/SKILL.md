---
name: frontend-developer
description: "Expert frontend development assistant for React, Vue, Next.js, and modern CSS. Wraps ECC patterns for dashboard building, accessibility, and performance optimization."
metadata:
  origin: skills/registry/frontend-dev.yaml
disableModelInvocation: true
---

# Frontend Developer

Skill ini menjadi asisten pengembangan frontend untuk React, Vue, Next.js, dan CSS modern.

## Kapan Harus Digunakan

- Membuat komponen UI (React, Vue, HTML).
- Melakukan code review frontend.
- Memeriksa aksesibilitas (WCAG).
- Mengaudit performa (bundle size, rendering).
- Membangun dashboard (Grafana, SigNoz).
- Menulis styling dengan CSS, Tailwind, atau styled-components.

## Fitur Utama

- **Component generation**: React, Vue, HTML.
- **Code review**: best practices frontend.
- **Accessibility check**: WCAG compliance.
- **Performance audit**: bundle size & rendering optimization.
- **Dashboard building**: Grafana, SigNoz.
- **CSS/Tailwind styling**: styling assistance dan design system.

## Trigger Kata Kunci

`frontend`, `react`, `vue`, `nextjs`, `nuxt`, `css`, `tailwind`, `styled-components`, `component`, `dashboard`, `grafana`, `signoz`, `accessibility`, `a11y`, `wcag`, `performance`, `bundle`, `rendering`

## Tools yang Direkomendasikan

- `analyze_code`
- `self_review`
- `read_file`
- `write_file`
- `browser_navigate`
- `browser_screenshot`

## Contoh Penggunaan

- **Generate React component**:
  ```
  action=generate_component, component_type=react, component_name=Button
  ```
- **Review code**:
  ```
  action=review_code, file_path=src/App.tsx, focus=react
  ```
- **Check accessibility**:
  ```
  action=check_accessibility, file_path=src/components/Modal.tsx, level=AA
  ```
- **Audit performance**:
  ```
  action=audit_performance, file_path=src/pages/Dashboard.tsx, focus=all
  ```
- **Build dashboard**:
  ```
  action=build_dashboard, platform=grafana, service_type=api
  ```
- **Get patterns**:
  ```
  action=get_patterns, pattern_name=dashboard-builder
  ```

## Versi

`1`
