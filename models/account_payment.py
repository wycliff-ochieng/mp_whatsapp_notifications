from odoo import models
 
from .whatsapp_notification import WhatsappNotificationMixin
 
 
class AccountPayment(models.Model, WhatsappNotificationMixin):
    _inherit = "account.payment"
 
    def action_post(self):
        result = super().action_post()
        for payment in self:
            # Only notify for inbound payments (money received from customers)
            if payment.payment_type != "inbound":
                continue
            account = self._whatsapp_get_account(payment)
            if account and account.auto_send_payment and account.allow_payment_messages:
                payment._whatsapp_notify(
                    payment,
                    "payment_template_id",
                    payment.partner_id,
                    is_automatic=True,
                )
        return result

    def action_manual_send_whatsapp_payment(self):
        """Manual send button on payment form."""
        for payment in self:
            payment._whatsapp_notify(
                payment,
                "payment_template_id",
                payment.partner_id,
            )

    def action_manual_send_whatsapp(self):
        # Backward-compatible alias used by existing buttons.
        return self.action_manual_send_whatsapp_payment()
 
