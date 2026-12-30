package com.fahim.productservice;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import com.fahim.productservice.service.ProductService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

/**
 * An unexpected error keeps its own status instead of looking like a permission problem. Uses a
 * real port: Spring forwards such a request to /error internally, and MockMvc skips that step.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ErrorDispatchTest extends AbstractIntegrationTest {

    @Autowired private TestRestTemplate http;

    @MockitoBean private ProductService productService;

    @Test
    void unexpectedErrorOnPublicRead_noToken_returns500() {
        given(productService.getAll()).willThrow(new IllegalStateException("boom"));

        ResponseEntity<String> response = http.getForEntity("/products", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
        assertThat(response.getBody()).doesNotContain("boom");
    }

    /** Only the internal forward is allowed; /error is not an endpoint. */
    @Test
    void directRequestToError_noToken_returns401() {
        ResponseEntity<String> response = http.getForEntity("/error", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
    }
}
