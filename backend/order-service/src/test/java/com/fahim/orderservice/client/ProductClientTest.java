package com.fahim.orderservice.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import com.fahim.orderservice.exception.InvalidProductReplyException;
import com.fahim.orderservice.exception.ProductNotFoundException;
import com.fahim.orderservice.exception.ProductServiceUnavailableException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

/**
 * Finding #22 / T38: Order Service prices an order from Product Service's reply, so the reply is
 * checked where it is read. Every caller ({@code create}, {@code update}, {@code confirm}) gets the
 * same checks. The client is built directly: {@code ProductClientConfig} sets its own request
 * factory, which would replace the mock server's.
 */
class ProductClientTest {

    private static final String URL = "http://product-service/products/7";

    private MockRestServiceServer server;

    private ProductClient client;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder().baseUrl("http://product-service");
        server = MockRestServiceServer.bindTo(builder).build();
        client = new ProductClient(builder.build());
    }

    private void reply(String json) {
        server.expect(requestTo(URL)).andRespond(withSuccess(json, MediaType.APPLICATION_JSON));
    }

    private void assertInvalidReply(String problem) {
        assertThatThrownBy(() -> client.fetchProduct(7L))
                .isInstanceOf(InvalidProductReplyException.class)
                .isInstanceOf(ProductServiceUnavailableException.class)
                .hasMessageContaining("product 7")
                .hasMessageContaining(problem);
    }

    @Test
    void fetch_validReply_returnsSnapshot() {
        reply("{\"id\":7,\"name\":\"Keyboard\",\"price\":9.99,\"stock\":0,\"extra\":true}");

        ProductSnapshot product = client.fetchProduct(7L);

        assertThat(product.id()).isEqualTo(7L);
        assertThat(product.price()).isEqualByComparingTo("9.99");
        assertThat(product.stock()).isZero();
    }

    @Test
    void fetch_404_throwsProductNotFound() {
        server.expect(requestTo(URL)).andRespond(withStatus(HttpStatus.NOT_FOUND));

        assertThatThrownBy(() -> client.fetchProduct(7L))
                .isInstanceOf(ProductNotFoundException.class);
    }

    @Test
    void fetch_500_throwsUnavailable() {
        server.expect(requestTo(URL)).andRespond(withServerError());

        assertThatThrownBy(() -> client.fetchProduct(7L))
                .isInstanceOf(ProductServiceUnavailableException.class)
                .isNotInstanceOf(InvalidProductReplyException.class);
    }

    @Test
    void fetch_idMismatch_throwsInvalidReply() {
        reply("{\"id\":8,\"name\":\"Mouse\",\"price\":9.99,\"stock\":5}");

        assertInvalidReply("id");
    }

    @Test
    void fetch_priceMissing_throwsInvalidReply() {
        reply("{\"id\":7,\"name\":\"Keyboard\",\"stock\":5}");

        assertInvalidReply("price");
    }

    @Test
    void fetch_priceZero_throwsInvalidReply() {
        reply("{\"id\":7,\"name\":\"Keyboard\",\"price\":0,\"stock\":5}");

        assertInvalidReply("price");
    }

    @Test
    void fetch_priceNegative_throwsInvalidReply() {
        reply("{\"id\":7,\"name\":\"Keyboard\",\"price\":-1.00,\"stock\":5}");

        assertInvalidReply("price");
    }

    @Test
    void fetch_stockMissing_throwsInvalidReply() {
        reply("{\"id\":7,\"name\":\"Keyboard\",\"price\":9.99}");

        assertInvalidReply("stock");
    }

    @Test
    void fetch_stockNegative_throwsInvalidReply() {
        reply("{\"id\":7,\"name\":\"Keyboard\",\"price\":9.99,\"stock\":-1}");

        assertInvalidReply("stock");
    }

    @Test
    void fetch_malformedBody_throwsInvalidReply() {
        reply("{\"id\":7,\"price\":");

        assertInvalidReply("unreadable");
    }
}
