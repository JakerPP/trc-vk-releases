# TRC VK Messenger Browser — Demo 0.1.29

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Profile path `/data/browser/profile`, option schema, Ingress and privilege defaults are unchanged. Do not uninstall or transfer profiles.

Adds owner-only inspection of linkless search results. The ordinal and expected count are used only to open a candidate for investigation; neither establishes identity or permission to send. The inspection returns the verified route and title, visible message count and optional numeric header profile, displayed time and absolute last-message datetime only when a unique history scroller is verified at bottom. Opening a dialog may mark messages read. No message bodies are returned by this inspection. Search avatar extraction also supports a single allowed HTTPS image in the visible avatar wrapper, including CSS backgrounds.

Local address book, conservative recency preference and independently confirmed single-send commands remain unchanged. Do not infer an identity or the latest conversation from search order, selected state, message count or unknown dates. Never retry an uncertain send automatically. Read-only bridge and profile remain unchanged. No automated file send.

Source 1c134e2c1e7c07d1af68ec56d39abf03e5007679, CI 47501340793. Real candidate inspection and avatar extraction remain to be verified. Prior source 9c2e5880395c9c87acaccc30f7caa62bc6799acd is available for rollback; this is not a data backup. Keep Protection Mode enabled.
