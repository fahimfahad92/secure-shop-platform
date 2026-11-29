package com.fahim.orderservice;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.BDDMockito.given;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fahim.orderservice.client.ProductClient;
import com.fahim.orderservice.client.ProductSnapshot;
import com.fahim.orderservice.repository.OrderRepository;
import java.math.BigDecimal;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * T18 / finding #2: placing an order must not hold a DB connection while Product Service answers.
 * With a pool of one, a create that held its connection through the Product call would leave none
 * for anyone else, and a parallel {@code GET /orders} would time out with {@code 503}.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@TestPropertySource(
        properties = {
            "spring.datasource.hikari.maximum-pool-size=1",
            "spring.datasource.hikari.minimum-idle=1",
            "spring.datasource.hikari.connection-timeout=250"
        })
class CreateOrderConnectionTest extends AbstractIntegrationTest {

    private static final String OWNER = "33333333-3333-3333-3333-333333333333";

    @Autowired private MockMvc mockMvc;

    @Autowired private OrderRepository orderRepository;

    @MockitoBean private ProductClient productClient;

    private static MockHttpServletRequestBuilder as(MockHttpServletRequestBuilder builder) {
        return builder.with(
                jwt().jwt(token -> token.subject(OWNER))
                        .authorities(
                                new SimpleGrantedAuthority("SCOPE_orders:read"),
                                new SimpleGrantedAuthority("SCOPE_orders:write"),
                                new SimpleGrantedAuthority("ROLE_user")));
    }

    @Test
    void getOrders_whileCreateWaitsOnProduct_isServed() throws Exception {
        orderRepository.deleteAll();
        CountDownLatch inProductCall = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        given(productClient.fetchProduct(anyLong()))
                .willAnswer(
                        invocation -> {
                            inProductCall.countDown();
                            release.await(10, TimeUnit.SECONDS);
                            return new ProductSnapshot(1L, "Keyboard", new BigDecimal("9.99"), 50);
                        });

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<MvcResult> create =
                    executor.submit(
                            () ->
                                    mockMvc.perform(
                                                    as(post("/orders"))
                                                            .contentType(MediaType.APPLICATION_JSON)
                                                            .content(
                                                                    "{\"productId\":1,\"quantity\":2}"))
                                            .andReturn());
            assertThat(inProductCall.await(5, TimeUnit.SECONDS)).isTrue();

            // The create is inside the Product call. No row exists yet (Option B), and the only
            // connection must be free.
            mockMvc.perform(as(get("/orders")))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.length()").value(0));

            release.countDown();
            assertThat(create.get(10, TimeUnit.SECONDS).getResponse().getStatus()).isEqualTo(201);
            mockMvc.perform(as(get("/orders")))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.length()").value(1))
                    .andExpect(jsonPath("$[0].status").value("PENDING"));
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
