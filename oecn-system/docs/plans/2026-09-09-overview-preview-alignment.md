# Procurement overview alignment

Implement the supplied reference: local-time greeting and date, new inquiry / orders actions, four metrics, priority tasks, saved company readiness and recent orders. Keep neutral gray and white surfaces with limited terracotta actions and amber/sage icon backgrounds.

Use ui-ux-pro-max guidance: one 24-unit SVG grid, 1.7-unit rounded strokes, recognisable document/clock/checklist/contract/package meanings, adjacent text labels, visible keyboard focus, clear empty/error/loading states. Preserve the supplied brand seal. Current type pairing: Aptos / Microsoft YaHei with Bahnschrift numerals; optional future pairs: Source Sans 3 / Source Han Sans, IBM Plex Sans / Noto Sans CJK. Spacing: 8/12/16/24/28/36/44; cards 8px radius, controls 5px. Titles 34px, section titles 18–22px, labels 12–13px, numbers 38px.

Metrics use real scoped APIs. Pending quotations use published, current, unexpired quotes. Contract tasks require an uploaded, unconfirmed contract for the current commercial version. Add drafts and company action only when action is needed; pending/approved company reviews are not tasks. Readiness counts the same seven fields and two documents as company verification, out of nine. Metric links open the corresponding filters, all tasks have a dedicated list, and recent orders retain exact server amounts/currencies.

Only the customer overview is reorganized. Sales/admin retain their functional views and receive shared icon improvements. Validate empty and populated states, filtered links, private-company scope, responsive widths and keyboard access using an isolated test database.
