# TRC VK Messenger Browser — Demo 0.1.31

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Profile path `/data/browser/profile`, option schema, Ingress and privilege defaults are unchanged. Do not uninstall or transfer profiles.

Adds bounded per-poll diagnostics to the stable rendered search. Rejected observations report only allowlisted structural or loading reasons; accepted observations report counts and whether evidence matched the preceding observation. No raw unrelated labels, attributes, previews or diagnostic secrets are returned by this change. Four consecutive matching observations, eight-poll bound and final structural signature check remain unchanged. Signatures and row ordinals are not recipient identities. A mismatch stops navigation.

Existing owner-only candidate inspection, address book, independently verified contact opening and confirmed single-send commands remain separate. Do not infer identity or recency from row order, selection, visible message count or unknown dates. Never retry an uncertain send automatically. Read-only bridge and profile remain unchanged. Opening may mark messages read.

Exact source d50d469e8533bcaa713a385e7838df9fdce72a5d, successful CI 47605541586 (53 synthetic DOM cases plus package and isolated Firefox tests). Live 0.1.31 validation remains pending. Prior source 30e2465c51c40795f668bb302fe51a4af59b4d76 is available for rollback; this is not a data backup. Keep Protection Mode enabled.
