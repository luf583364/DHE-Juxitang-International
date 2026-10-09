# OECN operation workspace V2 - render-first design preview
Date: 2026-10-09
User confirmed: preview first; change production only after they have reviewed the preview.
Foundation: current OECN brand, neutral task-oriented business UI, existing icon family. Native HTML/CSS/JS preview, no framework or external dependencies. Not an official Fluent/Carbon implementation.
DESIGN_VARIANCE 3 / MOTION_INTENSITY 1 / VISUAL_DENSITY 5.
Scope: connected customer onboarding/inquiry, administrator verification/assignment, sales quotation review, order/contract editing and preview, customer contract confirmation, execution and direct order completion.
Rules: actual backend capabilities are not modified. Quote drafts create new immutable versions. Inquiry orders require execution review; directed orders complete after contract confirmation. Buyer data comes from enterprise information; seller and bank data come from maintained presets; product information comes from product records. Formal output remains immutable.
Simulation: only fictional local memory. No API calls, account registration, emails, customer notification, real PDF generation or signatures. Any local download is marked as a preview.
Acceptance: current stage, owner, and next action remain clear; saving a quote lands on that version; missing contract dates can be entered without opening the full editor; dirty contract state prevents submission; customer sees issued content rather than staff drafts; keyboard/mobile layout checked.
