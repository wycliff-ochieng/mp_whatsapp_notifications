# Cidervine WhatsApp Notifications — Setup

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Odoo | 18.0 | Enterprise edition with `whatsapp` module |
| WhatsApp Business Account | Any | Must be configured in Odoo WhatsApp app |
| WhatsApp Template | Pre-approved by Meta | One per message type (quotation, invoice, etc.) |
| Phone number | International format | Recipient numbers stored on `res.partner` |
| Python packages | None | No external dependencies beyond Odoo |

## Configuration Steps

### 1. Install the module

**UI:** Apps > Cidervine WhatsApp Notifications > Install.

```bash
# CLI alternative
./odoo-bin -d <database> -i mp_whatsapp_notifications --stop-after-init
```

### 2. Configure a WhatsApp account

**UI:** WhatsApp app > Accounts > select or create an account.

Ensure the account has:
- A valid WhatsApp Business API connection
- **Allowed Companies** set to the relevant company
- **Active** toggle enabled

The module looks up the account via:

```
whatsapp.account → filter by allowed_company_ids + active
```

### 3. Assign WhatsApp templates

Navigate to **WhatsApp > Account > Business Notification Rules**.

For each message type, select a pre-approved WhatsApp template:

| Field | Required | Description |
|---|---|---|
| Quotation Template | Optional | Sent for draft/sent quotations |
| Sale Order Confirmation Template | Optional | Sent when order is confirmed |
| Invoice Template | Optional | Sent on invoice validation |
| Due Soon Template | Optional | Sent 3 days before due date |
| Due Today Template | Optional | Sent on the due date |
| Overdue Template | Optional | Sent after due date passes |
| Payment Received Template | Optional | Sent on inbound payment |
| Workshop Start Template | Optional | Sent when service starts |
| Workshop End Template | Optional | Sent when service completes |
| Workshop Dispatch Template | Optional | Sent when vehicle is dispatched |
| Customer Follow-up Template | Optional | Sent via partner form button |

Templates must include placeholders matching the keys from
`_whatsapp_build_context()`:

```
{{partner_name}}, {{company_name}}, {{sale_name}}, {{invoice_name}},
{{amount_total}}, {{currency_name}}, {{due_date}}, {{amount_residual}},
{{portal_url}}, {{pdf_url}}, {{sale_user}}, {{invoice_user}}
```

### 4. Set the master switch and toggles

In the same **Business Notification Rules** section:

| Step | Field | Action |
|---|---|---|
| 4a | Enable All Automations | Check to allow automated sends |
| 4b. | Test Number Override | Enter `+15551234567` for sandbox testing |
| 4c. | Overdue Reminder Interval (Days) | Default 7. Set 0 for daily reminders. |

### 5. Enable category and auto-send toggles

For each business event, enable two things:

1. **Allow** toggle — permits the message category (e.g., `Allow Invoice Messages`)
2. **Auto-Send** toggle — enables automatic sending (e.g., `Auto-Send on Invoice
   Validation`)

| Event | Allow field | Auto-Send field |
|---|---|---|
| Quotation | Allow Quotation Messages | Auto-Send on Quotation Creation |
| Sale confirmation | Allow Sale Confirmation Messages | Auto-Send on Sale Confirmation |
| Invoice | Allow Invoice Messages | Auto-Send on Invoice Validation |
| Reminder | Allow Payment Reminder Messages | Auto-Send Invoice Reminders |
| Payment receipt | Allow Payment Receipt Messages | Auto-Send Payment Receipts |
| Workshop | Allow Workshop Messages | Auto-Send Workshop Notifications |
| Customer follow-up | Allow Customer Follow-up Messages | (manual only) |

### 6. Ensure partner phone numbers

Each partner who should receive WhatsApp messages must have a `mobile` or
`phone` field set in international format (e.g., `+971501234567`).

**UI:** Contacts > [Partner] > Phone or Mobile.

### 7. Verify the cron job

The invoice reminder cron is installed automatically:

- **Name:** WhatsApp: Send Invoice Reminders
- **Schedule:** Daily
- **Technical:** `ir.cron` > "WhatsApp: Send Invoice Reminders"

To check: Settings > Technical > Scheduled Actions > search "WhatsApp".

### 8. Test the setup

Test with the test number override:
1. Set **Test Number Override** to your personal phone (e.g., `+15551234567`).
2. Create a draft quotation and confirm the order.
3. Go to **WhatsApp > Message Log** and verify a log entry appears.
4. If status is `error`, check the **Notes** column for details.
5. Clear the test number when done.

**UI path for logs:** WhatsApp > Message Log.

## Running Tests

The module has no automated tests. See [TESTING.md](TESTING.md) for manual
test procedures and edge case validation.

```bash
# Run Odoo test framework (will find no tests currently)
./odoo-bin -d <database> --test-tags mp_whatsapp_notifications --stop-after-init
```

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| Module not found in Apps | Not marked as installable/application | Check `__manifest__.py` has `"application": True, "installable": True` |
| Templates not loading | WhatsApp account not active | Verify the account has `Active` checked and `Allowed Companies` set |
| "No WhatsApp account configured" in chatter | No matching account found | Create or activate an account with matching company |
| Reminder cron not firing | Cron not activated | Go to Settings > Technical > Scheduled Actions and activate "WhatsApp: Send Invoice Reminders" |
| Test number not working | Wrong format | Use full international format: `+15551234567` |
| Auto-send not triggering | Toggle not enabled | Check both the Allow toggle and the Auto-Send toggle for the event |
