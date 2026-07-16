# Cidervine WhatsApp Notifications — Testing

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Odoo | 18.0 | Enterprise with `whatsapp` module |
| WhatsApp Business Account | Configured | Must have approved templates |
| Test phone number | Any | Use `test_number` override to avoid sending to customers |
| WhatsApp templates | Pre-approved | One per message type being tested |
| Odoo user | Admin | Needs `whatsapp.group_whatsapp_admin` |

## Running Unit Tests

The module currently has **no automated test files**. There is no `tests/`
directory in the module. All validation is performed manually.

```bash
# Run the test framework (will discover 0 tests)
./odoo-bin -d <database> --test-tags mp_whatsapp_notifications --stop-after-init
```

## Manual Testing Flows

### Flow 1: Quotation message

**Prerequisites:**
- WhatsApp account configured with `notifications_enabled = True`
- `allow_quotation_messages = True`
- `quotation_template_id` assigned
- Partner has a mobile number
- `test_number` override set (to avoid sending to real customers)

**Steps:**

1. Navigate to Sales > Quotations > Create.
2. Fill in customer, products, and confirm the quotation.
3. Check **WhatsApp > Message Log** for the log entry.

| Expected result | Status | Notes |
|---|---|---|
| Log entry with status `sent` or `queued` | | |
| Chatter message on the quotation | | "WhatsApp message sent" |

**To test the manual button:**

1. Open an existing draft quotation.
2. Click **Send Quotation WA** in the header.
3. Verify a new log entry appears.

### Flow 2: Invoice message

**Prerequisites:**
- `allow_invoice_messages = True`
- `auto_send_invoice = True`
- `invoice_template_id` assigned

**Steps:**

1. Navigate to Invoicing > Customers > Invoices > Create.
2. Create an invoice for a customer with a phone number.
3. Click **Confirm** (Validate).
4. Check **WhatsApp > Message Log** for `message_type = "invoice"`.

**To test the manual button:**

1. Open a validated invoice.
2. Click **Send Invoice WA** in the header.
3. Verify log entry with `message_type = "invoice"`.

### Flow 3: Payment receipt

**Prerequisites:**
- `allow_payment_messages = True`
- `auto_send_payment = True`
- `payment_template_id` assigned

**Steps:**

1. Navigate to an invoice and click **Register Payment**.
2. Select an inbound payment method and validate.
3. Check **WhatsApp > Message Log** for `message_type = "payment"`.

**To test the manual button:**

1. Open an existing inbound payment.
2. Click **Send Receipt WA** in the header.
3. Verify log entry.

### Flow 4: Sale confirmation

**Prerequisites:**
- `allow_sale_messages = True`
- `auto_send_sale_confirm = True`
- `sale_template_id` assigned

**Steps:**

1. Navigate to Sales > Orders > Create a sales order.
2. Click **Confirm**.
3. Check log for `message_type = "sale"`.

**To test the manual button:**

1. Open a confirmed sale order.
2. Click **Send Confirmation WA** in the header.
3. Verify log entry.

### Flow 5: Workshop notifications

**Prerequisites:**
- `allow_workshop_messages = True`
- `auto_send_workshop = True`
- `workshop_start_template_id`, `workshop_end_template_id`,
  `workshop_dispatch_template_id` assigned

**Steps:**

1. Open a workshop order assigned to a vehicle owner with a phone.
2. Click **Start Service** — verify log entry for `workshop_start`.
3. Click **Complete** — verify log entry for `workshop_end`.
4. Click **Dispatch** — verify log entry for `workshop_dispatch`.

**Manual buttons:**

- Open a workshop order at the appropriate stage.
- Click **Send Start WA**, **Send Completion WA**, or **Send Dispatch WA**.
- Verify corresponding log entries.

### Flow 6: Customer follow-up

**Prerequisites:**
- `allow_partner_messages = True`
- `partner_template_id` assigned

**Steps:**

1. Navigate to Contacts > [any partner with phone].
2. In the button box, click the **WhatsApp Follow-up** stat button.
3. Check log for `message_type = "partner"`.

### Flow 7: Manual reminder

**Prerequisites:**
- `allow_reminder_messages = True`
- `reminder_soon_template_id`, `reminder_today_template_id`,
  `reminder_overdue_template_id` assigned

**Steps:**

1. Open a validated, unpaid invoice.
2. Click **Send Reminder WA** in the header.
3. The template is selected automatically based on the due date:

```
Invoice due date context   →   Template used
──────────────────────────────────────────────────
due_date == today + 3 days     reminder_soon_template_id
due_date == today              reminder_today_template_id
due_date < today               reminder_overdue_template_id
(default)                      reminder_today_template_id
```

