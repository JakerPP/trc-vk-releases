# Demo upgrade of the existing repository app

Keep the existing `trc_vk_browser` app installed. Back it up with data before updating. Refresh the Supervisor app catalog, then update the existing repository app to 0.1.25. The local app identity `local_trc_vk_browser` is separate and will not receive this repository update. Do not remove local apps or transfer profiles without an explicit migration plan.

Profile `/data/browser/profile`, app config mapping, option schema, Ingress, architecture and privilege defaults match 0.1.13.2. Actual profile persistence, legacy journal lookup and migration are unverified on HA. Keep Protection Mode enabled. Do not expose credentials or change bridge permissions. Existing experimental send controls are retired; only status lookup of an existing legacy record is supported. Native VK can be used manually. Document preparation is local and limited to 5 MiB TXT/PDF; automated live upload, retry and send remain disabled.

## 0.1.24
Use the structured history button for visible rows and author labels with emoji. Use text preflight with exact current conversation URL, self and recipient profile paths, unique operation ID and confirmation. This reads only. Unknown UI or account/recipient mismatch fails closed. No automatic live send, upload or Retry action enabled. Real HA upgrade and live profile selector validation remain to be checked.

## 0.1.25
Refresh the app catalog, update in place, then refresh the panel without cache. Open one dialog in the existing Firefox profile. Use current-dialog to obtain its exact URL, including entrypoint=list_all if present. For ordinary reading leave the marker empty. Structured reading accepts only the verified canonical route or its exact supported list_all query; arbitrary query parameters are rejected. The new reading fixes passed isolated regression tests; actual HA 0.1.25 reading remains to be verified. Text-send validation and permissions are unchanged.
