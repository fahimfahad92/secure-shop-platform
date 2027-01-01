# #30 last part: ArchUnit rule banning @Transactional

| | |
|---|---|
| Reference | secure-shop finding #30 (last part of the breakdown) |
| Source | `secure-shop-platform/.review/best-practice-findings/README.md` → #30 |
| Target repo | secure-shop-platform |
| Target branch | `test/archunit-no-transactional` (new, from `main`) |
| Where | see Task |
| Depends on | Part 1: `tx-order-create` (done). Part 2: every tx-* method task |
| Related | Depends on every tx-* method task; #21, #23 (ArchUnit setup) |
| Stage | part 1 closed; part 2 not started (step 7) |
| Created | 2026-11-08 |

## Task

Once every method task is done: an ArchUnit rule per service that no class or method in `..service..` or `..controller..` carries `@Transactional`. ADR-0015 (2026-11-22) has no exception, so the rule is a plain ban with no allow-list. Verify with #29's `leak-detection-threshold` and #4 off that no test holds a connection over 2 s. Then close finding #30.

Added 2026-11-28 (finding #35, from the PR #12 code review): also an ArchUnit rule that no production class outside `..repository..` calls `Order.setStatus`, unless #35 is fixed by removing the setter first. Status changes only through `OrderRepository`'s conditional updates (ADR-0016).

**Split 2026-11-29 (re-plan, Fahim):** this task lands in two parts.
- **Part 1, step 2 (now, after `tx-order-create`):** a freeze-list rule. ArchUnit bans `@Transactional` in `..service..` and `..controller..` except on the methods that still carry it, listed by name. New code in steps 3–6 can't add one, and the list may only shrink.
- **Part 2, step 7 (cleanup):** once every `tx-*` method task is done, the list is empty and the rule becomes the plain ban above. That closes #30.

## Stage log

| Stage | Date | Status | Note |
|---|---|---|---|
| — | 2026-11-08 | created | Part of the #30 breakdown, one task per method. Start with `/task-workflow tx-99-archunit-no-transactional` |
| analysis (part 1) | 2027-01-01 | approved 2027-01-01 | `analysis.md`: `@ArchTest` rules pass silently on Surefire 3.5.3, so use core `archunit` from a plain `@Test` with an exact list |
| plan (part 1) | 2027-01-01 | approved 2027-01-01 | `plan.md`: 3 poms, 4 test classes, no production code; 4 commits, one PR |
| patch (part 1) | 2027-01-01 | approved 2027-01-01 | `patch.md`: diff approved and applied; 109 + 36 + 37 tests green; `f5b3082`, `d41189b`, `03ae2dd` |
| close (part 1) | 2027-01-01 | approved 2027-01-01 | `close.md`: docs updated; #30 and #35 stay open |
