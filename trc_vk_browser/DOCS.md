# 0.1.36 — Bounded local candidate inspection

Owner-only inspection can now address bounded local conversation matches separately from global search results, even when total exact-name matches exceed ten. Requires explicit global boundary, stable search fingerprint, visible local rows, and an empty verified composer before leaving an open dialog. It is evidence collection only; no identity, automatic recency resolution, or send authorization is implied.

Reviewed source c844fa42e2240f791f95eb7693f2828df393a259; GitHub CI 49982396761 passed (91 DOM scenarios, Python safeguards and isolated Docker build). Live validation pending.

# 0.1.35 — Most recent conversation rule

When several contacts share a name, the owner Find and Open Dialog command chooses the uniquely latest verified message among local conversation results. Global-only rows are excluded. Missing or tied dates, hidden candidates, conflicting profile/route evidence or a changed result set prevent automatic choice. Navigation does not authorize sending. Live VK must provide route-linked last-message timestamps; this is not yet verified on the live site.

# 0.1.34 — current deployment guidance

Keep a backup with data and upgrade the existing app in place. Check Release 0.1.34 and confirm the local results before using any recipient controls. A label or a list position never confirms identity.

The read-only candidate list returns local labels above the verified global-search boundary in either supported layout. It rejects ambiguous boundaries and loading sections. The owner panel continues to count global duplicates to guard against mistaken identity. The exact restored https://vk.ru/al_im.php inbox supports status and search only. For owner controls, use Messenger in VK to return to /im. No profile reset, automatic navigation, sending or changes to bridge permissions.

# 0.1.33 — previous deployment guidance

Back up the installed app with data, update in place and verify Release 0.1.33. Keep the profile, settings and permissions. Use the native Show matches and candidate inspection controls. The observed conversations_search URL is accepted for reading and inspection only; do not use it as authorization for send or contact binding. Numeric dialog IDs are not proof of profile identity. Verify account, recipient and canonical supported send route independently. If an opening is unverified, inspect the bounded post-open observations instead of repeating an uncertain action.

## Historical release notes

# 0.1.32 — current deployment guidance

Back up the existing repository app with data, refresh Supervisor catalog and update in place. Keep Protection Mode, profile, owner ID and bridge permissions. Refresh the panel and confirm Release 0.1.32, status, and independently verify account. Use Show matches for exact recipient names; if multiple candidates remain, inspect independently verified identities before selecting. Never send based on a row ordinal or uncertain previous operation. This release changes only search layout handling and the Firefox startup URL. All live send limitations remain.

## Historical release notes

# Demo upgrade of the existing repository app

Keep the existing `trc_vk_browser` app installed. Back it up with data before updating. Refresh the Supervisor app catalog, then update the existing repository app to the intended tested release. The local app identity `local_trc_vk_browser` is separate and will not receive this repository update. Do not remove local apps or transfer profiles without an explicit migration plan.

Profile `/data/browser/profile`, app config mapping, option schema, Ingress, architecture and privilege defaults match 0.1.13.2. Actual profile persistence, legacy journal lookup and migration are unverified on HA. Keep Protection Mode enabled. Do not expose credentials or change bridge permissions. Existing experimental send controls are retired; only status lookup of an existing legacy record is supported. Native VK can be used manually. Document preparation is local and limited to 5 MiB TXT/PDF; automated live upload, retry and send remain disabled.

## 0.1.24
Use the structured history button for visible rows and author labels with emoji. Use text preflight with exact current conversation URL, self and recipient profile paths, unique operation ID and confirmation. This reads only. Unknown UI or account/recipient mismatch fails closed. No automatic live send, upload or Retry action enabled. Real HA upgrade and live profile selector validation remain to be checked.

## 0.1.25
Refresh the app catalog, update in place, then refresh the panel without cache. Open one dialog in the existing Firefox profile. Use current-dialog to obtain its exact URL, including entrypoint=list_all if present. For ordinary reading leave the marker empty. Structured reading accepts only the verified canonical route or its exact supported list_all query; arbitrary query parameters are rejected. The new reading fixes passed isolated regression tests; actual HA 0.1.25 reading remains to be verified. Text-send validation and permissions are unchanged.

## 0.1.26 experimental text send
Open the intended dialog in the native Firefox profile; confirm exact URL and the independent self/recipient profile paths. Run read-only preflight first. Enter a unique operation ID and exact nonempty message (500 characters and at most 1000 UTF-8 bytes), confirm, and click the single-send button. The editor must be empty with no pending attachments, reply, forward or editing context. The app prepares the text, durably reserves the operation, clicks once and inspects the outgoing history. Check operation status by the same ID; uncertain outcomes are not automatically replayed. Do not treat a history observation as delivery confirmation. Live selector behavior has not been validated. No file send or bridge write access.

## 0.1.27 autonomous dialog search
Use Find and open dialog with a search query and exact expected display name. The owner-only command checks a unique supported VK search control/field, enters the query, waits for stable rendered candidates and refuses ambiguous or partial matches. It clicks a single supported result and verifies the opened title and route. This is navigation only; independent profile verification and explicit confirmed text send remain separate. Rendered results are not necessarily complete; unknown live layouts fail closed. No changes to bridge or storage.

## 0.1.28 contact selection
Use Show matches with the exact displayed name. The panel shows available profile identifiers, avatars, verified last-message date and preferred result. Unknown details are not fabricated. Choose a supported candidate, confirm the numeric owner profile and alias binding, and save to the local address book. Lookup and Open saved contact are owner-only. The latter verifies the live owner and recipient before navigation is confirmed. A preferred result is advisory, not send authorization. The separate confirmed text-send operation remains required. Chat-side integration and live selector validation remain pending.

## 0.1.29 linkless result inspection
Use Open for history inspection with the search query, exact displayed name, one-based candidate row number and expected match count. The command refuses changed counts, hidden matches and unsupported controls. The row number is not a VK ID. Inspecting may mark messages read, but cannot send. The returned route and visible history metadata support disambiguation, not automatic identity verification. Missing numeric IDs, avatars and absolute timestamps stay unknown. Verify the account and recipient independently before saving or sending.

## 0.1.30 stable search results
The owner search and inspection commands require four identical consecutive rendered snapshots and a matching final structural signature. Counts distinguish all exact-name rows from visible exact-name rows. Loading resets settlement. If the result set changes, no candidate is opened; inspect the reported counts and refresh the search. The signature detects UI changes, not identity. Existing independent profile checks and explicit send controls are still required.

## 0.1.31 search rejection diagnostics
The owner search result includes bounded observations with accepted counts and same-as-previous state or an allowlisted rejected reason (tab/container count, row nesting/limit, visible loading indicator, title count/parts/value, row structure limit). Unknown reasons remain unknown. The four-consecutive-observation and final signature guards remain unchanged. No additional permission or send behavior is introduced.
