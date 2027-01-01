# Patch — ArchUnit rule banning `@Transactional` (part 1: freeze list)

**State 2027-01-01:** applied, all suites green, committed.

## What changed

| File | Change |
|---|---|
| `backend/{order,product,user}-service/pom.xml` | `archunit` 1.5.1, test scope, with a comment on why it is not `archunit-junit5` |
| `backend/{order,product,user}-service/.../TransactionalBanTest.java` | New: exact list of the methods still annotated, and a check that classes are scanned |
| `backend/order-service/.../OrderStatusWriteTest.java` | New: no production code outside `..repository..` uses `Order.setStatus` |

## Tests

**Each test shown failing**, run 2027-01-01 in throwaway copies:

| Deliberate change | Result |
|---|---|
| None (all three services) | Pass: 2 tests each, plus 1 in Order |
| Empty list in Order, Product, User | Fails, naming exactly the 3, 5 and 2 methods |
| Annotated overload `OrderService.delete(Long)` | Fails |
| Annotated method in `ProductClient` | Fails |
| Class-level annotation on `OrderService` | Fails |
| `jakarta.transaction.Transactional` | Fails |
| Composed annotation that carries `@Transactional` | Fails |
| `getAll` annotation removed, list unchanged | Fails |
| `order.setStatus(...)` in `OrderService` | `OrderStatusWriteTest` fails |
| `order::setStatus` in `OrderService` | `OrderStatusWriteTest` fails |

**Full suites** after applying, `./mvnw -B -ntp spotless:check verify`, 2027-01-01:

| Service | Tests | Failures | New tests in the run |
|---|---|---|---|
| Order | 109 | 0 | `TransactionalBanTest` 2, `OrderStatusWriteTest` 1 |
| Product | 36 | 0 | `TransactionalBanTest` 2 |
| User | 37 | 0 | `TransactionalBanTest` 2 |

No Hikari leak warning in any run, so no test held a connection over 2 s.

## Proposed patch review
Approved 2027-01-01, no changes asked for. The applied files are identical to the reviewed diff.

## Deviations from the plan
None. The composed-annotation check was added to the planned list.

## Commits
- `f5b3082` — test(order): ban new @Transactional and setStatus calls (#30, #35)
- `d41189b` — test(product): ban new @Transactional (#30)
- `03ae2dd` — test(user): ban new @Transactional (#30)
