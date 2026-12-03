# 0.1.12 review snapshot — not a release

Source archive SHA-256: 0a1de04f222190dde564854979864c7462090d18d053f45fe637c51830ebf73c.

The eight changed/new application files, focused test and original candidate notes are stored here as text for review only. The owner-specific VK dialogue URL has been replaced in three files with a non-routable placeholder; the original archive has not changed. This is not an installable app, an exact binary archive, or a portable release. The installable baseline remains 0.1.11 in the ordinary app directory. Do not rename these review files into app files or connect this branch as an update channel.

The candidate notes record 19 focused tests passed, incomplete broader regression, no HAOS build or live sending test. Installation was previously denied; this review snapshot must not be used to circumvent that denial.

## Future release channel
- Private GitHub is the development repository; main is the reviewed baseline, develop is for review.
- No automatic publishing or deployment. Review and test future supported releases separately.
- Home Assistant documents URL-based app repositories, but an authenticated private-repository update route has not been verified. Do not embed credentials in URLs or disable protection.
- A repository install has a different app identifier from a local app. Before a future authorized migration, verify a restorable backup of application data and settings and test a separate installation. Keep the original app until the migration is verified.
- Each installation uses the owner's own Home Assistant and VK session. No shared service or credentials.

References:
https://contributors.home-assistant.io/apps/guides/repository/
https://contributors.home-assistant.io/apps/how-apps-work/
https://github.com/home-assistant/supervisor/issues/7453
