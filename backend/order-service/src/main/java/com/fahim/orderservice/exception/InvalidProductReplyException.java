package com.fahim.orderservice.exception;

/**
 * Product Service answered, but with something Order Service can't price an order from: a different
 * product, a missing or non-positive price, a missing or negative stock, or a body that isn't a
 * product at all (finding #22, T38). Treated like an outage ({@code 503}): the request may be fine,
 * the dependency's answer isn't. The message names the field, never the raw body.
 */
public class InvalidProductReplyException extends ProductServiceUnavailableException {

    public InvalidProductReplyException(Long productId, String problem) {
        super(message(productId, problem), null);
    }

    public InvalidProductReplyException(Long productId, String problem, Throwable cause) {
        super(message(productId, problem), cause);
    }

    private static String message(Long productId, String problem) {
        return "Product Service sent an invalid reply for product " + productId + ": " + problem;
    }
}
