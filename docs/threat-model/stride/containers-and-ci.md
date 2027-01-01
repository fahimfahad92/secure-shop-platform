# STRIDE — Containers and CI

Legend, status values and how to update: [../README.md](../README.md). Diagram and IDs (`E…`, `F…`, `TB…`): [../system.md](../system.md). Scores and status per threat: [../risk-register.md](../risk-register.md).

Modelled on 2027-01-01, before the containers are built (step 3, `containerize-services`).

| ID | Element | STRIDE | Threat | Control today | Gap |
|---|---|---|---|---|---|
| T45 | E12 Service containers | E | Code execution in a service (e.g. through a vulnerable library) runs as root in its container, with a writable filesystem and default capabilities: tools can be installed, and a container escape starts from root | — | Images are unhardened on purpose until step 4 (#02 Phase 1 and 4, [ADR-0018](../../adr/0018-multi-stage-dockerfile-per-service.md)) |
| T46 | E13 CI and image build | T | A GitHub action or a base image is replaced under the same tag, and the new content runs in our build or ships in our image | The repository's default workflow token is read-only. Workflows use no secrets | Actions are named by tag (`@v4`), not by commit. No workflow sets its own `permissions`. Base images will be named by tag until step 4 |
| T47 | E13 Images | I | A secret ends up in an image layer (copied file, build argument, `ENV`) and stays readable to anyone who has the image, even if a later layer deletes it | No images exist yet. `docker/.env` is outside every service's build folder | No `.dockerignore` and no image scan yet (step 3) |
