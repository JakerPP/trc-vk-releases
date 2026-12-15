# TRC VK Messenger Browser — Demo 0.1.35

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Preserve `/data/browser/profile`, app settings, owner ID, contact book, send journal, Ingress and Protection Mode. Do not uninstall or transfer profiles.


When several contacts share a name, the owner Find and Open Dialog command chooses the uniquely latest verified message among local conversation results. Global-only rows are excluded. Missing or tied dates, hidden candidates, conflicting profile/route evidence or a changed result set prevent automatic choice. Navigation does not authorize sending. Live VK must provide route-linked last-message timestamps; this is not yet verified on the live site.

Verified source c85f9298364c2e793201137dd81185fc73c2fba1, CI 49658833473: Python regressions, 84 DOM cases, Docker build successful.
