# Cidervine WhatsApp Notifications — Integration

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Odoo Server                                  │
│                                                                     │
│  ┌──────────────┐   ┌────────────────────┐   ┌───────────────────┐ │
│  │ sale.order   │   │ account.move       │   │ account.payment   │ │
│  │              │   │                    │   │                   │ │
│  │ create() ───►│   │ action_post() ────►│   │ action_post() ──►│ │
│  │ confirm() ──►│   │ _cron_reminders()  │   │                   │ │
│  │ manual btn   │   │ manual btn         │   │ manual btn        │ │
│  └──────┬───────┘   └──────┬─────────────┘   └─────┬─────────────┘ │
│         │                  │                       │               │
│         ▼                  ▼                       ▼               │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              WhatsappNotificationMixin                      │   │
│  │                                                             │   │
│  │  _whatsapp_get_account() → whatsapp.account                 │   │
│  │  _whatsapp_is_category_enabled() → allow_* toggle           │   │
│  │  _whatsapp_is_duplicate() → log lookup (6h window)          │   │
│  │  _whatsapp_get_template() → whatsapp.template               │   │
│  │  _whatsapp_build_context() → template variable dict         │   │
│  │  _whatsapp_send_template() → whatsapp.composer              │   │
│  └──────────────────────────┬──────────────────────────────────┘   │
│                             │                                      │
│                             ▼                                      │
│  ┌──────────────────────────────────────────────────────┐          │
│  │               whatsapp.composer                       │          │
│  │  (Odoo Enterprise WhatsApp module)                    │          │
│  │                                                       │          │
│  │  create({"res_model","res_ids","phone","template"})   │          │
│  │  action_send_whatsapp_template()                      │          │
│  └──────────────────────┬───────────────────────────────┘          │
│                         │                                          │
│                         ▼                                          │
│  ┌──────────────────────────────────────────────────────┐          │
│  │  whatsapp.message                                    │          │
│  │  (Odoo Enterprise — outbound message record)          │          │
│  └──────────────────────┬───────────────────────────────┘          │
│                         │                                          │
│                         ▼                                          │
│  ┌──────────────────────────────────────────────────────┐          │
│  │  whatsapp.notification.log (this module)             │          │
│  │                                                       │          │
│  │  Stores: partner, phone, message_type, template,     │          │
│  │          res_model, res_id, status, wa_message_id,   │          │
│  │          wa_delivery_state, wa_failure_reason        │          │
│  └──────────────────────────────────────────────────────┘          │
│                                                                     │
│  ┌──────────────────────┐  ┌──────────────────────┐                 │
│  │ workshop.order       │  │ res.partner           │                 │
│  │                      │  │                       │                 │
│  │ start_service() ────►│  │ manual follow-up btn  │                 │
│  │ end_service() ──────►│  └───────────────────────┘                 │
│  │ dispatch_service() ► │                                           │
│  └──────────────────────┘                                           │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
              ┌─────────────────────────┐
              │   Meta WhatsApp Cloud   │
              │   API (outbound)        │
              │                         │
              │   POST /v18.0/messages  │
              └─────────────────────────┘
```

### Flow steps (numbered)

1. **Trigger** — A business event fires: `create()`, `action_post()`,
   `action_confirm()`, `start_service()`, or a manual button click.
2. **Guards** — `_whatsapp_notify()` checks account, category toggle,
   duplicate window, and template presence. Any failure logs a `skipped`
   entry and returns early.
3. **Composer** — `_whatsapp_send_template()` creates a `whatsapp.composer`
   record with the resolved template, phone, and render context.
4. **Send** — The composer's send method is called. The Odoo WhatsApp module
   posts the message to the Meta WhatsApp Cloud API.
5. **Log** — A `whatsapp.notification.log` record is created with the send
   outcome, linked to the `whatsapp.message` for delivery tracking.

## Data Flow

### Invoice reminder cron flow

```
┌──────────────────────┐
│  ir.cron (daily)     │
│  "WhatsApp: Send     │
│   Invoice Reminders" │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────────────────┐
│  account.move._cron_send_       │
│  whatsapp_reminders()           │
│                                 │
│  Search domain:                 │
│    move_type = 'out_invoice'    │
│    state = 'posted'             │
│    payment_state in             │
│      ('not_paid','partial')     │
│    invoice_date_due != False    │
└──────────┬─────────────────────┘
           │
           ▼ (for each invoice)
