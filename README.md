# Cidervine WhatsApp Notifications

[![Odoo](https://img.shields.io/badge/Odoo-18.0-714b67?logo=odoo)](https://www.odoo.com)
[![License](https://img.shields.io/badge/license-LGPL--3-blue)](__manifest__.py)

WhatsApp notification automation for Cidervine dealership — sends template
messages for sales, workshop, invoices, payments, and customer follow-ups
through a single WhatsApp Business Account.

## Table of Contents

- [Overview](#4-overview)
- [Quick Start](#5-quick-start)
- [Architecture & Design Decisions](#6-architecture--design-decisions)
- [Complete Processing Flow](#7-complete-processing-flow)
- [API Reference](#8-api-reference)
- [Model / Audit Log](#9-model--audit-log)
- [Error Scenarios & Recovery](#10-error-scenarios--recovery)
- [Configuration](#11-configuration)
- [Sandbox Testing](#12-sandbox-testing)
- [Security](#13-security)
- [Dependencies](#14-dependencies)
- [Installation](#15-installation)
- [Performance Characteristics](#16-performance-characteristics)
- [Development & Testing](#17-development--testing)
- [Troubleshooting](#18-troubleshooting)
- [License](#19-license)

## Overview

| Capability | How it works |
|---|---|
| Quotation messages | Auto-sent on quotation creation or via manual button on `sale.order` |
| Sale confirmations | Auto-sent when `sale.order` is confirmed; manual button on confirmed orders |
| Invoice messages | Auto-sent on invoice validation; manual button on `account.move` |
| Payment reminders | Daily cron sends due-soon/due-today/overdue reminders via configurable templates |
| Payment receipts | Auto-sent on inbound payment posting; manual button on `account.payment` |
| Workshop notifications | Auto-sent on start/end/dispatch; manual buttons per workshop stage |
| Customer follow-ups | Manual button on `res.partner` form |

Messages use pre-approved WhatsApp Business templates. Every send attempt is
logged in `whatsapp.notification.log` with delivery status from Meta.

## Quick Start

1. **Install the module** — Apps > Cidervine WhatsApp Notifications > Install.
2. **Configure WhatsApp account** — WhatsApp app > Account > set templates
   and enable "Business Notification Rules" per category.
3. **Set a test number** — Enter a test phone under "Test Number Override" to
   redirect all sends during validation.
4. **Enable auto-send toggles** — Switch on per-event auto-send flags
   (e.g., "Auto-Send on Invoice Validation").
5. **Verify in the log** — Send a test invoice and check WhatsApp > Message Log
   for the status.

## Architecture & Design Decisions

### Why configuration lives on `whatsapp.account`

All credentials, template picks, and notification toggles are stored on the
existing `whatsapp.account` model rather than on `res.config.settings`. This
keeps credential management inside the WhatsApp app, supports multi-company
setups, and avoids duplicating the Meta connection configuration.

```python
account = self.env["whatsapp.account"].sudo().search(
    [("allowed_company_ids", "in", company.id), ("active", "=", True)],
    limit=1, order="id",
)
```

### Why an abstract mixin instead of a base model

The module uses `whatsapp.notification.mixin` as an abstract model that is
mixed into each business model via multiple inheritance:

```python
class SaleOrder(models.Model, WhatsappNotificationMixin):
    _inherit = "sale.order"
```

This avoids creating a separate database table and sidesteps the Odoo
"duplicate model name" error that occurs when trying to `_inherit` the same
concrete model from multiple `_inherit` lists.

### Why a 6-hour dedup window

The constant `_DEDUP_HOURS = 6` prevents the same message type from being
sent twice for the same record within a 6-hour window. This is relevant for
the overdue reminder cron, which runs daily but could overlap with manual
button clicks. Overdue reminders use a separate configurable interval
(`overdue_reminder_interval_days`) to avoid daily spam.

```python
existing = self.env["whatsapp.notification.log"].sudo().search_count([
    ("res_model", "=", record._name), ("res_id", "=", record.id),
    ("message_type", "=", message_type), ("status", "in", ["queued", "sent"]),
    ("sent_at", ">=", cutoff),
])
```

### Why a version-agnostic send method

The `_whatsapp_send_template` method probes the `whatsapp.composer` for
available field and method names, adapting to whichever API the installed
WhatsApp module exposes. If no known send method is found, available methods
are posted to the chatter for debugging.

```python
for method_name in (
    "action_send_whatsapp_template", "action_send_message",
    "action_send_whatsapp", "action_send", "send_whatsapp_message", "send_message",
):
    if hasattr(composer, method_name):
        result = getattr(composer, method_name)()
```

## Complete Processing Flow

### Invoice Payment Receipt Flow

```
Customer Payment
  │
  ├── account.payment.action_post()
  │     │
  │     ├── payment_type != "inbound"  ──►  skip (outbound only)
  │     └── payment_type == "inbound"
  │           │
  │           ├── account.notifications_enabled == False  ──►  skip
  │           ├── auto_send_payment == False               ──►  skip
  │           ├── allow_payment_messages == False          ──►  skip
  │           └── all guards pass
  │                 │
  │                 └── _whatsapp_notify("payment_template_id")
  │                       │
  │                       ├── duplicate? (6h window)      ──►  skip
  │                       ├── template missing             ──►  skip; log
  │                       ├── phone missing                ──►  skip; chatter note
  │                       └── all checks pass
  │                             │
  │                             └── _whatsapp_send_template()
  │                                   │
  │                                   └── whatsapp.composer
  │                                         │
  │                                         └── composer.send_*()
  │                                               │
  │                                               └── whatsapp.message created
  │                                                     │
  │                                                     └── Log entry (status: sent/queued/error)
  │
  └── result returned to caller
```

- `account.payment.action_post()` is called (auto or manual validate).
- The method checks `payment_type == "inbound"` — outbound payments are skipped.
- Three `whatsapp.account` guards: `notifications_enabled`, `auto_send_payment`,
  `allow_payment_messages`.
- `_whatsapp_notify` checks duplicates, resolves the template, and gets the
  recipient phone (or test number override).
- `_whatsapp_send_template` creates a `whatsapp.composer` record with the
  appropriate context and calls the version-detected send method.
- A `whatsapp.notification.log` entry is created with the final status.

### Overdue Invoice Reminder Cron Flow

```
Daily Cron (ir.cron)
  │
  └── account.move._cron_send_whatsapp_reminders()
        │
        └── Search: posted out_invoices, not paid, with due_date
              │
              ├── For each invoice:
              │     │
              │     ├── account.notifications_enabled?     ──►  skip if no
              │     ├── auto_send_reminders?                ──►  skip if no
              │     ├── allow_reminder_messages?            ──►  skip if no
              │     │
              │     └── Compare due_date with today:
              │           │
              │           ├── due_date == today + 3 days
              │           │     └── _whatsapp_notify("reminder_soon_template_id")
              │           │
              │           ├── due_date == today
              │           │     └── _whatsapp_notify("reminder_today_template_id")
              │           │
              │           └── due_date < today (overdue)
              │                 └── _whatsapp_notify("reminder_overdue_template_id",
              │                       dedup_hours=overdue_reminder_interval_days * 24)
              │
              └── (continues to next invoice)
```

The cron is configured in `data/ir_cron_data.xml` and runs daily. It calls
`model._cron_send_whatsapp_reminders()` on `account.move`. The method queries
all validated, unpaid `out_invoice` records with a due date. Each invoice is
classified as "due soon" (3 days before), "due today", or "overdue" (past
due). Overdue reminders use the account's configurable interval
(`overdue_reminder_interval_days`, default 7 days) as the dedup window to
avoid daily messages.

### Manual Send Button Flow

```
User clicks "Send Invoice WA" button
  │
  └── account.move.action_manual_send_whatsapp_invoice()
        │
        └── _whatsapp_notify(move, "invoice_template_id", move.partner_id)
              │
              └── (same guard chain as automatic flows)
                    │
                    └── Note: `is_automatic=False`, so `notifications_enabled`
                          guard is NOT checked — manual sends work even if
                          master switch is off.
```

Manual buttons bypass the `is_automatic` guard (`notifications_enabled`
check). This allows operators to send one-off messages even when automations
are disabled.

## API Reference

The module does **not** expose HTTP routes. All functionality is accessed
through Odoo model methods triggered by UI buttons, automated actions, or
scheduled cron jobs. See [Model / Audit Log](#9-model--audit-log) for the
method signatures of all notification entry points.

| Access Point | Type | Auth |
|---|---|---|
| Odoo form buttons | UI (object methods) | Odoo user session |
| Automated method overrides | Server-side (create, action_post, etc.) | System |
| `ir.cron` scheduled job | Server-side | System (root user) |

## Model / Audit Log

### `whatsapp.notification.mixin` (abstract)

| Field | Type | Purpose |
|---|---|---|
| (none — mixin provides methods only) | | |

| Key Method | Description |
|---|---|
| `_whatsapp_get_account(record)` | Resolve active `whatsapp.account` for a record's company |
| `_whatsapp_get_template(account, field_name)` | Read template M2O from account by field name |
| `_whatsapp_get_phone(partner)` | Extract `mobile` or `phone` from partner |
| `_whatsapp_get_test_number(account)` | Read test override number |
| `_whatsapp_is_category_enabled(account, template_field)` | Check the allow_* toggle for a template category |
| `_whatsapp_build_context(record, partner)` | Build template variable dict |
| `_whatsapp_send_template(record, template, partner, account)` | Create composer and invoke send method |
| `_whatsapp_is_duplicate(record, message_type, dedup_hours)` | Check dedup window in log table |
| `_whatsapp_notify(record, template_field, partner, dedup_hours, is_automatic)` | Full guard chain: account, category, duplicate, template, send, log |

### `whatsapp.account` (inherited)

| Field | Type | Purpose |
|---|---|---|
| `notifications_enabled` | Boolean | Master switch for all automated sends |
| `test_number` | Char | Overrides recipient phone (e.g., `+15551234567`) |
| `allow_quotation_messages` | Boolean | Enable quotation category |
| `allow_sale_messages` | Boolean | Enable sale confirmation category |
| `allow_invoice_messages` | Boolean | Enable invoice category |
| `allow_reminder_messages` | Boolean | Enable reminder category |
| `allow_payment_messages` | Boolean | Enable payment receipt category |
| `allow_workshop_messages` | Boolean | Enable workshop category |
| `allow_partner_messages` | Boolean | Enable customer follow-up category |
| `auto_send_quotation` | Boolean | Auto-send on quotation creation |
| `auto_send_invoice` | Boolean | Auto-send on invoice validation |
| `auto_send_reminders` | Boolean | Auto-send invoice reminders via cron |
| `auto_send_payment` | Boolean | Auto-send on payment posting |
| `auto_send_sale_confirm` | Boolean | Auto-send on sale order confirmation |
| `auto_send_workshop` | Boolean | Auto-send workshop notifications |
| `overdue_reminder_interval_days` | Integer | Min days between overdue reminders (default 7) |
| `quotation_template_id` | M2O (`whatsapp.template`) | Quotation message template |
| `sale_template_id` | M2O (`whatsapp.template`) | Sale confirmation template |
| `invoice_template_id` | M2O (`whatsapp.template`) | Invoice message template |
| `reminder_soon_template_id` | M2O (`whatsapp.template`) | "Due soon" reminder template |
| `reminder_today_template_id` | M2O (`whatsapp.template`) | "Due today" reminder template |
| `reminder_overdue_template_id` | M2O (`whatsapp.template`) | Overdue reminder template |
| `payment_template_id` | M2O (`whatsapp.template`) | Payment receipt template |
| `workshop_start_template_id` | M2O (`whatsapp.template`) | Workshop start template |
| `workshop_end_template_id` | M2O (`whatsapp.template`) | Workshop end template |
| `workshop_dispatch_template_id` | M2O (`whatsapp.template`) | Workshop dispatch template |
| `partner_template_id` | M2O (`whatsapp.template`) | Customer follow-up template |

### `whatsapp.notification.log`

| Field | Type | Purpose |
|---|---|---|
| `partner_id` | M2O (`res.partner`) | Recipient customer |
| `phone` | Char | Phone number used |
| `message_type` | Selection | One of 11 message categories |
| `template_id` | M2O (`whatsapp.template`) | Template that was sent |
| `res_model` | Char | Odoo model name of the related document |
| `res_id` | Integer | Document record ID |
| `res_name` | Char (computed) | Display name of the related document |
| `sent_at` | Datetime | When the message was sent |
| `status` | Selection | `queued`, `sent`, `skipped`, `error` |
| `wa_message_id` | M2O (`whatsapp.message`) | Related WhatsApp message |
| `wa_message_uid` | Char (related) | WhatsApp message UID |
| `wa_delivery_state` | Selection (related) | Delivery status from Meta |
| `wa_failure_reason` | Char (related) | Failure details from Meta |
| `notes` | Text | Internal notes or error details |
| `display_name` | Char (computed) | `{Partner} – {Message Type}` |

| Key Method | Description |
|---|---|
| `_log(record, message_type, template, partner, status, notes, wa_message)` | Create a log entry after a send attempt |
| `_compute_res_name` | Resolve document display name via `sudo().browse()` |
| `_compute_display_name` | Build `{Partner} – {Message Type}` label |

**Security:** Admin group (`whatsapp.group_whatsapp_admin`) has full CRUD.
All internal users (`base.group_user`) have read-only access.

### `sale.order` (inherited)

| Method | Signature | Description |
|---|---|---|
| `create` | `(vals_list)` | Auto-sends quotation if `auto_send_quotation` and `allow_quotation_messages` |
| `action_confirm` | `()` | Auto-sends sale confirmation if `auto_send_sale_confirm` and `allow_sale_messages` |
| `action_manual_send_whatsapp_quotation` | `()` | Manual button — sends quotation template |
| `action_manual_send_whatsapp_sale_confirmation` | `()` | Manual button — sends sale confirmation template |

### `account.move` (inherited)

| Method | Signature | Description |
|---|---|---|
| `action_post` | `()` | Auto-sends invoice if `auto_send_invoice` and `allow_invoice_messages` |
| `action_manual_send_whatsapp_invoice` | `()` | Manual button — sends invoice template |
| `action_manual_send_whatsapp_reminder` | `()` | Manual button — picks template based on due date |
| `_cron_send_whatsapp_reminders` | `()` | Cron — sends reminders for all eligible unpaid invoices |
| `_get_manual_reminder_template_field` | `()` | Returns template field name based on due date |

### `account.payment` (inherited)

| Method | Signature | Description |
|---|---|---|
| `action_post` | `()` | Auto-sends payment receipt for inbound payments |
| `action_manual_send_whatsapp_payment` | `()` | Manual button — sends payment receipt template |

### `workshop.order` (inherited)

| Method | Signature | Description |
|---|---|---|
| `start_service` | `()` | Auto-sends workshop start template |
| `end_service` | `()` | Auto-sends workshop end template |
| `dispatch_service` | `()` | Auto-sends workshop dispatch template |
| `action_manual_send_whatsapp_workshop_start` | `()` | Manual button |
| `action_manual_send_whatsapp_workshop_end` | `()` | Manual button |
| `action_manual_send_whatsapp_workshop_dispatch` | `()` | Manual button |

### `res.partner` (inherited)

| Method | Signature | Description |
|---|---|---|
| `action_manual_send_whatsapp_followup` | `()` | Manual button in button box — sends follow-up template |

## Error Scenarios & Recovery

| Scenario | What happens | Recovery |
|---|---|---|
| No WhatsApp account configured | Chatter note: "No WhatsApp account configured." Log entry with `skipped`. | Create/activate a WhatsApp account via WhatsApp app. |
| Master switch disabled | Automated sends are skipped with log entry `skipped`. | Enable "Enable All Automations" on the WhatsApp account. |
| Category toggle disabled | Per-category messages are skipped with chatter note. | Enable the specific `allow_*` toggle (e.g., `allow_invoice_messages`). |
| Missing template | "Missing template configuration" chatter note. Logged as `skipped`. | Assign a `whatsapp.template` to the corresponding field on account. |
| Missing phone number | "missing recipient phone" chatter note. Logged as `skipped`. | Set `mobile` or `phone` on the partner record. |
| WhatsApp module unavailable | "WhatsApp module not available" chatter note. | Check that the `whatsapp` enterprise module is installed. |
| Send method not detected | Methods dumped to chatter for debug. Logged as `error`. | Update `_whatsapp_send_template` method list for the Odoo version. |
| Template render failure | Composer returns error state; log entry shows `error` with notes. | Check template variable names match `_whatsapp_build_context` keys. |
| Duplicate within dedup window | "Duplicate message suppressed" chatter note. Logged as `skipped`. | Wait for the window to expire or adjust `_DEDUP_HOURS`. |
| Overdue reminder interval | Overdue invoice skipped if reminder was sent within interval days. | Reduce `overdue_reminder_interval_days` or send manually. |

## Configuration

### WhatsApp Account Fields

| Field | Default | Notes |
|---|---|---|
| `notifications_enabled` | `False` | Master switch for automated sends |
| `test_number` | (empty) | Full format: `+15551234567` |
| `allow_quotation_messages` | `True` | |
| `allow_sale_messages` | `True` | |
| `allow_invoice_messages` | `True` | |
| `allow_reminder_messages` | `True` | |
| `allow_payment_messages` | `True` | |
| `allow_workshop_messages` | `True` | |
| `allow_partner_messages` | `True` | |
| `auto_send_quotation` | `False` | On `sale.order.create()` |
| `auto_send_invoice` | `False` | On `account.move.action_post()` |
| `auto_send_reminders` | `False` | Via daily cron |
| `auto_send_payment` | `False` | On `account.payment.action_post()` |
| `auto_send_sale_confirm` | `False` | On `sale.order.action_confirm()` |
| `auto_send_workshop` | `False` | On workshop start/end/dispatch |
| `overdue_reminder_interval_days` | `7` | Set to 0 for daily reminders |

### System Parameters

No system parameters are defined by this module. All configuration is stored
on `whatsapp.account` records.

## Sandbox Testing

The module does **not** include a sandbox or mock server. For isolated
testing:

1. Create a dedicated test WhatsApp Business Account in the Meta Developer
   dashboard.
2. Configure it as a separate `whatsapp.account` record in Odoo.
3. Set the **Test Number Override** field to redirect all messages to a
   controlled test phone.
4. Use Meta's WhatsApp Business API test tools to preview template rendering
   before sending.

The `test_number` mechanism works as a sandbox proxy — regardless of the
recipient's phone on the partner record, all outbound messages are redirected
to the test number. This allows full end-to-end testing without contacting
real customers.

## Security

| Layer | Mechanism |
|---|---|
| Model access | `whatsapp.notification.log`: admin CRUD, all users read-only |
| Method access | All notification methods are Odoo model methods (no HTTP routes) |
| Company isolation | Account lookup is scoped to the record's `company_id` |

**Production consideration:** The `test_number` field overrides all recipient
phones. Ensure this field is cleared on the production WhatsApp account before
going live.

## Dependencies

| Module | Purpose |
|---|---|
| `sale` | Sale order and quotation models |
| `account` | Invoice and payment models |
| `mp_cidervine_workshop_2` | Cidervine workshop order model |
| `whatsapp` | Odoo WhatsApp integration (enterprise) — provides templates, composer, account |

## Installation

```
mp_whatsapp_notifications/
├── __init__.py
├── __manifest__.py
├── data/
│   └── ir_cron_data.xml
├── models/
│   ├── __init__.py
│   ├── account_move.py
│   ├── account_payment.py
│   ├── res_partner.py
│   ├── sale_order.py
│   ├── whatsapp_account.py
│   ├── whatsapp_log.py
│   ├── whatsapp_notification.py
│   └── workshop_order.py
├── security/
│   └── ir.model.access.csv
└── views/
    ├── whatsapp_account_views.xml
    ├── whatsapp_button_views.xml
    └── whatsapp_log_views.xml
```

```bash
# Install or update the module
./odoo-bin -d <database> -i mp_whatsapp_notifications --stop-after-init

# Upgrade only (module already installed)
./odoo-bin -d <database> -u mp_whatsapp_notifications --stop-after-init
```

## Performance Characteristics

| Metric | Typical Value | Notes |
|---|---|---|
| Send latency | 1-5 seconds per message | Depends on Meta API response time |
| Cron execution | < 30 seconds for 1000 unpaid invoices | Linear in number of overdue invoices |
| Log table growth | ~1 row per message sent | No automatic cleanup — expect unbounded growth |
| Dedup window check | < 10 ms per check | Indexed on `(res_model, res_id, message_type, status, sent_at)` |

**Bottleneck:** The cron runs sequentially — each invoice is processed one at
a time. For large volumes of unpaid invoices, this could take several minutes.
The cron processes all `out_invoice` records with `payment_state in
('not_paid', 'partial')`, which may include invoices that are not yet due.

## Development & Testing

```bash
# Run all tests for this module
./odoo-bin -d <database> --test-tags mp_whatsapp_notifications --stop-after-init
```

| Test file | What it covers |
|---|---|
| (not yet created) | No test files exist in the module. See [TESTING.md](TESTING.md). |

**Known limitations:**
- No automated test coverage — all testing is manual (see TESTING.md).
- Relies on the Odoo enterprise WhatsApp module; will skip silently if
  `whatsapp.composer` model is not registered.
- Version-agnostic send method detection may fail on future Odoo releases
  with entirely new composer APIs (fallback dumps method names to chatter).

## Troubleshooting

| Symptom | Likely Cause | Solution |
|---|---|---|
| No messages sent; log shows `skipped` | Master switch or category toggle disabled | Check `notifications_enabled` and the specific `allow_*` field on the WhatsApp account. |
| Messages going to wrong number | `test_number` is set on the account | Clear the test number field in production. |
| "missing recipient phone" in chatter | Partner has no `mobile` or `phone` | Add a phone number to the partner record. |
| "missing template configuration" | Template field is empty on the account | Assign a WhatsApp template to the relevant field. |
| "Duplicate message suppressed" | Same message type sent within 6 hours | Manual send is blocked — wait or adjust `_DEDUP_HOURS`. |
| Overdue reminders not sending | Interval not yet expired | Default is 7 days — check `overdue_reminder_interval_days`. |
| "No WhatsApp account configured" | No active account exists | Create an account in WhatsApp app. |
| Buttons not visible on form | User lacks WhatsApp admin group | Assign `whatsapp.group_whatsapp_admin` to the user. |

## License

LGPL-3
