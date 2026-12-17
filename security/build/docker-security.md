# Docker Security Baseline

Production containers SHOULD:

- run as non-root
- use a minimal base image
- pin dependencies
- avoid privileged mode
- avoid host networking unless explicitly required
- use read-only filesystem where possible
- drop unnecessary Linux capabilities
- use explicit health checks
- avoid embedding secrets
- separate build and runtime stages
- generate SBOM/provenance metadata

Docker configuration is considered incomplete until the actual service
Dockerfiles and compose/deployment files have been validated.