┌───────────────────────────────────────────────┐
│  Evaluate due_date vs today                    │
│                                                │
│  due_date == today + 3  ──► reminder_soon     │
│  due_date == today      ──► reminder_today    │
│  due_date < today       ──► reminder_overdue  │
│                           (with dedup window:  │
│                            interval_days * 24) │
└──────────┬────────────────────────────────────┘
           │
           ▼
┌──────────────────────┐
│  _whatsapp_notify()  │
│  (guard chain)       │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  whatsapp.composer   │
│  → Meta API          │
└──────────────────────┘
           │
           ▼
┌──────────────────────┐
│  notification.log    │
│  (status: sent/error)│
└──────────────────────┘
```

### Manual send flow (example: invoice)

```
┌──────────────────────┐
│  User clicks         │
│  "Send Invoice WA"   │
│  button              │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────────────────────┐
│  account.move.                       │
│  action_manual_send_whatsapp_invoice │
│                                      │
│  For each move:                      │
│    _whatsapp_notify(                 │
│      move,                           │
│      "invoice_template_id",          │
│      move.partner_id,                │
│      is_automatic=False)             │
└──────────┬───────────────────────────┘
           │
           ▼ (within _whatsapp_notify)
┌───────────────────────────────────────────────┐
│  Step 1: _whatsapp_get_account(move)           │
│    → search whatsapp.account by company_id    │
│    → return account or False                  │
├───────────────────────────────────────────────┤
│  Step 2: Guard — is_automatic=False            │
│    → SKIP notifications_enabled check          │
│    → (manual buttons always proceed)          │
├───────────────────────────────────────────────┤
│  Step 3: _whatsapp_is_category_enabled()       │
│    → check allow_invoice_messages on account   │
│    → skip if disabled                         │
├───────────────────────────────────────────────┤
│  Step 4: _whatsapp_is_duplicate()              │
│    → search log for same res_model+res_id+    │
│      message_type within 6h                   │
│    → skip if found                            │
├───────────────────────────────────────────────┤
│  Step 5: _whatsapp_get_template()              │
│    → read account.invoice_template_id          │
│    → skip if empty                            │
├───────────────────────────────────────────────┤
│  Step 6: _whatsapp_get_phone(partner)          │
│    → partner.mobile or partner.phone           │
│    → override with account.test_number if set  │
│    → skip if empty                            │
├───────────────────────────────────────────────┤
│  Step 7: _whatsapp_build_context(record,       │
│           partner)                             │
│    → build variable dict for template          │
│    → includes partner_name, invoice_name,      │
│      amount_total, due_date, portal_url, etc. │
├───────────────────────────────────────────────┤
│  Step 8: _whatsapp_send_template()             │
│    → create whatsapp.composer                  │
│    → call version-detected send method         │
│    → return whatsapp.message set              │
├───────────────────────────────────────────────┤
│  Step 9: Log outcome                           │
│    → whatsapp.notification.log._log()          │
│    → status: sent/queued/error                │
└───────────────────────────────────────────────┘
```

### Template variable resolution

```
_whatsapp_build_context(record, partner)
  │
  ├── partner_name   ← partner.name
  ├── company_name   ← record.company_id.name
  ├── sale_name      ← record.name (generic)
  ├── invoice_name   ← record.name (generic)
  ├── amount_total   ← record.amount_total or record.amount
  ├── currency_name  ← record.currency_id.name
  ├── due_date       ← record.invoice_date_due
  ├── amount_residual← record.amount_residual
  ├── portal_url     ← record.get_portal_url() (if available)
  ├── pdf_url        ← /web/content/{model}/{id}?download=1
  │
  ├── (if sale.order)  sale_user ← record.user_id.name
  └── (if account.move) invoice_user ← record.invoice_user_id.name
