{
    "name": "Cidervine WhatsApp Notifications",
    "version": "18.0.1.0.0",
    "summary": "WhatsApp notifications for sales, workshop, and invoices",
    "category": "Sales",
    "license": "LGPL-3",
    "depends": [
        "sale",
        "account",
        "mp_cidervine_workshop_2",
        "whatsapp",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron_data.xml",
        "views/whatsapp_account_views.xml",
        "views/whatsapp_log_views.xml",
        "views/whatsapp_button_views.xml",
    ],
    "application": True,
    "installable": True,
}
