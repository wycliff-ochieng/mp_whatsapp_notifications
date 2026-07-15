from odoo import models

from .whatsapp_notification import WhatsappNotificationMixin


class ResPartner(models.Model, WhatsappNotificationMixin):
    _inherit = "res.partner"

    def action_manual_send_whatsapp_followup(self):
        for partner in self:
            partner._whatsapp_notify(partner, "partner_template_id", partner)