```

## Model Blueprints

### `whatsapp.notification.mixin` (abstract)

| Field | Type | Description |
|---|---|---|
| (No stored fields — provides 9 methods) | | |

**Relationships:** Mixed into `sale.order`, `account.move`,
`account.payment`, `workshop.order`, `res.partner`.

**Key constants:**
- `_DEDUP_HOURS = 6` — global deduplication window
- `_WHATSAPP_CATEGORY_BY_TEMPLATE_FIELD` — maps template field names to
  their allow_* toggle field names

### `whatsapp.account` (inherited)

**Purpose:** Stores all notification configuration per WhatsApp account.

**Relationships:**
- 11 M2O fields to `whatsapp.template` (message templates)
- Inherited fields from `whatsapp.account`: `allowed_company_ids`,
  `active`, API credentials

### `whatsapp.notification.log`

**Purpose:** Audit trail for every send attempt.

| Field | Type | Description |
|---|---|---|
| `partner_id` | M2O `res.partner` | Recipient (indexed, ondelete set null) |
| `phone` | Char | Actual phone used (may be test override) |
| `message_type` | Selection (11) | Categorizes the notification |
| `template_id` | M2O `whatsapp.template` | Template that was rendered |
| `res_model` | Char | Odoo model of related document |
| `res_id` | Integer | ID of related document |
| `res_name` | Char (computed) | Document display name |
| `sent_at` | Datetime | When the send was attempted (indexed) |
| `status` | Selection | `queued`, `sent`, `skipped`, `error` |
| `wa_message_id` | M2O `whatsapp.message` | Reference to Odoo WhatsApp message |
| `wa_message_uid` | Char (related) | Meta message UID |
| `wa_delivery_state` | Selection (related) | Delivery status from Meta |
| `wa_failure_reason` | Char (related) | Error details from Meta |
| `notes` | Text | Free-text notes |
| `display_name` | Char (computed) | `{Partner} – {Message Type}` |

**Relationships:**
- `partner_id` → `res.partner`
- `template_id` → `whatsapp.template`
- `wa_message_id` → `whatsapp.message`
- Generic reference: `res_model` + `res_id` (any Odoo model)

**Security:**
- `whatsapp.group_whatsapp_admin`: full CRUD
- `base.group_user`: read only

## API Contract

The module does **not** define any HTTP endpoints. All interaction is through
Odoo model methods.

### Entry point summary

| Method | Trigger | Auth | Parameters | Returns |
|---|---|---|---|---|
| `_whatsapp_notify()` | Internal | System | `record`, `template_field`, `partner`, `dedup_hours`, `is_automatic` | `bool` |
| `_whatsapp_send_template()` | Internal | System | `record`, `template`, `partner`, `account` | `whatsapp.message` recordset or `False` |
| `action_manual_send_whatsapp_*()` | UI button | User session | (none — uses `self`) | `bool` |
| `_cron_send_whatsapp_reminders()` | `ir.cron` | Root user | (none) | `None` |

### `_whatsapp_notify` request context (model-level)

```python
# Example: Notify a sale order
order._whatsapp_notify(
    record=order,
    template_field="quotation_template_id",
    partner=order.partner_id,
    is_automatic=True,
)
```

### `_whatsapp_build_context` return value

```json
{
  "partner_name": "Ahmed Al Mansouri",
  "company_name": "Cidervine Motors",
  "sale_name": "SO00123",
  "invoice_name": "INV00123",
  "amount_total": 15000.0,
  "currency_name": "AED",
  "due_date": "2026-07-30",
  "amount_residual": 15000.0,
  "portal_url": "https://your-odoo-instance.com/my/invoices/123",
  "pdf_url": "/web/content/account.move/123?download=1",
  "sale_user": "Sales Rep Name"
}
```

### WhatsApp composer creation (internal)

```python
composer = self.env["whatsapp.composer"].with_context(
    active_model=record._name,
    active_ids=record.ids,
).create({
    "res_model": record._name,
    "res_ids": repr(record.ids),
    "phone": "+971501234567",
    "wa_template_id": template.id,
    "partner_id": partner.id,
    "template_params": render_ctx,
})
```

### Error states (log status values)

| Status | Meaning |
|---|---|
| `queued` | Message sent to Meta, awaiting delivery |
| `sent` | Message delivered or confirmed sent |
| `skipped` | Guard condition prevented send (account, category, duplicate, template, phone) |
| `error` | Send method returned False or composer returned error state |

## Security & Network Considerations

- **No HTTP endpoints** — the module exposes no inbound routes.
  All interaction is through Odoo model methods behind the Odoo
  authentication layer.
- **Outbound only** — the module sends messages to Meta WhatsApp Cloud API
  via the Odoo WhatsApp enterprise module. No webhooks are consumed.
- **Company isolation** — `_whatsapp_get_account()` scopes account lookup to
  the record's `company_id`, preventing cross-company message leakage.
- **Admin-gated logs** — `whatsapp.notification.log` requires
  `whatsapp.group_whatsapp_admin` for write access.
- **Test number safety** — `test_number` overrides all outbound phones.
  Must be cleared for production.
- **No secrets stored** — WhatsApp API credentials are managed by the Odoo
  WhatsApp enterprise module, not by this module.
- **Dedup prevents spam** — the 6-hour dedup window and configurable overdue
  interval prevent duplicate or excessive messages.
- **Chatter audit** — every skip or error posts a message to the record's
  chatter, providing an in-UI audit trail without opening the log view.

## Fault Tolerance & Edge Cases

### Retries

The module does **not** implement retry logic. If `_whatsapp_send_template()`
returns `False`, the message is logged as `error` and the operator must retry
manually via the UI button.

### Duplicate prevention

The `_whatsapp_is_duplicate()` method checks the log table for existing
entries of the same `message_type` on the same record within the dedup window.
Two mechanisms control this:

```python
# Global: 6-hour window for ALL message types
_DEDUP_HOURS = 6

