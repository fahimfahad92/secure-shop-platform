package com.fahim.userservice;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;

import com.fahim.userservice.service.ProfileService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

/**
 * An unexpected error keeps its own status instead of looking like a permission problem. Uses a
 * real port: Spring forwards such a request to /error internally, and MockMvc skips that step.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ErrorDispatchTest extends AbstractIntegrationTest {

    @Autowired private TestRestTemplate http;

    @MockitoBean private ProfileService profileService;

    @Test
    void unexpectedErrorOnRegister_noToken_returns500() {
        given(profileService.register(any())).willThrow(new IllegalStateException("boom"));

        ResponseEntity<String> response =
                register(
                        """
                        {
                          "username": "newuser",
                          "email": "newuser@example.com",
                          "password": "correct-horse",
                          "fullName": "New User",
                          "address": "12 Example Road",
                          "phone": "0123456789"
                        }
                        """);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);
        assertThat(response.getBody()).doesNotContain("boom");
    }

    @Test
    void malformedJsonOnRegister_noToken_returns400() {
        ResponseEntity<String> response = register("{not json");

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
    }

    private ResponseEntity<String> register(String json) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        return http.postForEntity("/users/register", new HttpEntity<>(json, headers), String.class);
    }

    /** Only the internal forward is allowed; /error is not an endpoint. */
    @Test
    void directRequestToError_noToken_returns401() {
        ResponseEntity<String> response = http.getForEntity("/error", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
    }
}
