# Demo configuration

Install TRC VK Messenger Demo separately. Keep Protection Mode enabled. Use the Ingress panel and Open Firefox to authenticate to your own VK account. The new slug has separate app data and profile; no migration is intended. Keep the stable app installed and its backup intact. Configure control_user_id with your own Home Assistant user ID if needed. Bridge capabilities are disabled by default. Never publish credentials, profiles, or conversation data.

The document panel only prepares a selected TXT/PDF locally (up to 5 MiB) and inspects a document attachment. Automatic live document upload, native retry and sending are not enabled. Use the native VK UI for manual test interactions. The recovery modules were tested on a synthetic loopback page, not live VK. Demo is not a stable upgrade. 

## 0.1.23
Internal document entry inspection recognizes VK message selection mode and the exact native attachment menu structure, including its temporarily inert header and editor wrapper. Real VK Chrome inspection confirmed closed editor, menu and FilePicker states; the one-off File click was manually guarded outside the package. The package does not enable automatic live clicks, file selection, retries or send. The direct isolated Firefox ESR fixture passed. No app-data or permission changes; Supervisor installation/upgrade is not yet verified.
