<!-- fabrica: vX.Y.Z -->
# Autonomy level of this product

Current level: 0

## History

| Date | From | To | Reason |
|---|---|---|---|

## Agreements in a row

Agreements in a row: 0

Counts the PRs in a row where the owner agreed with the reviewer. It resets on every disagreement. At 10, the owner may decide to move up to level 2. A production regression from an auto-approved PR moves down one level, with a line in the history.

`.fabrica/policy.toml` (template in the factory's `templates/policy.toml`) is the part the machine reads: level, delegated owner (FR12) and the checks that prove G1–G4. It changes together with this file, by decision of the owner. With `delegated_owner = true`, a PR merged by delegation where the coordinator followed the reviewer adds 1 to `Agreements in a row`; if the owner disagrees in the audit (1 in 5 PRs), the counter goes back to 0 and delegation is turned off.
