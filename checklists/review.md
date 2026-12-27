# Review checklist

The reviewer applies these items to every PR. This file grows with `LEARNINGS.md`: a recurring type of error (≥ 3) becomes an item here. Item 12 came from a single incident, which broke `main` (#199 and #200 in `app-financas`).

1. File scope: the PR changes only the files listed in the task.
2. There is a test that would fail without the new code.
3. The task's done criterion was met.
4. The `AGENTS.md` rules were followed.
5. Data access goes through the product's authorized path.
6. Nothing sensitive in logs (personal or financial data).
7. No secret and no real data (code, fixtures, tests, messages).
8. Names and types match the task.
9. The PR has at most 400 changed lines.
10. Concurrency: whatever decides a write is read after the lock, and locks are always taken in the same order.
11. Dates: explicit time zone, no implicit clock in a rule, with a month rollover test.
12. The PR's base is up to date: if `main` changed the same directories, update the branch and review again.
