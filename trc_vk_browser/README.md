# TRC VK Messenger Browser — Demo 0.1.28

Update the existing repository app slug `trc_vk_browser` in place. Back up app data first. Profile path `/data/browser/profile`, option schema, Ingress and privilege defaults are unchanged. Do not uninstall or transfer profiles.

Adds owner-only recipient details, candidate cards with validated avatar URLs where available, numeric profile evidence and explicit route-matched last-message timestamps. Missing evidence remains unknown. Identical numeric IDs merge only when routes and timestamps do not conflict. A preferred candidate is marked only when all distinct visible candidates have comparable verified dates, numeric profiles and routes. Search results remain incomplete; no automatic sending follows the preference.

The local per-owner SQLite address book stores explicitly confirmed aliases and recipient profile/route bindings, with conflict rejection. Open saved contact verifies live owner and recipient profile links and exact route before returning the current dialog. Experimental single-send and status commands remain separate. Never retry an uncertain send automatically. Read-only bridge and profile remain unchanged. No automated file send.

Exact source bb083616da2a0a0fa603ce336cc8ae9777acc230, successful CI 47498188061. Live 0.1.28 identity links, avatars, date evidence and contact storage remain to be verified. Prior source f54717e5d9feb600afbdca17884d4546c6f2f47c is available for rollback; this is not a data backup. Keep Protection Mode enabled.
