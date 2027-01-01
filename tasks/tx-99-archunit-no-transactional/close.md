# Close — ArchUnit rule banning `@Transactional` (part 1: freeze list)

## Review
Read through the three commits by hand. The `java-scoped-code-review` skill that this stage normally uses is not installed on this machine, so it was not run. Nothing to fix. Two limits accepted:

| Limit | Why accepted |
|---|---|
| The list uses simple class names, so a second class with the same name in another package, with the same method signature, would count as listed | Two service classes with one name is unlikely and visible in review |
| `TransactionTemplate` is not caught | None exists. ADR-0015's Verification says so |

## Manual check
Not run: the change is tests only, so there is no runtime behaviour to see. The tests were shown failing on eight deliberate violations and on empty lists (`patch.md`).

## Docs updated

| File | Change |
|---|---|
| `docs/adr/0015-*.md`, `docs/adr/0016-*.md` | Verification names the new tests; 0015's migration path marks part 1 done |
| `docs/development.md` | New "Architecture tests" section: the list only shrinks, and why rules are plain `@Test` methods |
| `.review/best-practice-findings/` #30, #35 | Progress; both stay open |
| `.review/best-practice-findings/` #21, #23 | Core `archunit` instead of `archunit-junit5` |
| `docs/roadmap.md`, `README.md` | Step 2: only the closing PR is left |
| The 10 `tx-*` tasks of the listed methods | Delete the method's line from the list |

No threat model change: no threat was fixed.

## Source closed
Not closed, by design. #30 stays open until part 2 in step 7. #35 stays open until step 6a.

## Follow-ups

| Work | Tracked in |
|---|---|
| Empty the list, then the plain ban | This task, part 2 (step 7), and roadmap step 7 |
| Remove `Order.setStatus` and `OrderStatusWriteTest` | #35 (step 6a) |
| Ownership and dev-login rules with core `archunit` | #21, #23 (step 4) |
