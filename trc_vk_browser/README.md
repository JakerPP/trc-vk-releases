# TRC VK Messenger Browser — Demo 0.1.26

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Profile path `/data/browser/profile`, option schema, Ingress and privilege defaults are unchanged. Do not uninstall or transfer profiles.

Experimental owner-only text send and operation-status actions. Use the panel, exact open dialog URL, expected account and recipient profile paths, a unique operation ID and explicit confirmation. A single local journal reserves the attempt before one click, prevents replay of that operation and blocks unresolved matching attempts. An observed outgoing history row is not delivery confirmation. If uncertain, inspect VK history and the journal; do not retry automatically. Unknown account, recipient, editor, attachments, or unsupported UI causes refusal. Live profile selector compatibility remains unverified. The ordinary read-only bridge is unchanged. No automatic live file upload/send or Retry.

Exact source 17d686bfbee4d092721d441c42a244288b506c0b, successful CI 47494031214 including isolated Firefox synthetic live-shape send tests. Actual HA 0.1.26 runtime and live sending are not verified. Prior source 4d2327e4fa1f4d7a625d8afa376b971d13fba744 is available for rollback; this is not a backup of app data. Keep Protection Mode enabled.
