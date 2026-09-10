# Approved homepage asset provenance

## Approved launcher baseline adjustment (2026-09-09)

The previously approved local entry change routes `redesign-prototype/启动网站.cmd` to the adjacent `oecn-system/启动试运行.cmd`; it forwards command-line arguments and reports a missing business-system folder. `启动说明.md` explains the connected website at port 8877 and distinguishes it from the archived prototype at port 8765. The separate `启动旧演示.cmd` still launches `preview.py` for the original static experience. These scripts were inspected without restarting the active service.

`docs/demo-baseline.json` now records only those two approved launcher/document hashes. The original HTML, JavaScript, CSS, preview server and share files retain their prior hashes and remain checked by `IsolationTests.test_original_demo_is_unchanged`; no source-visual baseline was reset. This is an exception for launch routing/documentation, not a refresh of the archived demo's visual or data baseline.

- `启动网站.cmd`: `F687C7E0350BE1062C06BBD5F4042C0D7512F13D8BA77E422C63B07B43619421`.
- `启动说明.md`: `8E8CD3C260C355AE7448B2E9D542FBFBE62132ACAC277164BE71221D53D05B66`.

## User-provided workspace brand seal (2026-09-08)

- Source: `C:/Users/19161/Desktop/PP/dhe-brand-seal-sidebar.png`, supplied by the user for the workspace upper-left logo.
- Destination: `static/assets/dhe-brand-seal-sidebar.png`.
- SHA-256: `de0f8454d538098ebf09f30332daf7a1bee5ce93d7ccc66ad44719266bff1319`.
- Exact binary copy, no recoloring, cropping or AI regeneration. Display size only is controlled by CSS. Homepage/authentication branding and the old demo remain unchanged.

## Homepage

Source: `E:/TraeWorkStation/desktop_pet/redesign-prototype/`, read-only. Imported on 2026-09-08. These are the user-approved local visual assets, not photographs or certified measurements of individual product grades. The three PNGs retain their visible AI-illustration labels.

| Source file | SHA-256 at import | New-system use |
| --- | --- | --- |
| index.html | `4fd43d889d04bb5a0c467f986409d18b68339fbc7dee64344e08a38d40acd8d9` | `templates/home.html`: homepage only; workbench/demo inquiry removed |
| styles.css | `4a5d932bedf423ba991dc7b058818a3640c62d7291af183812ce53c330ba63ab` | `static/catalog/base.css`: global reset and font tokens only |
| sales.css | `19a22e143f8a738389aa65ccd2a8a3c36595daf82425ec4ee988a3b3896e0e1e` | `static/catalog/sales.css`: homepage rules; anonymous drawer styles removed |
| sales.js | `30942eeda6929e2ad60f8058974abecd44cf41d11684ee19fb53b180b479760b` | `static/catalog/sales.js`: visual interactions retained; catalog from API; inquiry links only |
| pellet-renderer.js | `23c38847c018ca08824c62d174bb9765f8ed51398c58e0650ebf7d9f4e87e686` | `static/catalog/pellet-renderer.js`: retained material resource |
| pellet-pile.js | `d009d7a459af204205bedfcd55f594c0d14ff0d3999ad92a27f632682e1da006` | `static/catalog/pellet-pile.js`: retained material resource |
| carbon-fiber.js | `f2ce0730ba42f71e6d2885eac7be10a7fb9d192e71dc00ee722e7283118e8280` | `static/catalog/carbon-fiber.js`: retained material resource |
| assets/polypropylene-natural-pellets-v1.png | `7bae0e1090fea2ba079c2284c26f561be13c1e78349bb2b5374a6c76785d6191` | `static/catalog/assets/polypropylene-natural-pellets-v1.png`: retained material resource |
| assets/carbon-fiber-tow-v1.png | `68d4e7c34bb4ecc0210f495b1aae7e0e1c82140413b14075e1e894367e57ab1e` | `static/catalog/assets/carbon-fiber-tow-v1.png`: retained material resource |
| assets/carbon-fiber-hero-crisp-v6.png | `f44e58b4ac1953d9bee2184508fa6e5ec752ffe6198838db04d2ec97f6d8d2d5` | `static/catalog/assets/carbon-fiber-hero-crisp-v6.png`: retained material resource |

Only these visual files were read for reuse. No old app.js, workspace.css, fixtures, browser data, original-site audit screenshots, ZIP snapshots, logs, credentials, share services or data directories were copied. Material renderer scripts were transferred as text without behavior changes. Current products, active status, bilingual descriptions, unit and technical-document IDs come from `/app/api/products/`; no browser business data is persisted. Local storage contains only the existing language preference. Product inquiry links use `/app/?product=<id>#inquiry-new` and the workspace owns authentication and form submission. Generic inquiries use `/app/#inquiry-new`.

Regression outputs are saved separately under the ignored `test-results/` directory, not served as static assets. Validation: `manage.py test tests.e2e.test_materials tests.e2e.test_responsive_home`; use isolated `OECN_TEST_DB` and reserve the local test port 8877.

## Verified 2026-09-08

- The two browser-test modules passed all 3 cases in 8.554 seconds, using an isolated file-backed test database and installed Chrome. The responsive screenshot-only adjustment was rerun and passed in 3.803 seconds.
- Checked live API product loading, bilingual administrator descriptions, selected-product inquiry URL, PP/CF filtering, search, backend failure/retry and actual database unlisting with no fixture fallback.
- Checked PP keyboard push/reset, CF loupe source resolution, detail/reset keys, reduced-motion photo fallback, touch interactions, and EN/ZH layouts at 360/390/768/1440/1920 pixels with no horizontal overflow or JavaScript errors.
- Inspected `test-results/home-pp-desktop.png`, `home-cf-desktop.png`, `home-mobile-zh.png`; also saved `home-cf-mobile.png`. Full-page mobile capture uses reduced motion so below-fold reveal regions are visible in the screenshot.
- Recomputed all 10 source hashes after implementation: unchanged. All three copied PNG byte hashes match their source files. Source interaction script text is unchanged apart from newline normalization.
- Port 8877 was released when LiveServerTestCase completed. This task does not independently certify workspace login/submission or technical-file authorization; those belong to the integrated workspace/document suites.
