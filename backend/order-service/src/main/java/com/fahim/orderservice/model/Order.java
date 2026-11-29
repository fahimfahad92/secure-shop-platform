package com.fahim.orderservice.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    /** Keycloak {@code sub} of the user who placed the order. Set once, never reassigned. */
    @Column(name = "user_sub", nullable = false, updatable = false)
    private String userSub;

    @Column(nullable = false)
    private Long productId;

    @Column(nullable = false)
    private Integer quantity;

    @Column(nullable = false)
    private BigDecimal unitPrice;

    @Column(nullable = false)
    private BigDecimal totalPrice;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant updatedAt;

    /**
     * When {@link #status} last changed (ADR-0015). Status transitions are conditional updates in
     * {@code OrderRepository}, which set this column themselves; bulk updates skip entity
     * callbacks.
     */
    @Column(nullable = false)
    private Instant statusChangedAt;

    /**
     * Why the order was {@link OrderStatus#REJECTED}, as {@code CODE: message} (e.g. {@code
     * PRODUCT_REMOVED: Product 7 is no longer available}). {@code null} for every other status. Set
     * only by {@code OrderRepository.reject}.
     */
    @Column(length = 500)
    private String failureReason;

    /**
     * A placed order: priced from the catalog (ADR-0005) and {@code PENDING}. It is created only
     * after Product Service has answered and the stock check passed, so every row is priced
     * (ADR-0015, order create). All three timestamps come from the caller's {@code Clock}.
     */
    public static Order place(
            String userSub, Long productId, int quantity, BigDecimal unitPrice, Instant now) {
        Order order = new Order();
        order.userSub = userSub;
        order.productId = productId;
        order.quantity = quantity;
        order.unitPrice = unitPrice;
        order.totalPrice = unitPrice.multiply(BigDecimal.valueOf(quantity));
        order.status = OrderStatus.PENDING;
        order.createdAt = now;
        order.updatedAt = now;
        order.statusChangedAt = now;
        return order;
    }

    @PreUpdate
    void onUpdate() {
        this.updatedAt = Instant.now();
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getUserSub() {
        return userSub;
    }

    public void setUserSub(String userSub) {
        this.userSub = userSub;
    }

    public Long getProductId() {
        return productId;
    }

    public void setProductId(Long productId) {
        this.productId = productId;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }

    public BigDecimal getTotalPrice() {
        return totalPrice;
    }

    public void setTotalPrice(BigDecimal totalPrice) {
        this.totalPrice = totalPrice;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public Instant getStatusChangedAt() {
        return statusChangedAt;
    }

    public String getFailureReason() {
        return failureReason;
    }
}
