# TRC VK Messenger Browser — Demo 0.1.33

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Preserve `/data/browser/profile`, app settings, owner ID, contact book, send journal, Ingress and Protection Mode. Do not uninstall or transfer profiles.

Recognizes the exact live-observed VK dialog query `entrypoint=conversations_search` for reading, search context and candidate inspection, in addition to the existing supported route forms. Unknown parameters, fragments and external targets remain rejected by the explicit navigation/candidate guards. Adds bounded post-open failure observations without repeating a click. The saved-contact binding and live-text send validators remain unchanged; a search route is not recipient identity or permission to send. No automatic retry.

Exact tested source fecebbffb5585d8e4dfcfef39b476bc2389b454f, CI 48944903338 passed Python, JavaScript, owner safeguards, 68 loopback DOM cases and isolated Docker build. Four runtime files changed; send validator, journal and bridge module byte-identical. Live 0.1.33 validation pending. Prior public commit 13fd0da599470c2052c6146fe8266efb3c127f6f is rollback source, not a backup.
