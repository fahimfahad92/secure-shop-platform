# Analysis — ArchUnit rule banning `@Transactional` (part 1: freeze list)

## Summary
Ten service methods still carry `@Transactional`, and nothing stops an eleventh: ADR-0015 is enforced by review only. Part 1 adds a test per service that fails on any new one.

The findings (#21, #23) suggest the `archunit-junit5` library with `@ArchTest`. **On this project that would be a guard that never fails:** Surefire 3.5.3, the version Spring Boot 3.5.5 manages, reports `Tests run: 0` for those rules and the build passes on a real violation.

**Recommendation:** Option A: the core `archunit` library called from a plain JUnit `@Test`, with the remaining methods listed by full signature in the test and compared exactly.

## Current behaviour

| Service | Methods with `@Transactional` | Count |
|---|---|---|
| Order (`OrderService.java:90,95,185`) | `getAll`, `getById` (both `readOnly`), `delete` | 3 |
| Product (`ProductService.java:21,31,36,41,51`) | `create`, `getAll`, `getById` (both reads `readOnly`), `update`, `delete` | 5 |
| User (`ProfileService.java:76,83`) | `getBySub` (`readOnly`), `update` | 2 |

- No class-level annotation, none in a controller, no `jakarta.transaction.Transactional`, no `TransactionTemplate`.
- `OrderRepository.java:37,54,70,89` has four. They are allowed: each is the repository call's own transaction (ADR-0015).
- `ProfileService.register` and `delete` are already without it. Their open tasks (`tx-profile-register`, `tx-profile-delete`) are about recording failures, so they are not on the list.
- The Gateway has no database and needs no rule.
- `Order.setStatus` (`Order.java:142`) has no production caller; only `OrderServiceTest.java:73` uses it.
- ArchUnit is in no `pom.xml` yet.

## Reproduction
Run 2027-01-01 in throwaway copies of the services, with ArchUnit 1.5.1. Nothing in the repo was changed. Docker was down, so the existing integration suites were not run.

Each row is a deliberate violation in Order Service, except the baseline.

| Case | Exact list by method name | ArchUnit's own freeze store |
|---|---|---|
| Baseline (also run for the list in Product and User) | passes | passes |
| New annotated method in the service | fails | fails |
| Annotated overload `delete(Long)` of a listed method | **passes, missed** | fails |
| Class-level annotation | fails | not checked |
| `jakarta.transaction.Transactional` | fails | not checked |
| Annotated method in `..client..` | **passes** with the ADR's package scope; fails when every package except `..repository..` is checked | not checked |
| Annotation removed, list not updated | fails: the list must shrink | passes, and the store file is rewritten |
| Annotation put back after that | passes (the list still has it) | fails |

`Order.setStatus` rule:

| Case | `callMethod` | `accessTargetWhere` |
|---|---|---|
| `order.setStatus(...)` in the service | fails | fails |
| `order::setStatus` (method reference) | **passes, missed** | fails |

**The silent pass:** the same `setStatus` violation, written as an `@ArchTest` rule:

| Surefire | Result |
|---|---|
| 3.5.3 (managed by Boot 3.5.5) | **`Tests run: 0`, `BUILD SUCCESS`** |
| 3.2.5, 3.5.2, 3.5.4, 3.5.5 | `BUILD FAILURE`, violation reported |

With 3.5.3, changing ArchUnit to 1.4.2 or JUnit to 5.14.4 did not help. As a plain `@Test`, the rule fails correctly on 3.5.3.

## Root cause
- **The missing guard:** the ban was meant to come after the last method task, but those moved to step 7 on 2026-11-29. Steps 3–6 would add code with no check.
- **The silent pass:** a defect in how Surefire 3.5.3 handles ArchUnit's own test engine. The version comparison shows this; the Surefire source was not read.

## Blast radius
- **Production code:** none. One test-scoped dependency in three `pom.xml` files and one test class per service.
- **Build time:** about half a second per service.
- **Later work:** #21 (step 4) and #23 (step 4) name `archunit-junit5`. Built that way, both would be silent too.
- **Method tasks in step 7:** each also deletes its line from the list.

**Security check of ArchUnit 1.5.1: CLEAN** (no red flags found, not proven safe). Official `TNG/ArchUnit` project, created 2017, release matches Maven Central, SHA-1 checksums match, no GitHub advisories, no install scripts, test scope only. Its only declared dependency is `slf4j-api`. Not checked: the PGP signature and the class files themselves.

## Options

| Option | Pros | Cons |
|---|---|---|
| **A. Core `archunit`, plain `@Test`, exact list in the test** | Can't be skipped silently. The list is visible in review. A stale entry fails, so it only shrinks. Step 7 empties the list and the rule is the plain ban | A few lines of our own code per service, repeated three times (no shared module, #13) |
| B. ArchUnit's `FreezingArchRule`, from a plain `@Test` | Built in, no list to write | The list is a generated file under a random name. Tests rewrite it, and in CI that change is lost, so a removed annotation can come back if nobody commits the file |
| C. `archunit-junit5` with `@ArchTest`, plus Surefire 3.5.4 or later | The usual ArchUnit style, as #21 and #23 suggest | The guard depends on a version override. If that is dropped, it goes silent with a green build |
| D. `grep` step in CI, like the cross-schema check | No dependency | Doesn't run locally. Matches comments, and there is one in `ProfileService.java:34`. Can't tell a listed method from a new one |
| E. Do nothing until step 7 | No work | Steps 3–6 add code with no guard. Step 5 is the likeliest place for a new transaction |

## Recommendation
**Option A**, with three details the runs showed are needed:
1. Match the full signature, so an overload of a listed method is caught.
2. Check every package except `..repository..`, not only `..service..` and `..controller..`.
3. Cover both the Spring and the `jakarta` annotation, on classes and on methods.

It doesn't catch programmatic transactions (`TransactionTemplate`). None exist today.

Option C becomes reasonable after step 8, if the new Boot version manages a fixed Surefire.

## Decisions for the user
1. **Option A** rather than `archunit-junit5`? Recommended: yes.
2. **Scope:** every package except `..repository..`, wider than ADR-0015's wording? Recommended: yes. ADR-0015 is still `Proposed`, so its Verification line can be updated.
3. **`Order.setStatus` rule (#35) now?** Recommended: yes, one small test in Order Service using `accessTargetWhere`. #35 itself stays open for step 6a, where removing the setter also removes this rule.

## ADR needed?
No new one. ADR-0015 already decides the ban and names this rule. Its Verification section gets the test names, and ADR-0016's gets the `setStatus` test.
