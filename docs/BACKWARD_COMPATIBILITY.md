# Backward Compatibility Policy

This policy sets the bar for changes that can affect automation, stored state, or downstream integrations.

## CLI

- Existing commands remain supported for at least one minor release after deprecation.
- New commands should be additive whenever possible.
- Breaking command or flag changes require a README update and release-note callout.

## Config

- Environment variables and config keys are additive by default.
- Renamed config keys require a compatibility shim or explicit migration note.

## Sync State

- Sync state changes must increment the schema version.
- Load-time migrations must preserve existing imports and note IDs.
- Encrypted-state envelopes must remain readable across supported releases when the same key is supplied.

## Destination Contracts

- Strata response parsers should remain tolerant of additive response fields and envelope variants.

## Release Expectations

- Any intentional break in CLI behavior, config handling, state schema, or destination parsing must be documented before release.
- Changes that require user action should be called out in both the README and the release checklist.
