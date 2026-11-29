package com.fahim.orderservice;

import java.time.Instant;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

/**
 * Replaces the application's {@code Clock} with a {@link MutableClock} for the test classes that
 * import it. A different bean name plus {@code @Primary}, so no bean-definition override is needed.
 */
@TestConfiguration
public class TestClockConfig {

    public static final Instant START = Instant.parse("2026-11-29T10:00:00Z");

    @Bean
    @Primary
    public MutableClock testClock() {
        return new MutableClock(START);
    }
}
