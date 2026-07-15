# Postmortem

- Initial implementation relies on WhatsApp composer model availability; missing module logs a chatter note and skips sending.
- Install error resolved by using Python mixin inheritance for `whatsapp.notification.mixin` instead of multi-model `_inherit` lists.
- Settings view parse error caused by legacy xpath `//div[hasclass('settings')]`; fixed by inserting an `app` and `block` under the base settings `form`.
- Module was not visible in the Apps list because its manifest used `application=False`; fixed by switching it to `True`.
- Settings were previously stored in `res.config.settings` and hidden in General Settings; moved to `whatsapp.account` to keep configuration inside the WhatsApp app.
- Added a per-account enable switch to avoid sending from accounts that are not configured yet.
