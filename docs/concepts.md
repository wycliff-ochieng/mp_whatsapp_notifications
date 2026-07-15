# Concepts

- WhatsApp notifications use Odoo enterprise WhatsApp templates, mapped per business event.
- A test-number override forces all sends to the Meta test number during validation.
- Supported WhatsApp use cases include quotations, invoice links, thank-you messages, and review/helpdesk links when tied to Odoo events or automations.
- Marketing is allowed in concept, but bulk campaign logic is not implemented in this module.
- Quotation reminders and due-balance follow-ups are excluded unless added as explicit triggers.
- Notification settings live on `whatsapp.account` so credentials and templates are managed in the WhatsApp app.
- Odoo shows modules in the Apps list only when their manifest has `application=True`.
- Notifications can be toggled per WhatsApp account and templates are scoped to the account and model.
