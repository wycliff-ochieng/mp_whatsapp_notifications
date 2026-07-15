from odoo import api, models

from .whatsapp_notification import WhatsappNotificationMixin


class SaleOrder(models.Model, WhatsappNotificationMixin):
    _inherit = "sale.order"

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        for order in orders:
            account = self._whatsapp_get_account(order)
            if account and account.auto_send_quotation and account.allow_quotation_messages:
                order._whatsapp_notify(order, "quotation_template_id", order.partner_id, is_automatic=True)
        return orders

    def action_manual_send_whatsapp_quotation(self):
        for order in self:
            order._whatsapp_notify(order, "quotation_template_id", order.partner_id)

    def action_manual_send_whatsapp(self):
        # Backward-compatible alias used by existing buttons.
        return self.action_manual_send_whatsapp_quotation()

    def action_manual_send_whatsapp_sale_confirmation(self):
        for order in self:
            order._whatsapp_notify(order, "sale_template_id", order.partner_id)

    def action_confirm(self):
        result = super().action_confirm()
        for order in self:
            account = self._whatsapp_get_account(order)
            if account and account.auto_send_sale_confirm and account.allow_sale_messages:
                order._whatsapp_notify(
                    order,
                    "sale_template_id",
                    order.partner_id,
                    is_automatic=True,
                )
        return result
