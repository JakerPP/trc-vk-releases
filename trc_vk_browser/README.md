# TRC VK Messenger Browser — Demo 0.1.25

Existing repository app slug `trc_vk_browser`. Update the existing 0.1.24 app; do not uninstall. Back up app data first. Profile path `/data/browser/profile`, app config mapping, options, privileges and Ingress are unchanged. The separate local app identity does not receive repository updates.

0.1.25 fixes two reading failures discovered in the real HA 0.1.24 runtime: structured reads accept the exact observed optional entrypoint=list_all query, and ordinary reads recognize the class-based VK message region without a marker. Unknown routes and ambiguous or mismatched conversations still fail closed. Reading remains limited to visible history, not server delivery or completeness. Exact source candidate bcc191794e373194bf157e35b35a9adb9f2126be passed CI 47489706422. The 0.1.24 runtime and current-dialog action were independently verified in HA; the 0.1.25 installation and corrected live reading are not yet verified.

Owner-only text preflight, local document preparation and attachment inspection remain available. No automatic live send, upload or Retry endpoint. The old experimental sender remains retired. Keep Protection Mode on. No change to bridge options, credentials or profile. Previous source is available at 476e1e7d1497457901922d053f509baedf236ccc; this is not a user-data backup.
