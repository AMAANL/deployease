# DeployEase — Security Design

*(To be expanded in Weeks 7–9 and 19.)*

Planned layers (from [BRIEF.md](./BRIEF.md) section 5):
1. Isolation ladder (L1 hardened container → L2 gVisor → L3 microVM on Linux with `/dev/kvm`).
2. Sandboxed builds (no Docker socket, no host mounts, no registry creds).
3. Network isolation & SSRF/metadata blocking (`169.254.169.254`).
4. Supply chain scans (Trivy, Syft SBOM, gitleaks, cosign).
5. Secrets encryption & log redaction.
6. Abuse controls & audit log.
7. Plain-language Security Score (A–F).
8. Hostile-app benchmark suite (`benchmarks/hostile/`).
