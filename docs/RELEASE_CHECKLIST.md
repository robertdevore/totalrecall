# Release Checklist

1. Run `scripts/quality_gate.sh` on a clean worktree.
2. Confirm `README.md` and `ENTERPRISE_ROADMAP.md` reflect shipped behavior and any honest partials.
3. Regenerate `CHANGELOG_DRAFT.md` with `python3 scripts/generate_changelog.py`.
4. Review `docs/COMPATIBILITY_MATRIX.md` for runtime or API-version changes.
5. Review `docs/BACKWARD_COMPATIBILITY.md` for any migration or deprecation notes.
6. Confirm `totalrecall config validate`, `totalrecall doctor`, and `scripts/totalrecall --help` behave correctly.
7. Review `artifacts/coverage/python-harness-coverage.json` and soak/chaos outputs if thresholds changed.
8. Create the release tag and run the `release` workflow to publish source artifacts, checksums, and provenance attestations.
