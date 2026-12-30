package com.fahim.orderservice.config;

import static org.springframework.security.authorization.AuthorityAuthorizationManager.hasAuthority;
import static org.springframework.security.authorization.AuthorityAuthorizationManager.hasRole;
import static org.springframework.security.authorization.AuthorizationManagers.allOf;

import jakarta.servlet.DispatcherType;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.RequestAuthorizationContext;

@Configuration
public class SecurityConfig {

    /**
     * Realm role every registered user holds. The scope says what the app may do; this says who.
     */
    private static final String USER_ROLE = "user";

    /** Digits only: a plain {@code {id}} would also match a new {@code /orders/all}. */
    private static final String ORDER_BY_ID = "/orders/{id:\\d+}";

    /**
     * Fails closed: every endpoint is listed here, and anything else is refused. A new endpoint
     * answers 403 until it gets a rule (ADR-0003).
     */
    @Bean
    public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        AuthorizationManager<RequestAuthorizationContext> canRead =
                allOf(hasAuthority("SCOPE_orders:read"), hasRole(USER_ROLE));
        AuthorizationManager<RequestAuthorizationContext> canWrite =
                allOf(hasAuthority("SCOPE_orders:write"), hasRole(USER_ROLE));

        http.csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(
                        session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(
                        authorize ->
                                authorize
                                        // Spring forwards errors to /error internally. Without
                                        // this, a 500 would reach the caller as 401 or 403.
                                        .dispatcherTypeMatchers(DispatcherType.ERROR)
                                        .permitAll()
                                        .requestMatchers(HttpMethod.GET, "/orders", ORDER_BY_ID)
                                        .access(canRead)
                                        .requestMatchers(HttpMethod.POST, "/orders")
                                        .access(canWrite)
                                        .requestMatchers(HttpMethod.PUT, ORDER_BY_ID)
                                        .access(canWrite)
                                        .requestMatchers(HttpMethod.DELETE, ORDER_BY_ID)
                                        .access(canWrite)
                                        .requestMatchers(
                                                HttpMethod.POST,
                                                ORDER_BY_ID + "/confirm",
                                                ORDER_BY_ID + "/cancel")
                                        .access(canWrite)
                                        .anyRequest()
                                        .denyAll())
                .oauth2ResourceServer(
                        oauth2 ->
                                oauth2.jwt(
                                        jwt ->
                                                jwt.jwtAuthenticationConverter(
                                                        jwtAuthenticationConverter())));
        return http.build();
    }

    private JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(new KeycloakRealmRoleConverter());
        return converter;
    }
}
