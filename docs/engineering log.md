# Engineering Log

- 2026-06-02: Added mp_whatsapp_notifications addon to send WhatsApp template messages for sale, workshop, and invoice events. Config stored in Settings with test-number override.
- 2026-06-02: Confirmed WhatsApp-only scope includes quotations, invoice links, thank-you, and review/helpdesk templates via Odoo events or automations; marketing is allowed conceptually but not implemented as bulk campaigns. Quotation reminders and due-balance follow-ups remain excluded unless added as explicit triggers.
- 2026-06-02: Fixed model inheritance by using Python mixin inheritance with `whatsapp.notification.mixin` to avoid duplicate model/table definitions during install.
- 2026-06-02: Updated Settings view to use the new `app`/`block` structure under `base.res_config_settings_view_form` to avoid missing `settings` div xpath errors.
- 2026-06-02: Marked mp_whatsapp_notifications as an application so it appears in Odoo's Apps list instead of only as a technical module.
- 2026-06-02: Added a WhatsApp Configuration menu entry to open this module's settings from the WhatsApp app.
- 2026-06-02: Moved notification configuration onto `whatsapp.account` (per account) and extended the WhatsApp account form to manage templates and test number inside the WhatsApp app.
- 2026-06-02: Added account-level enable toggle and limited template pickers by model and account for WhatsApp app configuration.
