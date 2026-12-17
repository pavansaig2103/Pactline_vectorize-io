# Hindsight integration

PACTLINE uses official `hindsight-client==1.3.2`.

## Bank ID

For each client:

`pactline_<sha256(tenant_id + ':' + client_id)[:24]>`

The frontend never supplies or sees credentials. The application never accepts a caller-provided bank ID.

## Operations

- `ensure_bank`: `get_bank_config`; `create_bank` only if not found.
- `retain`: `retain(bank_id, content, timestamp, document_id, context)`.
- `recall`: `recall(bank_id, query, max_tokens=4096, budget="mid", include_source_facts=True)`.
- `reflect`: `reflect(bank_id, query, budget="low", include_facts=True)`.

## Transparency

Memory operation rows store operation type, bank ID, status, originating interaction, evidence or conclusion, timestamps and errors. Failed operations remain visible and are never displayed as success.
