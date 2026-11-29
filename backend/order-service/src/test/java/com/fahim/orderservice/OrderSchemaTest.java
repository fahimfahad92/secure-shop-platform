package com.fahim.orderservice;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * The constraints the Flyway migrations put on {@code orders}, checked with plain SQL so no
 * application code can mask them: a placed order always has a positive catalog price (ADR-0005,
 * finding #22), and {@code status} accepts only the values ADR-0015 and ADR-0016 define.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class OrderSchemaTest extends AbstractIntegrationTest {

    private static final String SUB = "44444444-4444-4444-4444-444444444444";

    @Autowired private JdbcTemplate jdbcTemplate;

    @AfterEach
    void cleanUp() {
        jdbcTemplate.update("DELETE FROM order_schema.orders WHERE user_sub = ?", SUB);
    }

    private int insert(String status, String unitPrice, String totalPrice, String failureReason) {
        return jdbcTemplate.update(
                "INSERT INTO order_schema.orders (user_sub, product_id, quantity, unit_price,"
                        + " total_price, status, created_at, updated_at, status_changed_at,"
                        + " failure_reason) VALUES (?, 1, 1, ?, ?, ?, now(), now(), now(), ?)",
                SUB,
                new BigDecimal(unitPrice),
                new BigDecimal(totalPrice),
                status,
                failureReason);
    }

    @Test
    void insert_zeroOrNegativePrice_violatesCheck() {
        assertThatThrownBy(() -> insert("PENDING", "0.00", "0.00", null))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThatThrownBy(() -> insert("PENDING", "-1.00", "-1.00", null))
                .isInstanceOf(DataIntegrityViolationException.class);
        assertThatThrownBy(() -> insert("PENDING", "9.99", "0.00", null))
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    void insert_rejectedWithReason_isAllowed() {
        assertThat(
                        insert(
                                "REJECTED",
                                "9.99",
                                "9.99",
                                "PRODUCT_REMOVED: Product 1 is no longer available"))
                .isEqualTo(1);
    }

    @Test
    void insert_unknownStatus_violatesCheck() {
        assertThatThrownBy(() -> insert("CREATING", "9.99", "9.99", null))
                .isInstanceOf(DataIntegrityViolationException.class);
    }
}
