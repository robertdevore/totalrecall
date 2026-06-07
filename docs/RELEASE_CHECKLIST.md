# Release Checklist

Use this checklist before tagging a release or presenting the repo as ready to ship.

## Validation

1. Run the quality gate on a clean worktree.

```bash
scripts/quality_gate.sh
```

2. Confirm the core CLI entry points behave as expected.

```bash
./scripts/totalrecall --help
./scripts/totalrecall config validate
./scripts/totalrecall doctor --output json
```

This checklist helps confirm shipping readiness; it does not certify perfection or external-service readiness.

## Documentation

3. Confirm `README.md` reflects shipped behavior and current setup guidance.
4. Confirm `ENTERPRISE_ROADMAP.md` matches the actual implementation status.
5. Review `docs/COMPATIBILITY_MATRIX.md` for runtime, API, or destination contract changes.
6. Review `docs/BACKWARD_COMPATIBILITY.md` for migration or deprecation notes.

## Release Artifacts

7. Regenerate the changelog draft.

```bash
python3 scripts/generate_changelog.py > CHANGELOG_DRAFT.md
```

8. Review coverage and performance artifacts if thresholds or harnesses changed.
9. Create the release tag and run the `release` workflow to publish source artifacts, checksums, and provenance attestations.
