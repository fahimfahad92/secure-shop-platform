package com.fahim.productservice;

import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideOutsideOfPackage;
import static org.assertj.core.api.Assertions.assertThat;

import com.fahim.productservice.service.ProductService;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.domain.JavaMethod;
import com.tngtech.archunit.core.domain.properties.CanBeAnnotated;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

/**
 * No new {@code @Transactional} outside the repositories (ADR-0015). The methods that still carry
 * it are listed below, and the list may only shrink: finding #30 removes them one by one.
 */
class TransactionalBanTest {

    private static final Set<String> STILL_TRANSACTIONAL =
            Set.of(
                    "ProductService.create(CreateProductRequest)",
                    "ProductService.getAll()",
                    "ProductService.getById(Long)",
                    "ProductService.update(Long, UpdateProductRequest)",
                    "ProductService.delete(Long)");

    private static final Set<String> TRANSACTIONAL_ANNOTATIONS =
            Set.of(
                    "org.springframework.transaction.annotation.Transactional",
                    "jakarta.transaction.Transactional");

    private static final JavaClasses CHECKED_CLASSES =
            new ClassFileImporter()
                    .withImportOption(new ImportOption.DoNotIncludeTests())
                    .importPackagesOf(ProductServiceApplication.class)
                    .that(resideOutsideOfPackage("..repository.."));

    @Test
    void onlyListedMethodsAreTransactional() {
        Set<String> found = new TreeSet<>();
        for (JavaClass type : CHECKED_CLASSES) {
            if (isTransactional(type)) {
                found.add(type.getSimpleName());
            }
            for (JavaMethod method : type.getMethods()) {
                if (isTransactional(method)) {
                    found.add(describe(method));
                }
            }
        }

        assertThat(found)
                .as(
                        "ADR-0015 bans @Transactional outside the repositories. Don't add to"
                                + " STILL_TRANSACTIONAL. If you removed an annotation, delete its line")
                .containsExactlyInAnyOrderElementsOf(STILL_TRANSACTIONAL);
    }

    /** Without this, a scan that finds no classes would pass once the list is empty. */
    @Test
    void productionClassesAreScanned() {
        assertThat(CHECKED_CLASSES.contain(ProductService.class)).isTrue();
    }

    private static boolean isTransactional(CanBeAnnotated element) {
        return TRANSACTIONAL_ANNOTATIONS.stream()
                .anyMatch(
                        name -> element.isAnnotatedWith(name) || element.isMetaAnnotatedWith(name));
    }

    private static String describe(JavaMethod method) {
        String parameters =
                method.getRawParameterTypes().stream()
                        .map(JavaClass::getSimpleName)
                        .collect(Collectors.joining(", "));
        return method.getOwner().getSimpleName() + "." + method.getName() + "(" + parameters + ")";
    }
}
