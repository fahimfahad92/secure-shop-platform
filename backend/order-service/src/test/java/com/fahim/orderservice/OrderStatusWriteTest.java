package com.fahim.orderservice;

import static com.tngtech.archunit.core.domain.JavaAccess.Predicates.target;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.type;
import static com.tngtech.archunit.core.domain.properties.HasName.Predicates.name;
import static com.tngtech.archunit.core.domain.properties.HasOwner.Predicates.With.owner;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.fahim.orderservice.model.Order;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;

/**
 * Order status changes only through the conditional updates in {@code OrderRepository} (ADR-0016).
 * The setter exists for tests; this rule goes away with it (finding #35).
 */
class OrderStatusWriteTest {

    /**
     * {@code accessTargetWhere} also catches {@code order::setStatus}; {@code callMethod} doesn't.
     */
    @Test
    void noProductionCodeCallsSetStatus() {
        noClasses()
                .that()
                .resideOutsideOfPackage("..repository..")
                .should()
                .accessTargetWhere(target(name("setStatus")).and(target(owner(type(Order.class)))))
                .because("order status changes only through OrderRepository (ADR-0016)")
                .check(
                        new ClassFileImporter()
                                .withImportOption(new ImportOption.DoNotIncludeTests())
                                .importPackagesOf(OrderServiceApplication.class));
    }
}
