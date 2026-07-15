from datetime import timedelta
from odoo import api, fields, models

from .whatsapp_notification import WhatsappNotificationMixin


class AccountMove(models.Model, WhatsappNotificationMixin):
    _inherit = "account.move"

    def _get_manual_reminder_template_field(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        if not self.invoice_date_due:
            return "reminder_overdue_template_id"
        if self.invoice_date_due < today:
            return "reminder_overdue_template_id"
        if self.invoice_date_due == today:
            return "reminder_today_template_id"
        if self.invoice_date_due == today + timedelta(days=3):
            return "reminder_soon_template_id"
        return "reminder_today_template_id"

    def action_post(self):
        result = super().action_post()
        for move in self:
            if move.move_type == "out_invoice":
                account = self._whatsapp_get_account(move)
                if account and account.auto_send_invoice and account.allow_invoice_messages:
                    move._whatsapp_notify(
                        move,
                        "invoice_template_id",
                        move.partner_id,
                        is_automatic=True,
                    )
        return result

    def action_manual_send_whatsapp_invoice(self):
        for move in self:
            move._whatsapp_notify(move, "invoice_template_id", move.partner_id)

    def action_manual_send_whatsapp(self):
        # Backward-compatible alias used by existing buttons.
        return self.action_manual_send_whatsapp_invoice()

    def action_manual_send_whatsapp_reminder(self):
        for move in self.filtered(lambda m: m.move_type == "out_invoice"):
            template_field = move._get_manual_reminder_template_field()
            move._whatsapp_notify(move, template_field, move.partner_id)

    @api.model
    def _cron_send_whatsapp_reminders(self):
        today = fields.Date.context_today(self)
        unpaid_invoices = self.search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ('not_paid', 'partial')),
            ('invoice_date_due', '!=', False)
        ])

        for inv in unpaid_invoices:
            account = self._whatsapp_get_account(inv)
            if not account or not account.notifications_enabled:
                continue
            if not account.auto_send_reminders or not account.allow_reminder_messages:
                continue

            due_date = inv.invoice_date_due

            # Reminder 1: 3 days before due date
            if due_date == today + timedelta(days=3):
                inv._whatsapp_notify(inv, "reminder_soon_template_id", inv.partner_id, is_automatic=True)

            # Reminder 2: Due today
            elif due_date == today:
                inv._whatsapp_notify(inv, "reminder_today_template_id", inv.partner_id, is_automatic=True)

            # Reminder 3: Overdue (any invoice past due date)
            # Uses configurable interval to avoid daily spam.
            elif due_date < today:
                overdue_dedup = (account.overdue_reminder_interval_days or 0) * 24
                inv._whatsapp_notify(
                    inv, "reminder_overdue_template_id", inv.partner_id,
                    dedup_hours=overdue_dedup,
                    is_automatic=True,
                )
