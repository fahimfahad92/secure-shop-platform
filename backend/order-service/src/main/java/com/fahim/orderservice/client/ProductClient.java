package com.fahim.orderservice.client;

import com.fahim.orderservice.exception.InvalidProductReplyException;
import com.fahim.orderservice.exception.ProductNotFoundException;
import com.fahim.orderservice.exception.ProductServiceUnavailableException;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/**
 * Calls Product Service over plain HTTP with no credentials — v1 treats the internal network as
 * trusted. This is the flagged retrofit point for project-ideas #03 (service-to-service security).
 *
 * <p>The reply is checked here, where it is read, so every caller gets the same checks (finding
 * #22, T38): the product is the one asked for, its price is present and positive, its stock is
 * present and not negative. Any failure to get such a reply is a {@link
 * ProductServiceUnavailableException}; only a {@code 404} is a {@link ProductNotFoundException}.
 */
@Component
public class ProductClient {

    private final RestClient restClient;

    public ProductClient(RestClient productRestClient) {
        this.restClient = productRestClient;
    }

    public ProductSnapshot fetchProduct(Long productId) {
        ProductSnapshot reply;
        try {
            reply =
                    restClient
                            .get()
                            .uri("/products/{id}", productId)
                            .retrieve()
                            .onStatus(
                                    HttpStatusCode::isError,
                                    (request, response) -> {
                                        if (response.getStatusCode().value()
                                                == HttpStatus.NOT_FOUND.value()) {
                                            throw new ProductNotFoundException(productId);
                                        }
                                        throw new ProductServiceUnavailableException(
                                                productId, response.getStatusCode().value());
                                    })
                            .body(ProductSnapshot.class);
        } catch (ResourceAccessException ex) {
            throw new ProductServiceUnavailableException(productId, ex);
        } catch (RestClientException ex) {
            // Any other client failure: the body is not JSON, or not a product.
            throw new InvalidProductReplyException(productId, "unreadable body", ex);
        }
        return validate(productId, reply);
    }

    private static ProductSnapshot validate(Long productId, ProductSnapshot reply) {
        if (reply == null) {
            throw new InvalidProductReplyException(productId, "empty body");
        }
        if (!productId.equals(reply.id())) {
            throw new InvalidProductReplyException(
                    productId, "id " + reply.id() + " does not match the requested product");
        }
        if (reply.price() == null || reply.price().signum() <= 0) {
            throw new InvalidProductReplyException(productId, "price missing or not positive");
        }
        if (reply.stock() == null || reply.stock() < 0) {
            throw new InvalidProductReplyException(productId, "stock missing or negative");
        }
        return reply;
    }
}
