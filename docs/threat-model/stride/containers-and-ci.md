# STRIDE — Containers and CI

Legend, status values and how to update: [../README.md](../README.md). Diagram and IDs (`E…`, `F…`, `TB…`): [../system.md](../system.md). Scores and status per threat: [../risk-register.md](../risk-register.md).

| ID | Element | STRIDE | Threat | Control today | Gap |
|---|---|---|---|---|---|
| T45 | E12 Service containers | E | Code execution in a service (e.g. through a vulnerable library) runs as root in its container, with a writable filesystem and default capabilities: tools can be installed, and a container escape starts from root | — | Images are unhardened on purpose until step 4 (#02 Phase 1 and 4, [ADR-0018](../../adr/0018-multi-stage-dockerfile-per-service.md)) |
| T46 | E13 CI and image build | T | A GitHub action or a base image is replaced under the same tag, and the new content runs in our build or ships in our image | Actions are pinned to a commit. Every workflow sets `permissions: contents: read`. Workflows use no secrets. Images are not pushed anywhere | Base images are named by tag until step 4. Pinned actions need updates (`dependency-scan`) |
| T47 | E13 Images | I | A secret ends up in an image layer (copied file, build argument, `ENV`) and stays readable to anyone who has the image, even if a later layer deletes it | A `.dockerignore` per service lets in only `.mvn`, `mvnw`, `pom.xml` and `src`. No secret is a build argument or `ENV` line; secrets arrive when the container starts. `docker/.env` is outside every build folder | A secret inside `src` would still get in. Secret scan and image scan follow (`secret-scanning`, `image-scan`) |
