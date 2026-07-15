from datetime import timedelta

from odoo import api, fields, models, _

# How long to suppress duplicate messages of the same type on the same record.
# Set to 0 to disable deduplication.
_DEDUP_HOURS = 6


class WhatsappNotificationMixin(models.AbstractModel):
    _name = "whatsapp.notification.mixin"
    _description = "WhatsApp notification helper"
    _WHATSAPP_CATEGORY_BY_TEMPLATE_FIELD = {
        "quotation_template_id": "allow_quotation_messages",
        "sale_template_id": "allow_sale_messages",
        "invoice_template_id": "allow_invoice_messages",
        "reminder_soon_template_id": "allow_reminder_messages",
        "reminder_today_template_id": "allow_reminder_messages",
        "reminder_overdue_template_id": "allow_reminder_messages",
        "payment_template_id": "allow_payment_messages",
        "workshop_start_template_id": "allow_workshop_messages",
        "workshop_end_template_id": "allow_workshop_messages",
        "workshop_dispatch_template_id": "allow_workshop_messages",
        "partner_template_id": "allow_partner_messages",
    }

    def _whatsapp_get_account(self, record):
        company = getattr(record, "company_id", False) or self.env.company
        if not company:
            return False
        return self.env["whatsapp.account"].sudo().search(
            [("allowed_company_ids", "in", company.id), ("active", "=", True)],
            limit=1,
            order="id",
        )

    def _whatsapp_get_template(self, account, field_name):
        if not account:
            return False
        template = getattr(account, field_name, False)
        return template if template and template.exists() else False

    def _whatsapp_get_phone(self, partner):
        if not partner:
            return False
        phone = (partner.mobile or partner.phone or "").strip()
        return phone or False

    def _whatsapp_get_test_number(self, account):
        # Returns the test number configured on the WhatsApp account (if any)
        if not account:
            return False
        return (account.test_number or "").strip()

    def _whatsapp_is_category_enabled(self, account, template_field):
        if not account:
            return False
        allow_field = self._WHATSAPP_CATEGORY_BY_TEMPLATE_FIELD.get(template_field)
        if not allow_field:
            return True
        return bool(getattr(account, allow_field, True))

    def _whatsapp_build_context(self, record, partner):
        """Build a dict of variables that can be used in WhatsApp templates.

        The keys match the placeholder names used in the configurable templates:
        {{partner_name}}, {{sale_name}}, {{invoice_name}}, {{amount_total}},
        {{currency_name}}, {{due_date}}, {{portal_url}}, {{pdf_url}} …
        """
        ctx = {
            "partner_name": partner.name or "",
            "company_name": (record.company_id.name if hasattr(record, "company_id") else ""),
        }
        # generic identifiers
        currency = getattr(record, "currency_id", False)
        amount = getattr(record, "amount_total", False) or getattr(record, "amount", 0.0)
        ctx.update({
            "sale_name": getattr(record, "name", ""),
            "invoice_name": getattr(record, "name", ""),
            "amount_total": amount,
            "currency_name": currency.name if currency else "",
            "due_date": getattr(record, "invoice_date_due", ""),
            "amount_residual": getattr(record, "amount_residual", 0.0),
        })
        # portal and pdf links – many models provide get_portal_url
        if hasattr(record, "get_portal_url"):
            ctx["portal_url"] = record.get_portal_url()
        # fallback PDF download URL (standard Odoo content route)
        if record.id:
            ctx["pdf_url"] = f"/web/content/{record._name}/{record.id}?download=1"
        # model‑specific tweaks
        if record._name == "sale.order":
            ctx["sale_user"] = (record.user_id.name or "")
        elif record._name == "account.move":
            ctx["invoice_user"] = (record.invoice_user_id.name if hasattr(record, "invoice_user_id") else "")
        return ctx

    def _whatsapp_send_template(self, record, template, partner, account=None):
        if not record or not template:
            return False
            
        phone = self._whatsapp_get_phone(partner)
        test_number = self._whatsapp_get_test_number(account)
        
        # Override with test number if it exists
        if test_number:
            phone = test_number
            
        if not phone:
            record.message_post(body=_("WhatsApp skipped: missing recipient phone."))
            return False
            
        if "whatsapp.composer" not in self.env:
            record.message_post(body=_("WhatsApp skipped: WhatsApp module not available."))
            return False

        composer_env = self.env["whatsapp.composer"]
        composer_fields = composer_env._fields

        values = {
            "res_model": record._name,
            "res_ids": repr(record.ids),
            "phone": phone,
        }
        
        # Safely detect the template field based on Odoo version
        if "wa_template_id" in composer_fields:
            values["wa_template_id"] = template.id
        elif "template_id" in composer_fields:
            values["template_id"] = template.id
            
        if "partner_id" in composer_fields and partner:
            values["partner_id"] = partner.id

        composer_ctx = {
            'active_model': record._name,
            'active_ids': record.ids,
        }
        
        # Create the composer
        composer = composer_env.with_context(**composer_ctx).create(values)
        # Attach render context so placeholders are replaced
        render_ctx = self._whatsapp_build_context(record, partner)
        if "template_params" in composer_fields:
            composer.template_params = render_ctx
        if "render_context" in composer_fields:
            composer.render_context = render_ctx
        
        # Trigger the send method and return created whatsapp.message rows when possible.
        for method_name in (
            "action_send_whatsapp_template",
            "action_send_message",
            "action_send_whatsapp",
            "action_send",
            "send_whatsapp_message",
            "send_message",
        ):
            if hasattr(composer, method_name):
                result = getattr(composer, method_name)()
                if hasattr(result, "_name") and result._name == "whatsapp.message":
                    return result
                return self.env["whatsapp.message"]
                
        # RADAR: If we get here, Odoo 18 changed the method name entirely. 
        # This will dump the available methods into your chatter so we can find it!
        possible_methods = [m for m in dir(composer) if 'send' in m.lower() or 'action' in m.lower()]
        record.message_post(body=f"WhatsApp skipped: no send method found. Available methods on Composer: {possible_methods}")
        return False


    # Duplicate prevention
    # ------------------------------------------------------------------

    def _whatsapp_is_duplicate(self, record, message_type, dedup_hours=None):
        """
        Return True if the same *message_type* was already sent for this
        record within the deduplication window.

        :param dedup_hours: Override the default window (_DEDUP_HOURS).
        """
        hours = dedup_hours if dedup_hours is not None else _DEDUP_HOURS
        if not hours:
            return False
        cutoff = fields.Datetime.now() - timedelta(hours=hours)
        existing = self.env["whatsapp.notification.log"].sudo().search_count([
            ("res_model", "=", record._name),
            ("res_id", "=", record.id),
            ("message_type", "=", message_type),
            ("status", "in", ["queued", "sent"]),
            ("sent_at", ">=", cutoff),
        ])
        return existing > 0

    # Public entry point
    # ------------------------------------------------------------------

    def _whatsapp_notify(self, record, template_field, partner, dedup_hours=None, is_automatic=False):
        """
        Resolve the account + template, guard duplicates, send, and log.

        :param record:         The Odoo record to notify about.
        :param template_field: Field name on whatsapp.account holding the template.
        :param partner:        res.partner record for the recipient.
        :param dedup_hours:    Override the default dedup window (hours).
        """
        # Derive a log‑friendly message_type from the template field name.
        message_type = template_field.replace("_template_id", "")

        Log = self.env["whatsapp.notification.log"].sudo()

        account = self._whatsapp_get_account(record)
        if not account:
            record.message_post(body=_("WhatsApp skipped: no WhatsApp account configured."))
            Log._log(record, message_type, None, partner, status="skipped",
                     notes="No WhatsApp account configured.")
            return False

        if is_automatic and not account.notifications_enabled:
            Log._log(record, message_type, None, partner, status="skipped",
                     notes="Global automation switch is disabled.")
            return False

        if not self._whatsapp_is_category_enabled(account, template_field):
            record.message_post(body=_("WhatsApp skipped: this message category is disabled in configuration."))
            Log._log(record, message_type, None, partner, status="skipped",
                     notes=f"Category switch is disabled for '{template_field}'.")
            return False

        effective_dedup = dedup_hours if dedup_hours is not None else _DEDUP_HOURS

        # Duplicate guard
        if self._whatsapp_is_duplicate(record, message_type, dedup_hours=effective_dedup):
            record.message_post(
                body=_("WhatsApp skipped: duplicate message suppressed (sent within last %s hours).") % effective_dedup
            )
            Log._log(record, message_type, None, partner, status="skipped",
                     notes=f"Duplicate suppressed within {effective_dedup}h window.")
            return False

        template = self._whatsapp_get_template(account, template_field)
        if not template:
            record.message_post(body=_("WhatsApp skipped: missing template configuration."))
            Log._log(record, message_type, None, partner, status="skipped",
                     notes=f"Template field '{template_field}' not configured on WhatsApp account.")
            return False

        sent_messages = self._whatsapp_send_template(record, template, partner, account=account)
        message = sent_messages[:1] if sent_messages else self.env["whatsapp.message"]

        # Log the outcome
        if sent_messages is not False:
            wa_status = "queued" if message and message.state == "outgoing" else "sent"
            if message and message.state in {"error", "bounced", "cancel"}:
                wa_status = "error"
            Log._log(
                record, message_type, template, partner, status=wa_status,
                notes=(message.failure_reason if message else None),
                wa_message=message,
            )
        else:
            Log._log(record, message_type, template, partner, status="error",
                     notes="send_template returned False — see chatter for details.")

        return sent_messages is not False
