# 0.1.36 — Bounded local candidate inspection

Owner-only inspection can now address bounded local conversation matches separately from global search results, even when total exact-name matches exceed ten. Requires explicit global boundary, stable search fingerprint, visible local rows, and an empty verified composer before leaving an open dialog. It is evidence collection only; no identity, automatic recency resolution, or send authorization is implied.

Reviewed source c844fa42e2240f791f95eb7693f2828df393a259; GitHub CI 49982396761 passed (91 DOM scenarios, Python safeguards and isolated Docker build). Live validation pending.

# 0.1.35 — Most recent conversation rule

When several contacts share a name, the owner Find and Open Dialog command chooses the uniquely latest verified message among local conversation results. Global-only rows are excluded. Missing or tied dates, hidden candidates, conflicting profile/route evidence or a changed result set prevent automatic choice. Navigation does not authorize sending. Live VK must provide route-linked last-message timestamps; this is not yet verified on the live site.

# 0.1.34 — Local search and restored inbox recognition

The read-only candidate list returns local labels above the verified global-search boundary in either supported layout. It rejects ambiguous boundaries and loading sections. The owner panel continues to count global duplicates to guard against mistaken identity. The exact restored https://vk.ru/al_im.php inbox supports status and search only. For owner controls, use Messenger in VK to return to /im. No profile reset, automatic navigation, sending or changes to bridge permissions.

# 0.1.33 — Recognize observed search-origin conversation URLs

- Accept exact conversations_search entrypoint for read-only and candidate inspection paths.
- Preserve strict contact-book storage and experimental send URL guards.
- Report bounded post-open diagnostic reasons without another click.
- Six additional loopback browser cases (68 total), Python regressions and Docker build passed, CI 48944903338.
- Source fecebbffb5585d8e4dfcfef39b476bc2389b454f; live validation pending. Existing app identity, profile and settings unchanged.

# 0.1.32 — Local/global search sections and canonical startup

- Accept a verified two-section layout, preserve both exact-name counts and detect section changes.
- Reject unknown boundaries, hidden containers, off-container rows and loading without weakening send or identity guards.
- Start Firefox at https://vk.ru/im with the existing persistent profile.
- Nine additional loopback browser cases (62 total); CI 47608488546 completed successfully.
- Tested source 7b1e3fe904719dcb37a2e2505ef1e1d63692aaf7; live validation pending. Existing app identity, permissions, profile and journals unchanged.

# 0.1.31 — Diagnose rejected search observations

- Report bounded structural/loading rejection reasons for each poll.
- Distinguish rejected observations from accepted but changed snapshots.
- Preserve all identity, navigation and send guards, existing app identity and storage.
- Two additional browser regressions (53 total); CI 47605541586 passed.
- Source d50d469e8533bcaa713a385e7838df9fdce72a5d; live validation pending.

# 0.1.30 — Stable rendered candidate snapshots

- Require four consecutive matching observations, bounded to eight polls.
- Distinguish total and visible exact-name rows; reject changing order, visibility and row evidence before navigation.
- Report observed counts on instability; no automatic sending or identity inference.
- Seven additional browser regressions (51 total); CI 47544280818 passed.
- Preserve existing app identity, profile, contact book, send journal and bridge permissions.
- Source 690757bc135aa0de26ce74054810ed53577cff2c; live validation pending.

# 0.1.29 — Inspect linkless search candidates

- Add bounded owner-only candidate inspection with exact result count and row visibility checks.
- Return verified opened dialog route and limited history metadata without message bodies or sending.
- Support avatar wrapper image and CSS background evidence using the existing CDN allowlist.
- Preserve existing app identity, profile, permissions, contact book and send journal.
- Source 1c134e2c1e7c07d1af68ec56d39abf03e5007679, CI 47501340793. Live selector validation pending.

# 0.1.28 — Recipient choices and local contacts demo

- Read-only candidate detail cards and verified recency preference; numeric profile deduplication with conflict checks.
- Persistent owner-scoped aliases, explicit contact confirmation, lookup and verified saved-contact navigation.
- Preserve existing app identity, profile, permissions and send journal; no automatic send from candidate selection.
- Source bb083616da2a0a0fa603ce336cc8ae9777acc230, CI 47498188061. Live validation pending.

# 0.1.27 — Autonomous dialog search demo

- Owner-only exact-name find/open command and panel form; bounded search entry, candidate checks and post-navigation verification.
- Refuse ambiguous, hidden duplicate, partial and foreign matches; no sending as part of search.
- 12 browser regressions and orchestration/bridge isolation tests passed.
- Existing app, profile, permission and send journal preserved. Actual live layout validation pending.
- Source ed50ac531f58bbfeb602cb2aa82b13ef529283ff, CI 47495429719.

# 0.1.26 — Experimental owner-only text send

- Add explicit owner Ingress text-send and status commands, confirmation and journal lookup in panel.
- Verify exact observed route, account and recipient profile evidence, empty composer, absence of attachments and matching visible text, then reserve and click once; no automatic retry.
- Isolated Firefox live-shape tests and durable replay checks passed; no real VK send yet.
- Existing app identity, profile and permissions unchanged; live account/recipient UI compatibility remains unverified.
- Source 17d686bfbee4d092721d441c42a244288b506c0b, CI 47494031214.

# 0.1.25 — Demo reading regression fixes

