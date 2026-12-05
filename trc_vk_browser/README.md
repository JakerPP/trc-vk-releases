# TRC VK Messenger Browser — Demo 0.1.27

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Profile path `/data/browser/profile`, option schema, Ingress and privilege defaults are unchanged. Do not uninstall or transfer profiles.

Adds the owner-only Find and open dialog command. It uses the exact requested name and a search query, opens a verified search field/control, checks rendered candidates for ambiguity, opens one matching result, then confirms the resulting title and route. The search operation does not send messages. Rendered results are not a complete directory, and an exact name is not independently verified account identity. Actual VK search controls and result markup remain unverified.

The experimental single-send and journal status commands from 0.1.26 remain unchanged: independently verify the owner and recipient profile paths and exact conversation URL before explicitly confirming a send. Never retry an uncertain operation automatically. The read-only bridge is unchanged. No automated file send.

Exact source ed50ac531f58bbfeb602cb2aa82b13ef529283ff, successful CI 47495429719, including 12 new synthetic browser search cases. Actual HA 0.1.27 runtime and live find/open remain unverified. Prior source 7b64c0780df42f8ce8647da2283bac1a019fa1ef is available for rollback; this is not a data backup. Keep Protection Mode enabled.