4. Verify log entry with the matching `message_type`:
   `reminder_soon`, `reminder_today`, or `reminder_overdue`.

## Sandbox / Mock Server Testing

The module does **not** include a sandbox server. For sandbox testing:

1. Configure a **test WhatsApp account** pointing to a Meta test number.
2. Set the **Test Number Override** field on the account.
3. All outgoing messages are redirected to the test number regardless of the
   recipient's phone on the partner record.
4. Use Meta's WhatsApp Business API test tools to preview template rendering.

## Edge Cases

### Test 1: Missing phone number

```bash
# Ensure partner has no mobile or phone set
# Then trigger any notification manually:
#   Open sale order → Send Quotation WA
```
Expected: Chatter note "WhatsApp skipped: missing recipient phone."

### Test 2: Disabled category

```bash
# Set allow_invoice_messages = False on the account
# Validate an invoice
```
Expected: Log entry with `status = "skipped"`. Chatter note about disabled
category.

### Test 3: Disabled master switch

```bash
# Set notifications_enabled = False on the account
# Ensure auto_send_invoice = True
# Validate an invoice
```
Expected: Log entry with `status = "skipped"`. Chatter note "Global automation
switch is disabled." Manual buttons still work (they bypass this guard).

### Test 4: Duplicate suppression

```bash
# Send manual invoice notification twice within 6 hours
# Click Send Invoice WA → wait 10s → click again
```
Expected: Second attempt is logged as `skipped` with note "Duplicate
suppressed within 6h window."

### Test 5: Missing template

```bash
# Clear invoice_template_id on the account
# Validate an invoice
```
Expected: Log entry with `status = "skipped"`. Chatter note "missing template
configuration."

### Test 6: Override phone (test number)

```bash
# Set test_number = "+15551234567" on the account
# Validate any document for any partner
```
Expected: The message is sent to `+15551234567`, NOT to the partner's phone.
Verify in the log's `phone` column.

## Test Matrix

| # | Scenario | Flow | How to Test | Expected Result |
|---|---|---|---|---|
| 1 | Quotation auto-send | Quotation | Create quotation with `auto_send_quotation` on | Log entry, status sent |
| 2 | Quotation manual send | Quotation | Click "Send Quotation WA" on draft | Log entry created |
| 3 | Sale confirmation auto | Sale | Confirm sale order with `auto_send_sale_confirm` | Log entry, type `sale` |
| 4 | Invoice auto-send | Invoice | Validate invoice with `auto_send_invoice` on | Log entry, type `invoice` |
| 5 | Invoice manual send | Invoice | Click "Send Invoice WA" on posted invoice | Log entry, type `invoice` |
| 6 | Payment receipt | Payment | Register inbound payment | Log entry, type `payment` |
| 7 | Workshop start | Workshop | Click Start Service | Log entry, type `workshop_start` |
| 8 | Workshop end | Workshop | Click Complete | Log entry, type `workshop_end` |
| 9 | Workshop dispatch | Workshop | Click Dispatch | Log entry, type `workshop_dispatch` |
| 10 | Customer follow-up | Partner | Click WhatsApp Follow-up button | Log entry, type `partner` |
| 11 | Reminder due soon | Reminder | Click "Send Reminder WA" 3 days before due | Log entry, type `reminder_soon` |
| 12 | Reminder due today | Reminder | Click "Send Reminder WA" on due date | Log entry, type `reminder_today` |
| 13 | Reminder overdue | Reminder | Click "Send Reminder WA" past due | Log entry, type `reminder_overdue` |
| 14 | Missing phone | Edge | Trigger notification on partner without phone | Chatter note, log as `skipped` |
| 15 | Disabled category | Edge | Set `allow_invoice_messages = False` | Log as `skipped` |
| 16 | Disabled master switch | Edge | Set `notifications_enabled = False` | Auto skipped; manual works |
| 17 | Duplicate suppression | Edge | Send same type twice within 6h | Second log as `skipped` |
| 18 | Test number override | Edge | Set `test_number` and send | Phone field shows test number |
| 19 | Missing template | Edge | Clear template field and trigger | Log as `skipped` |
| 20 | No WhatsApp account | Edge | Delete/disable all accounts | Log as `skipped` |

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| Log shows `skipped` with no notes | Account not found or no company match | Verify `allowed_company_ids` on account |
| Log shows `error` | Template render failure or Meta rejection | Check `wa_failure_reason` field in log form view |
| Button not visible on form | User not in WhatsApp admin group | Assign `whatsapp.group_whatsapp_admin` |
| "No WhatsApp account configured" | Account not active or company mismatch | Activate account and verify company |
| Script in integration tests fails | Missing `whatsapp` enterprise module | Ensure Odoo enterprise with `whatsapp` installed |