- Accept the exact observed optional entrypoint=list_all query for structured visible history; no URL normalization or send-guard relaxation.
- Recognize the class-based VK history in ordinary reads without a marker; five browser regressions cover correct title, wrong title, ambiguous panes, hidden pane and composer exclusion.
- CI 47489706422 passed on bcc191794e373194bf157e35b35a9adb9f2126be.
- Same app identity and profile path. Live automatic sending remains disabled. Actual 0.1.25 HA runtime validation pending.

# 0.1.24 — Demo structured reading and text preflight

- Owner-only structured visible history with bounded author labels, text and emoji; no full-history or delivery claim.
- Read-only preflight verifies exact conversation, matching self/recipient profile links, draft, visible duplicate and attachment state. Profile selector behavior on real VK remains unverified.
- Packaged Firefox ESR text rehearsal and permanent operation journal passed tests, including replay refusal and uncertain outcome. Prepared live adapter is not exposed as a send action.
- Same existing trc_vk_browser app identity, options, permissions and profile path. No automatic live upload, retry or send. Backup before upgrade; separate trc_vk_demo unchanged.
- Source 93541ed9b51f36a2521904449117eeaa7d19d4eb, successful CI 47344665045.

# 0.1.23 — Demo update for existing repository app

- Owner requested the same app identity instead of a separate Demo installation. Existing slug `trc_vk_browser` and app name/panel title retained, version 0.1.23; prior source preserved on `archive/stable-0.1.13.2`.
- Identical executable source to the separately published Demo 0.1.23, tested candidate 6ed7cfb8454e8b22140e3b9e7b569cc71f235e47. Automatic live upload, retry and send remain disabled; old experimental sender retired.
- Existing configuration schema and profile path unchanged. Backup app data before upgrading; actual HA migration, retention and auto-update unverified. Separate `trc_vk_demo` remains available and unchanged.

# 0.1.23 — Demo attachment entry compatibility

- Recognize message selection mode and refuse attachment actions while active.
- Distinguish composer preflight failures; read the exact rendered inert header and editor wrapper only in the verified active attachment menu.
- Real VK Chrome: closed editor, native menu, FilePicker confirmed. Direct isolated Firefox ESR CI passed; source candidate `6ed7cfb8454e8b22140e3b9e7b569cc71f235e47`.
- No automatic live upload, retry or sending. Separate Demo slug, profile, defaults and stable app unchanged. Supervisor upgrade not yet verified.

# 0.1.22 — separate Demo channel

- Separate app identity, data and profile; stable package unchanged. Candidate closed-menu / picker / setFiles / retry rehearsal passed isolated Firefox ESR CI. No automatic live upload or send. First public demo; Supervisor installation and upgrade not yet verified.

# 0.1.22

- Internal direct Firefox document recovery rehearsal with exact file staging, native file selection and durable no-replay reservation. Loopback fixture only; no new Ingress or send action.

# 0.1.21

- Internal bounded direct Firefox BiDi session lifetime, original 16-second default preserved. No automatic reconnect or public retry/send action. Candidate only.

# 0.1.20

- Owner-only read-only document attachment status (absent, loading, failed, UI-ready, unverified). No retry or send; bridge unchanged.

# 0.1.19 — portable release candidate

Integrates the tested 0.1.18 read features in a complete Supervisor app folder. Aligns all version markers. Preserves authenticated owner Ingress, bridge and storage paths. Removes account-specific experimental send controls from this package; preserves status-only access to an existing unique legacy journal record without creating or modifying the journal. Missing, ambiguous or unsafe journals fail closed. Old operation cannot be retried through this package. Live parser, HA migration and recovery remain unverified.

# 0.1.18 — private live-informed row candidate test

Recognizes visible ConvoListItem rows with a unique heading, using class names observed by the existing live diagnostic. Row layout and semantics remain unverified; labels are candidates only, URLs null. Keeps the 0.1.17 link path and conservative unread semantics. No navigation, message bodies, bridge permission changes or sending. Not a production replacement.

# 0.1.17 — private visible dialog list test

Adds a bounded, owner-Ingress-only visible dialog link reader. Requires a single visible non-search ConvoList and explicitly labelled canonical same-origin links. Reports only explicit visible accessible unread counts; missing indicators remain unknown. No click, navigation, scrolling, message bodies, storage or machine-bridge change. DOM selectors are synthetic-tested only and may not match live VK. Not a replacement for public 0.1.13.2.

# 0.1.16 — private reading test

Fix current-dialog identity for the existing validated modern VK URL form, with no navigation. Add UI summaries for visible unread indicators and verified search candidates/links. Unknown states remain unknown; this does not enumerate all dialogs or confirm delivery. No permission changes or new send behavior. Not for production installation.

# 0.1.15 — diagnostic test only

Extends read-result summaries for current dialog, visible history, scrolled history, search and message structure. Makes incomplete scope and unconfirmed delivery explicit; HTTP errors cannot present as successful read summaries. Runtime and permissions remain unchanged. Not a feature-equivalent upgrade of public 0.1.13.2; not for deployment.

# 0.1.13 — TEST

Based on 0.1.11.2, not 0.1.12. Adds local Web UI summaries of connection status and ordinary visible-history text checks. Raw JSON remains visible. Missing or negative evidence is not treated as success. No change to backend, action requests, authorization, browser permissions, or delivery states. No experimental one-shot send mechanism. Twelve offline summary fixtures passed; no live or HA build validation. Not deployed.

# 0.1.11.2 — TEST

Based on 0.1.11. Adds a visible Web UI release label and updates version metadata. No functional or permission changes. Not deployed.

# 0.1.11

Owner-local test message structure inspector. No automated send capability.
