# Plan — ArchUnit rule banning `@Transactional` (part 1: freeze list)

## Approach
Option A from `analysis.md`, all three recommendations approved 2027-01-01:

1. Core `archunit` 1.5.1, called from a plain JUnit `@Test`. Not `archunit-junit5`, whose rules pass silently on Surefire 3.5.3.
2. Every package except `..repository..` is checked.
3. The `Order.setStatus` rule is added now. #35 stays open for step 6a.

The tests are the whole change. No production code is touched.

## Steps

### 1. Dependency — `pom.xml` in order, product and user service
`com.tngtech.archunit:archunit:1.5.1`, `test` scope, version in an `archunit.version` property. A short comment says why it is not `archunit-junit5`.

### 2. `TransactionalBanTest` in each service's root test package
One plain unit test class, no Spring context and no Docker.

- **Imports** the service's production classes only (`DoNotIncludeTests`).
- **Collects** every class and method outside `..repository..` annotated with Spring's or `jakarta`'s `@Transactional`, directly or through a composed annotation.
- **Names** a method by class, name and parameter types, e.g. `OrderService.getById(String, Long)`.
- **Compares exactly** with `STILL_TRANSACTIONAL`. The failure message names ADR-0015 and says: don't add to the list; if you removed an annotation, delete its line.

| Test | Proves |
|---|---|
| `onlyListedMethodsAreTransactional` | No new `@Transactional`, and no stale list entry |
| `productionClassesAreScanned` | The service class is in the scan, so the check can't pass on nothing once step 7 empties the list |

Starting lists:

| Service | `STILL_TRANSACTIONAL` |
|---|---|
| Order | `OrderService.getAll(String)`, `getById(String, Long)`, `delete(String, Long)` |
| Product | `ProductService.create(CreateProductRequest)`, `getAll()`, `getById(Long)`, `update(Long, UpdateProductRequest)`, `delete(Long)` |
| User | `ProfileService.getBySub(String)`, `update(String, UpdateProfileRequest)` |

The class is repeated in three services. There is no shared module, and #13 decides that in step 7.

### 3. `OrderStatusWriteTest` in Order Service
`noProductionCodeCallsSetStatus`: no production class outside `..repository..` accesses `Order.setStatus`, with `accessTargetWhere` so that method references count too.

### 4. Prove that the tests can fail
These tests pass on today's code, so each is first shown failing:

| Check | Expected |
|---|---|
| Empty list, in each service | Fails and names exactly the 3, 5 and 2 methods above |
| Annotated overload `delete(Long)` in `OrderService` | `onlyListedMethodsAreTransactional` fails |
| Annotated method in `ProductClient` | Fails |
| Class-level annotation; `jakarta` annotation | Fails |
| One annotation removed, list unchanged | Fails |
| `order.setStatus(...)` and `order::setStatus` in `OrderService` | `noProductionCodeCallsSetStatus` fails |

Run in throwaway copies outside the repo, in parallel. Results go in `patch.md`.

### 5. Review stop
Because the tests are the change, `patch-proposed.diff` holds all of it: three `pom.xml` files and four test classes. Nothing stays applied in the repo until the diff is approved.

### 6. Verify
`./mvnw -B -ntp spotless:check verify` in the three services. **Docker must be running** (Testcontainers); it was down on 2027-01-01. The Gateway doesn't change. In the output, `TransactionalBanTest` must show `Tests run: 2` in each service, and `OrderStatusWriteTest` `Tests run: 1`.

## Migrations / config
None. CI needs no change: `verify` already runs in each service's workflow.

## Docs to update (stage 4)

| File | Change |
|---|---|
| `docs/adr/0015-*.md` (`Proposed`) | Verification: part 1 moves out of "Planned", with test names and the wider scope. Part 2 stays planned |
| `docs/adr/0016-*.md` (`Proposed`) | Verification: `OrderStatusWriteTest` |
| `docs/development.md` | Tests section: what the list is, and that it only shrinks |
| `.review/best-practice-findings/` #30 | Progress line; stays open until part 2 |
| `.review/best-practice-findings/` #35 | Note that the interim rule exists; stays open for step 6a |
| `.review/best-practice-findings/` #21, #23 | Use core `archunit` with a plain `@Test`, and why |
| `docs/roadmap.md`, `README.md` | Step 2: only the closing PR is left |
| The 10 open `tx-*` tasks for the listed methods | One line each: delete the method from `STILL_TRANSACTIONAL` |
| `task.md` | Part 1 done, part 2 open for step 7 |

No threat model change: this guards a design rule and fixes no open threat.

## Commits
Branch `test/archunit-no-transactional`, one PR:

1. `test(order): ban new @Transactional and setStatus calls (#30, #35)`
2. `test(product): ban new @Transactional (#30)`
3. `test(user): ban new @Transactional (#30)`
4. `docs: record the @Transactional freeze list (ADR-0015, #30)`, with the task files

## Risks and rollback

| Risk | Guard |
|---|---|
| Someone adds a method to the list to get a green build | The failure message and the review. The list is in the diff |
| A rename or parameter change of a listed method fails the test | Intended; the message shows both names. Update that line |
| The test stops scanning and passes on nothing | `productionClassesAreScanned` |
| ArchUnit can't read a newer class file format (Java 25, step 8) | Update the version in step 8; `productionClassesAreScanned` shows it |

**Rollback:** revert the commit for that service. Nothing at runtime is involved.

## Out of scope
- Removing any of the 10 annotations: the `tx-*` tasks, step 7
- The empty list and closing #30: part 2, step 7
- Removing `Order.setStatus`: #35, step 6a
- Ownership and dev-login rules: #21 and #23, step 4
- Changing the Surefire version: not needed with a plain `@Test`. Step 8 upgrades Boot
- Programmatic transactions (`TransactionTemplate`): none exist today
- ADR-0015 and ADR-0016 moving to `Accepted`: the step 2 closing PR
