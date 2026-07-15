from odoo import models

from .whatsapp_notification import WhatsappNotificationMixin


class WorkshopOrder(models.Model, WhatsappNotificationMixin):
    _inherit = "workshop.order"

    def start_service(self):
        result = super().start_service()
        for order in self:
            account = self._whatsapp_get_account(order)
            if account and account.auto_send_workshop and account.allow_workshop_messages:
                order._whatsapp_notify(
                    order,
                    "workshop_start_template_id",
                    order.vehicle_owner,
                    is_automatic=True,
                )
        return result

    def end_service(self):
        result = super().end_service()
        for order in self:
            account = self._whatsapp_get_account(order)
            if account and account.auto_send_workshop and account.allow_workshop_messages:
                order._whatsapp_notify(
                    order,
                    "workshop_end_template_id",
                    order.vehicle_owner,
                    is_automatic=True,
                )
        return result

    def dispatch_service(self):
        result = super().dispatch_service()
        for order in self:
            account = self._whatsapp_get_account(order)
            if account and account.auto_send_workshop and account.allow_workshop_messages:
                order._whatsapp_notify(
                    order,
                    "workshop_dispatch_template_id",
                    order.vehicle_owner,
                    is_automatic=True,
                )
        return result

    def action_manual_send_whatsapp_workshop_start(self):
        for order in self:
            order._whatsapp_notify(order, "workshop_start_template_id", order.vehicle_owner)

    def action_manual_send_whatsapp_workshop_end(self):
        for order in self:
            order._whatsapp_notify(order, "workshop_end_template_id", order.vehicle_owner)

    def action_manual_send_whatsapp_workshop_dispatch(self):
        for order in self:
            order._whatsapp_notify(order, "workshop_dispatch_template_id", order.vehicle_owner)
