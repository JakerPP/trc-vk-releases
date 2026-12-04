# TRC VK Messenger Browser — Demo 0.1.24

Existing repository app slug `trc_vk_browser`. This experimental update replaces version 0.1.23 for that same repository app. Do not uninstall it first. Make a Home Assistant app backup including its data before upgrading. The runtime profile path `/data/browser/profile`, app config mapping, option schema, user ID and default permissions are unchanged; actual in-place upgrade and profile retention have not yet been tested. A local app (`local_trc_vk_browser`) cannot discover updates from a different repository identity.

Includes the candidate's reading tools, owner-only local document preparation and read-only attachment inspection. Automated live upload, retry and general send are not enabled. The previous one-off experimental sender is retired; existing journal is not reset. The native VK interface remains available. Keep Protection Mode on. Existing bridge options are preserved by the configuration schema. The previous source package is preserved on branch `archive/stable-0.1.13.2`; this branch is not a backup of user data.

Source candidate 93541ed9b51f36a2521904449117eeaa7d19d4eb passed CI 47344665045. Real Chrome entry-state inspection passed; live HA runtime and update not verified. This is a Demo, not a production-stable certification.

0.1.24 adds owner-only structured visible history (author labels, emoji, bounded DOM IDs) and explicit text preflight. Profile-link checks are based on proposed UI selectors, verified on a synthetic page only. No live send route is exposed. Journal replay protection was verified using isolated Firefox ESR. Author labels are not independently authenticated identities; no delivery proof.
