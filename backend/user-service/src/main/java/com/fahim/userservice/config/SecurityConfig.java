package com.fahim.userservice.config;

import jakarta.servlet.DispatcherType;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    /**
     * Fails closed: every endpoint is listed here, and anything else is refused. A new endpoint
     * answers 403 until it gets a rule (ADR-0003).
     */
    @Bean
    public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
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
                                        // Registration must be open: the caller has no account yet,
                                        // so there is no token it could present. The Gateway is
                                        // where this endpoint gets rate limited later.
                                        .requestMatchers(HttpMethod.POST, "/users/register")
                                        .permitAll()
                                        .requestMatchers(HttpMethod.GET, "/users/me")
                                        .authenticated()
                                        .requestMatchers(HttpMethod.PUT, "/users/me")
                                        .authenticated()
                                        .requestMatchers(HttpMethod.DELETE, "/users/me")
                                        .authenticated()
                                        .anyRequest()
                                        .denyAll())
                .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}));
        return http.build();
    }
}
