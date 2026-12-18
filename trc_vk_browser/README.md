# TRC VK Messenger Browser — Demo 0.1.36

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Preserve `/data/browser/profile`, app settings, owner ID, contact book, send journal, Ingress and Protection Mode. Do not uninstall or transfer profiles.


When several contacts share a name, the owner Find and Open Dialog command chooses the uniquely latest verified message among local conversation results. Global-only rows are excluded. Missing or tied dates, hidden candidates, conflicting profile/route evidence or a changed result set prevent automatic choice. Navigation does not authorize sending. Live VK must provide route-linked last-message timestamps; this is not yet verified on the live site.

Owner-only inspection can now address bounded local conversation matches separately from global search results, even when total exact-name matches exceed ten. Requires explicit global boundary, stable search fingerprint, visible local rows, and an empty verified composer before leaving an open dialog. It is evidence collection only; no identity, automatic recency resolution, or send authorization is implied.

Reviewed source c844fa42e2240f791f95eb7693f2828df393a259; GitHub CI 49982396761 passed (91 DOM scenarios, Python safeguards and isolated Docker build). Live validation pending.
