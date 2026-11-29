package com.fahim.orderservice.model;

public enum OrderStatus {
    PENDING,
    CONFIRMED,
    CANCELLED,
    /**
     * The order's product was removed from the catalog after the order was placed (ADR-0016).
     * System-owned and terminal (ADR-0015): no request sets it, and nothing changes the order
     * afterwards. The reason is in {@code failureReason}.
     */
    REJECTED
}
