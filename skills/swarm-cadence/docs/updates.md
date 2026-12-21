# Refreshes and local annotations

Apply the account rules in SKILL.md. The examples below show subcommands of
`swarm-cadence`; add the selected account flag in named mode and use
`--format json`. If authorization, account or target is unclear, resolve it
before writing. Don't repeat a clear request for confirmation.

## Refresh recent check-ins

`ingest --adapter v2` makes bounded network requests and writes raw files,
manifests and SQLite locally. It does not change the remote account. It is
not a historical backfill.

Verify the returned account, `status`, `complete` and `freshness_after.sync`.
Report inserted check-ins and whether the recent check completed, separately
from historical coverage. A complete `no_new_checkins` is success even if
the last import didn't move. `updated_partial` can exit **zero**: report the
partial result, `stop_reason` and what remains unknown. If interrupted or
blocked, inspect account-scoped `db stats` before deciding what persisted.
Don't loop, treat `next_offset_hint` as a stable cursor, or expose secrets
and raw payloads.

## Remember an interpretation

An explicit request to remember a Swarm correction authorizes that local
annotation, not a change to check-ins. For a useful but unsolicited correction,
offer to save it. Resolve the exact ID and branch from the evidence;
`annotations kinds` lists supported kinds and `annotations targets` shows
previously annotated targets, not every venue.

For a venue, use `annotations add --target-kind venue --target-id ID --body TEXT --source human`
with the person's correction as a single literal argument. Verify the returned
annotation ID, account, target kind, target ID and body. This inserts a new row.
If the outcome is uncertain, check `annotations list --target-kind venue --target-id ID`
before any retry. Don't duplicate an existing correction. Report what was
saved and distinguish the note from source evidence.
