# Secrets And Keychain

TotalRecall supports three secret-loading modes:

1. Environment variables for ephemeral shells and CI
2. A local `.totalrecall.local` file for developer-managed installs
3. Optional macOS Keychain lookup for long-lived workstation setups

## Recommended Order

1. Prefer `TOTALRECALL_USE_KEYCHAIN=1` on macOS workstations.
2. Fall back to environment variables in CI or short-lived shells.
3. Use `.totalrecall.local` only when it remains git-ignored and permission-restricted.

## Minimum Safe Local Setup

```bash
cp .totalrecall.local.example .totalrecall.local
chmod 600 .totalrecall.local
```

## Supported Keychain Entries

- `totalrecall.fathom_api_key`
- `totalrecall.strata_api_token`
- `totalrecall.state_encryption_key`

You can override the service names and accounts with:

- `TOTALRECALL_KEYCHAIN_COMMAND`
- `TOTALRECALL_FATHOM_KEYCHAIN_SERVICE`
- `TOTALRECALL_FATHOM_KEYCHAIN_ACCOUNT`
- `TOTALRECALL_STRATA_KEYCHAIN_SERVICE`
- `TOTALRECALL_STRATA_KEYCHAIN_ACCOUNT`
- `TOTALRECALL_STATE_ENCRYPTION_KEYCHAIN_SERVICE`
- `TOTALRECALL_STATE_ENCRYPTION_KEYCHAIN_ACCOUNT`

## Example

```bash
security add-generic-password -U -s totalrecall.fathom_api_key -a "$USER" -w 'your-fathom-key'
security add-generic-password -U -s totalrecall.strata_api_token -a "$USER" -w 'your-strata-token'
security add-generic-password -U -s totalrecall.state_encryption_key -a "$USER" -w '32-byte-or-longer-secret'
```

```ini
TOTALRECALL_USE_KEYCHAIN=1
TOTALRECALL_STATE_ENCRYPT=1
TOTALRECALL_AUDIT_LOG_PATH=~/Library/Logs/totalrecall/audit.jsonl
```

## Validation

Run one of the following after changing secret handling:

```bash
./scripts/totalrecall config validate
./scripts/totalrecall doctor --output json
```

Both commands verify:

- secret resolution
- config-file permissions
- encrypted-state readiness
- audit-log path writability
- destination reachability

Structured output masks secret values where appropriate, but that masking is only a display safeguard — it is not a guarantee of perfect secrecy in every possible context.
