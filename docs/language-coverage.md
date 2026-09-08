# Client EN / 中文 coverage audit

## Scope and source

Audit date: 2026-09-08. Read the business service/model/view code in accounts, trading, documents, events and config, plus the current client/authentication JavaScript and templates. Implementation adds only `static/js/i18n-extra.js` and the targeted regression test. Mainline integration owns ui.js, workspace.js, buyer.js, orders.js and auth.js changes.

The supplemental module exports 90 error messages not already defined in ui.js, 13 additional event labels, and all 8 StoredDocument categories. Existing ui.js messages remain authoritative. Both strings in each pair describe the same system condition; no online translation or translation dependency is used.

## Explicit original-language boundary

Do not translate customer requirements, requested changes, company names/addresses, supplier-entered free-text commercial terms, destinations, review comments, contract-change reasons, cancellation reasons/decisions, file names or contract/file contents. Render their exact stored text with HTML escaping. Translate only surrounding labels, known system states, event names, document-kind identifiers, system errors, and the tax/fee fields controlled by the system. Changing the display language must not overwrite any stored or unsaved customer text.

## Findings integrated by mainline

1. `workspace.js` file table previously rendered raw `d.kind`; mainline now uses `documentLabels` and a localized fallback. Verified in EN and Chinese against the real document-list API.
2. Mainline merged additional notification event labels and translated target object labels such as company-submission identifiers. The browser test confirms that `company_submission:` no longer appears in customer notification text.
3. `ui.js` resolves `extraErrors` after existing messages. Concrete backend codes such as `inquiry_fields_required`, `service_unavailable`, `validation_failed`, `unsupported_file_type` previously fell back to a generic message with raw code. Additions cover every statically emitted backend error and the form/password validator codes used here. An actual incomplete-inquiry submission now shows the correct EN/中文 message.
4. Mainline was notified that `orders.js` commercial term differences needed per-field labels rather than raw JSON, translating system keys and tax/fee values while preserving supplier text. Exact order-history rendering is covered by mainline's order/full-journey tests, not certified by this language-only browser case.
5. Workspace title, navigation/brand accessibility labels, role-label `WORKSPACE`, and overview `MATERIALS` / `COMPANY` were flagged for mainline localization. Product model codes, OECN, standard currencies and measurement symbols remain identifiers. This language case does not enumerate every decorative or accessibility string.
6. Mainline blocks language switching while a form is dirty and asks the user to save first. Verified: Chinese inquiry input remains byte-for-byte unchanged after attempting to switch language, the page stays Chinese and a visible message explains the block. No business form is saved to localStorage. Mainline also changed generated field IDs to be unique so repeated upload controls do not share a label target.

## Checks and limits

- `manage.py test tests.e2e.test_languages.LanguageCatalogTests`: 3 checks passed in 0.067 seconds. No database or browser was required.
- The tests parse Python syntax to collect ValidationError codes, calls to `invalid`, and JSON error identifiers; compare them to the two language dictionaries; reject duplicate error definitions; cover literal and known state-composed business events; match all eight stored-document categories and all customer-visible status/role model choices.
- `manage.py test tests.e2e.test_languages --noinput --verbosity 2`: all 4 tests passed in 2.976 seconds after mainline integration. The browser case used installed Chrome and isolated `var/test-language-client.sqlite3` on 127.0.0.1:8877; the test database and live server were closed on completion. It logged in a real customer test account and checked EN/ZH file categories, notification actions, unmodified stored review/customer text, actual required-inquiry errors, and preservation of unsaved text when language switching is blocked. No JavaScript errors were reported. Evidence screenshot: `test-results/client-language-errors-zh.png`.
- The file fixture in this language-only browser test is listing-only; it does not prove download or storage behavior. Permissions, contract byte preservation and actual upload/download remain the responsibility of the document and full-journey suites.
- These checks do not automatically certify every wording or future error code. Newly emitted backend codes will fail the static test until a matching message is added. User-written text is deliberately excluded from translation coverage.
