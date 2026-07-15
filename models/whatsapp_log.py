from odoo import api, fields, models
 
 
class WhatsappLog(models.Model):
    _name = "whatsapp.notification.log"
    _description = "WhatsApp Notification Log"
    _order = "sent_at desc"
    _rec_name = "display_name"
 
    # ---------- Core Fields ----------
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        index=True,
        ondelete="set null",
    )
    phone = fields.Char(string="Phone Number")
    message_type = fields.Selection(
        [
            ("quotation", "Quotation"),
            ("sale", "Sale Confirmation"),
            ("invoice", "Invoice"),
            ("reminder_soon", "Due Soon Reminder"),
            ("reminder_today", "Due Today Reminder"),
            ("reminder_overdue", "Overdue Reminder"),
            ("payment", "Payment Receipt"),
            ("workshop_start", "Workshop Start"),
            ("workshop_end", "Workshop End"),
            ("workshop_dispatch", "Workshop Dispatch"),
            ("partner", "Customer Follow-up"),
        ],
        string="Message Type",
        required=True,
    )
    template_id = fields.Many2one(
        "whatsapp.template",
        string="Template Used",
        ondelete="set null",
    )
 
    # ---------- Related Document (reference) ----------
    res_model = fields.Char(string="Document Model")
    res_id = fields.Integer(string="Document ID")
    res_name = fields.Char(
        string="Document",
        compute="_compute_res_name",
        store=True,
    )
 
    # ---------- Status ----------
    sent_at = fields.Datetime(string="Sent At", default=fields.Datetime.now, index=True)
    status = fields.Selection(
        [
            ("queued", "Queued"),
            ("sent", "Sent"),
            ("skipped", "Skipped"),
            ("error", "Error"),
        ],
        string="Status",
        default="sent",
    )
    wa_message_id = fields.Many2one("whatsapp.message", string="WhatsApp Message", ondelete="set null")
    wa_message_uid = fields.Char(related="wa_message_id.msg_uid", string="WhatsApp Message ID", store=True)
    wa_delivery_state = fields.Selection(
        related="wa_message_id.state",
        string="Delivery Status",
        store=True,
    )
    wa_failure_reason = fields.Char(
        related="wa_message_id.failure_reason",
        string="Delivery Details",
        store=True,
    )
    notes = fields.Text(string="Notes / Error Details")
 
    # ---------- Computed ----------
    display_name = fields.Char(
        string="Display Name",
        compute="_compute_display_name",
        store=True,
    )
 
    @api.depends("res_model", "res_id")
    def _compute_res_name(self):
        for rec in self:
            if rec.res_model and rec.res_id:
                try:
                    doc = self.env[rec.res_model].sudo().browse(rec.res_id)
                    rec.res_name = doc.display_name or f"{rec.res_model},{rec.res_id}"
                except Exception:
                    rec.res_name = f"{rec.res_model},{rec.res_id}"
            else:
                rec.res_name = False
 
    @api.depends("partner_id", "message_type", "sent_at")
    def _compute_display_name(self):
        for rec in self:
            partner = rec.partner_id.name or "Unknown"
            mtype = dict(rec._fields["message_type"].selection).get(rec.message_type, "")
            rec.display_name = f"{partner} – {mtype}"
 
    #  Helper 
    @api.model
    def _log(self, record, message_type, template, partner, status="sent", notes=None, wa_message=None):
        """
        Convenience method called from WhatsappNotificationMixin after each send attempt.
 
        Usage::
            self.env["whatsapp.notification.log"]._log(
                record=invoice,
                message_type="invoice",
                template=template,
                partner=invoice.partner_id,
                status="sent",
            )
        """
        phone = (partner.mobile or partner.phone or "").strip() if partner else ""
        self.create(
            {
                "partner_id": partner.id if partner else False,
                "phone": phone,
                "message_type": message_type,
                "template_id": template.id if template else False,
                "res_model": record._name if record else False,
                "res_id": record.id if record else False,
                "status": status,
                "notes": notes,
                "wa_message_id": wa_message.id if wa_message else False,
            }
        )
 
