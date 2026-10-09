# Windows Production Deployment Implementation Plan

**Goal:** Upgrade Django to 5.2.18 and prepare a reproducible Windows Server deployment.

**Architecture:** IIS terminates HTTPS and serves only collected static assets. A single Waitress process listens on loopback; native Task Scheduler starts it under a dedicated non-administrator account. Private configuration, SQLite data, attachments, browser binaries and logs live outside the IIS site root.

**Tech Stack:** Django 5.2.18 LTS, Waitress 3.0.2, IIS/ARR/URL Rewrite, SQLite, Playwright Chromium, Windows PowerShell.

## Tasks

1. Update requirements.in/requirements.lock; add requirements-production.in/lock. Install and run pip check.
2. Add tests/test_production.py for fail-closed configuration, HTTPS/cookie/security headers, static isolation, proxy trust and redacted logging. Keep local settings unchanged by default.
3. Add config/production.py, reuse response headers from config/middleware.py, and disable Django static serving in production.
4. Add tools/production.py for loading private JSON configuration, management commands and Waitress serving. Add deploy/windows/production.example.json and IIS web.config.
5. Add deploy/windows/backup.ps1 to stop the scheduled backend, reuse the verified existing backup utility, and restart only if it was previously running.
6. Document complete installation, TLS, task registration, account permissions, SMTP/PDF checks, backup/restore, upgrade/rollback and release acceptance in docs/deployment-windows.md.
7. Run production-specific tests, isolated business/browser regression, deploy checks, migration checks, and real Waitress/PDF smoke tests. Record pre-existing failures separately.

## Scope

SQLite retains the existing IMMEDIATE transaction behavior for a small single-server pilot. PostgreSQL needs row-lock and backup migration work; do not imply that changing a connection string makes this application safe for that database. Domain, certificate, SMTP credentials and server-side acceptance remain operator inputs. No remote deployment is performed in this change.
