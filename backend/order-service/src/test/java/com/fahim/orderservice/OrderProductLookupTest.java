package com.fahim.orderservice;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fahim.orderservice.client.ProductClient;
import com.fahim.orderservice.client.ProductSnapshot;
import com.fahim.orderservice.exception.InvalidProductReplyException;
import com.fahim.orderservice.exception.ProductNotFoundException;
import com.fahim.orderservice.exception.ProductServiceUnavailableException;
import com.fahim.orderservice.repository.OrderRepository;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** How each outcome of the internal Order to Product call surfaces to the API caller. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class OrderProductLookupTest extends AbstractIntegrationTest {

    @Autowired private MockMvc mockMvc;

    @MockitoBean private ProductClient productClient;

    @Autowired private OrderRepository orderRepository;

    private MockHttpServletRequestBuilder createOrder(String json) {
        return post("/orders")
                .with(
                        jwt().authorities(
                                        new SimpleGrantedAuthority("SCOPE_orders:write"),
                                        new SimpleGrantedAuthority("ROLE_user")))
                .contentType(MediaType.APPLICATION_JSON)
                .content(json);
    }

    @Test
    void createOrder_pricesFromProductService() throws Exception {
        given(productClient.fetchProduct(anyLong()))
                .willReturn(new ProductSnapshot(1L, "Keyboard", new BigDecimal("99.99"), 50));

        mockMvc.perform(createOrder("{\"productId\":1,\"quantity\":2}"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.unitPrice").value(99.99))
                .andExpect(jsonPath("$.totalPrice").value(199.98));
    }

    @Test
    void createOrder_clientSuppliedPrice_returns400AndCreatesNothing() throws Exception {
        // ADR-0005: the price comes from the catalog. A price field in the request isn't
        // silently ignored, it's refused (unknown fields fail, ADR-0016).
        given(productClient.fetchProduct(anyLong()))
                .willReturn(new ProductSnapshot(1L, "Keyboard", new BigDecimal("99.99"), 50));

        mockMvc.perform(createOrder("{\"productId\":1,\"quantity\":2,\"unitPrice\":0.01}"))
                .andExpect(status().isBadRequest());
        verify(productClient, never()).fetchProduct(anyLong());
    }

    // A failed create writes nothing (ADR-0015, order create): the row count is compared before
    // and after, because other test classes share this database.

    @Test
    void createOrder_unknownProduct_returns400AndWritesNothing() throws Exception {
        willThrow(new ProductNotFoundException(404L)).given(productClient).fetchProduct(anyLong());
        long before = orderRepository.count();

        mockMvc.perform(createOrder("{\"productId\":404,\"quantity\":1}"))
                .andExpect(status().isBadRequest());
        assertThat(orderRepository.count()).isEqualTo(before);
    }

    @Test
    void createOrder_quantityAboveStock_returns409AndWritesNothing() throws Exception {
        given(productClient.fetchProduct(anyLong()))
                .willReturn(new ProductSnapshot(1L, "Keyboard", new BigDecimal("99.99"), 3));
        long before = orderRepository.count();

        mockMvc.perform(createOrder("{\"productId\":1,\"quantity\":4}"))
                .andExpect(status().isConflict());
        assertThat(orderRepository.count()).isEqualTo(before);
    }

    @Test
    void createOrder_productServiceUnreachable_returns503AndWritesNothing() throws Exception {
        willThrow(new ProductServiceUnavailableException(1L, new RuntimeException("timed out")))
                .given(productClient)
                .fetchProduct(anyLong());
        long before = orderRepository.count();

        mockMvc.perform(createOrder("{\"productId\":1,\"quantity\":1}"))
                .andExpect(status().isServiceUnavailable());
        assertThat(orderRepository.count()).isEqualTo(before);
    }

    @Test
    void createOrder_invalidProductReply_returns503AndWritesNothing() throws Exception {
        willThrow(new InvalidProductReplyException(1L, "price missing or not positive"))
                .given(productClient)
                .fetchProduct(anyLong());
        long before = orderRepository.count();

        mockMvc.perform(createOrder("{\"productId\":1,\"quantity\":1}"))
                .andExpect(status().isServiceUnavailable());
        assertThat(orderRepository.count()).isEqualTo(before);
    }
}
