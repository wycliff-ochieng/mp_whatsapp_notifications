from odoo import fields, models


class WhatsappAccount(models.Model):
    _inherit = "whatsapp.account"

    # Master Switch & Test
    notifications_enabled = fields.Boolean(
        string="Enable All Automations",
        default=False,
    )
    test_number = fields.Char(
        string="WhatsApp Test Number",
        help="Overrides customer numbers for testing.",
    )

    # Cost-Control Granular Switches
    allow_quotation_messages = fields.Boolean("Allow Quotation Messages", default=True)
    allow_sale_messages = fields.Boolean("Allow Sale Confirmation Messages", default=True)
    allow_invoice_messages = fields.Boolean("Allow Invoice Messages", default=True)
    allow_reminder_messages = fields.Boolean("Allow Payment Reminder Messages", default=True)
    allow_payment_messages = fields.Boolean("Allow Payment Receipt Messages", default=True)
    allow_workshop_messages = fields.Boolean("Allow Workshop Messages", default=True)
    allow_partner_messages = fields.Boolean("Allow Customer Follow-up Messages", default=True)

    auto_send_quotation = fields.Boolean("Auto-Send on Quotation Creation", default=False)
    auto_send_invoice = fields.Boolean("Auto-Send on Invoice Validation", default=False)
    auto_send_reminders = fields.Boolean("Auto-Send Invoice Reminders", default=False)
    auto_send_payment = fields.Boolean("Auto-Send Payment Receipts", default=False)
    auto_send_sale_confirm = fields.Boolean("Auto-Send on Sale Confirmation", default=False)
    auto_send_workshop = fields.Boolean("Auto-Send Workshop Notifications", default=False)
    overdue_reminder_interval_days = fields.Integer(
        string="Overdue Reminder Interval (Days)",
        default=7,
        help="Minimum days between overdue reminders for the same invoice. "
             "Set to 0 to send daily.",
    )

    # Template Fields
    quotation_template_id = fields.Many2one("whatsapp.template", string="Quotation Template")
    invoice_template_id = fields.Many2one("whatsapp.template", string="Invoice Template")
    reminder_soon_template_id = fields.Many2one("whatsapp.template", string="Due Soon Template")
    reminder_today_template_id = fields.Many2one("whatsapp.template", string="Due Today Template")
    reminder_overdue_template_id = fields.Many2one("whatsapp.template", string="Overdue Template")
    payment_template_id = fields.Many2one("whatsapp.template", string="Payment Received Template")

    sale_template_id = fields.Many2one(
        "whatsapp.template",
        string="Sale Order Confirmation Template",
    )
    workshop_start_template_id = fields.Many2one(
        "whatsapp.template",
        string="Workshop Start Template",
    )
    workshop_end_template_id = fields.Many2one(
        "whatsapp.template",
        string="Workshop End Template",
    )
    workshop_dispatch_template_id = fields.Many2one(
        "whatsapp.template",
        string="Workshop Dispatch Template",
    )
    partner_template_id = fields.Many2one(
        "whatsapp.template",
        string="Customer Follow-up Template",
    )
