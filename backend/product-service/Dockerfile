# Plain on purpose: runs as root on a full JRE image until step 4 hardens it (ADR-0018).
FROM eclipse-temurin:21-jdk AS build
WORKDIR /build
COPY .mvn .mvn
COPY mvnw pom.xml ./
COPY src src
# The four services share one Maven download cache, which also survives a pom.xml change.
# Tests run in CI, not here: they need Docker themselves.
RUN --mount=type=cache,id=secure-shop-m2,target=/root/.m2 ./mvnw -B -ntp -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /build/target/*.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
