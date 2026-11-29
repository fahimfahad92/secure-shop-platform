package com.fahim.orderservice.exception;

/**
 * The order's product has been removed from the catalog since the order was placed, so the order
 * has been rejected (ADR-0016). A 409, not the 400 of an unknown product on create: the request is
 * well-formed, the order's state is what prevents it.
 */
public class ProductNoLongerAvailableException extends RuntimeException {

    public ProductNoLongerAvailableException(Long productId, Long orderId) {
        super(
                "Product "
                        + productId
                        + " is no longer available; order "
                        + orderId
                        + " has been rejected");
    }
}