# Per-account: overdue reminders use interval_days * 24 hours
dedup_hours = account.overdue_reminder_interval_days * 24
```

### Missing dependencies

If the `whatsapp.composer` model is not registered (WhatsApp enterprise module
not installed), `_whatsapp_send_template()` returns `False` and a chatter note
is posted. All guard checks still pass and log entries are created.

### Partial payments

The overdue reminder cron queries `payment_state in ('not_paid', 'partial')`.
Partially paid invoices continue to receive reminders until fully paid. The
manual reminder button checks `payment_state not in ('not_paid', 'partial')`
for visibility but the cron handles both states.

### Idempotency

Sending a message via the Meta API is not idempotent on Meta's side. The
module's idempotency is limited to the dedup window — within 6 hours, the
same message type on the same record is blocked. After the window expires,
a manual button click sends again.

### Edge case: multiple accounts

`_whatsapp_get_account()` returns the **first** active account matching the
record's company, ordered by ID. If multiple accounts exist for the same
company, only the lowest-ID account is used. This is a known simplification.

### Edge case: record deletion

If the document referenced by `res_model` + `res_id` in the log is deleted,
`_compute_res_name` handles the `Exception` gracefully and stores
`"{model},{id}"` as a fallback display name.

### Edge case: outbound payments

`account.payment.action_post()` explicitly filters `payment_type == "inbound"`.
Supplier payments (outbound) never trigger notifications.
