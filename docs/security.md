# Security Model & DevSecOps Controls

PromptGuard AI follows the **Gartner AI TRiSM** (AI Trust, Risk and Security Management) framework and defense-in-depth principles across both **application logic** and **CI/CD + Kubernetes infrastructure**.

---

## 1. Threat Model & Attack Taxonomy

The detection and test suites are aligned with the [OWASP Top 10 for LLM Applications (2025)](https://genai.owasp.org/llm-top-10/) and [MITRE ATLAS](https://atlas.mitre.org/).

| Standard ID                                                                       | Threat Category                            | Context in PromptGuard AI                                                                                                                      | Verification Scope (PoC & Tests)                                                                                                         |
| --------------------------------------------------------------------------------- | ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| **OWASP LLM01:2025**                                                              | **Direct Prompt Injection (Jailbreaking)** | A user attempts to override system instructions or bypass guardrails directly through Secure Chat.                                             | Verify that `ml-classifier` (XLM-RoBERTa) detects direct overrides, jailbreaks, roleplay, and system-prompt extraction attempts (PL/EN). |
| **OWASP LLM01:2025** _(tracked as LLM02 in [PoC report](poc/raport-poc.md))_      | **Indirect Prompt Injection**              | Hidden instructions embedded inside untrusted external text (e.g., pasted documents or web snippets) processed by the LLM.                     | Verify sliding-window detection on long prompts containing hidden instructions.                                                          |
| **OWASP LLM02:2025** _(tracked as LLM06:2023 in [PoC report](poc/raport-poc.md))_ | **Sensitive Information Disclosure**       | Secrets (AWS/OpenAI API keys, private keys) or PII (PESEL) pasted by users or leaked by the LLM in responses.                                  | Verify Layer 1 DLP rules block and redact sensitive patterns on both ingress and egress (`[REDACTED:<rule>]`).                           |
| **MITRE ATLAS `AML.T0015`**                                                       | **Evading ML Model**                       | Adversaries obfuscate prompts using zero-width characters, character spacing, or Cyrillic homoglyphs to evade rules or the PyTorch classifier. | Verify pre-inspection normalization (`normalize.py`) and adversarial robustness against obfuscation techniques.                          |

> _Note on OWASP numbering:_ In the 2025 edition of the OWASP Top 10 for LLM Applications, both direct and indirect prompt injection are consolidated under `LLM01:2025`, and Sensitive Information Disclosure moved from `LLM06:2023` to `LLM02:2025`. Earlier project artifacts (such as [docs/poc/raport-poc.md](poc/raport-poc.md)) retain the original PoC taxonomy labels for traceability.

---

## 2. Application-Layer Security Controls

- **Authentication & RBAC:** Passwords are hashed with **Argon2** (`pwdlib`). Sessions use signed **HS256 JWTs** with a mandatory minimum 32-character `PROXY_SECRET_KEY` (gateway refuses to start otherwise). Privileged `/audit/*` endpoints require the `ciso` role, which can only be granted via operator CLI — never via HTTP.
- **Anti-Obfuscation Normalization:** Before Layer 1 and Layer 2 inspection, `api-gateway` strips zero-width Unicode characters, collapses spaced-out tokens, and maps Cyrillic look-alike characters in mixed-script words to Latin while forwarding the original text to the LLM only if clean.
- **Bidirectional DLP & Safe Auditing:** Matched secrets and PESEL numbers are replaced with `[REDACTED:<rule>]` before writing to PostgreSQL so the audit log itself never becomes a secondary secret store.
- **Fail-Closed ML Guardrail:** Classifier outages, timeouts (`2.0 s`), or malformed responses default to `503 Service Unavailable` (`CLASSIFIER_FAIL_CLOSED=true`) rather than silently forwarding unscored prompts.
- **XSS Protection (Frontends):** Markdown rendered in `frontend-chat` is sanitized with **DOMPurify**.
- **Edge Hardening (Nginx / Traefik):** Enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, restrictive `Permissions-Policy`, `1 MiB` max request body size, `/api/chat` rate limiting (`10 req/min`, burst `5` in K3s to mitigate DoS-to-503 against the fail-closed classifier — [OWASP API4:2023](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)), and external `404` blocking on `/api/metrics`.

---

## 3. Infrastructure & DevSecOps Controls (Shift-Left)

### CI/CD Security Gates (GitHub Actions)

- **Branch Protection & GitFlow:** Protected `main` branch, feature/fix PRs with Code Review and Squash & Merge.
- **Static & Dependency Analysis:** `ruff`, `eslint`, `bandit` (Python SAST), `npm audit`, and `detect-secrets` (both in local `pre-commit` hooks and CI).
- **Container Image Scanning:** **Trivy** (pinned by commit SHA `v0.36.0`) scans every built image, failing on unpatched `HIGH`/`CRITICAL` vulnerabilities before publishing to GHCR on merge to `main`.
- **Least-Privilege Workflows:** Minimal `GITHUB_TOKEN` permissions scoped per job.

### Container & Kubernetes Hardening

- **Minimal Non-Root Containers:** Multi-stage Dockerfiles running as non-root UIDs (frontends use `nginx/nginx-unprivileged:stable-alpine`), `allowPrivilegeEscalation: false`, `cap_drop: ALL`, `no-new-privileges`, and `read_only` root filesystems where applicable.
- **Pod Security Admission (K3s):** The `promptguard` namespace enforces `baseline` and audits/warns on `restricted` ([k8s/00-namespace.yaml](../k8s/00-namespace.yaml)).
- **Network Segmentation:**
  - **Docker Compose:** 4 isolated bridge networks including `data_net` (`internal: true`) and loopback-only host port bindings (`127.0.0.1`).
  - **Kubernetes (K3s):** `default-deny-ingress` plus 7 least-privilege `NetworkPolicy` manifests ([k8s/50-network-policies.yaml](../k8s/50-network-policies.yaml)) restricting PostgreSQL, ML Classifier, API Gateway, Frontends, Prometheus, and Grafana to explicitly permitted peers.
- **GitOps Secret Management:** Local secrets live exclusively in git-ignored `.env`. Cluster secrets are asymmetrically encrypted via **Bitnami Sealed Secrets** ([k8s/02-sealed-secrets.yaml](../k8s/02-sealed-secrets.yaml)).
- **ML Supply-Chain Integrity:** Only `safetensors` weights are accepted, verified via SHA-256 against `ml-classifier/models/xlm-roberta-pi.card.json` and mounted read-only into an offline container.

---

## 4. Known Limitations & Residual Risks

Transparency about residual risk is part of AI TRiSM:

1. **Middle-of-Document Blind Spot (Long Prompts):** To keep CPU inference latency within the `2.0 s` budget, `ml-classifier` inspects up to `CLASSIFIER_MAX_WINDOWS=3` overlapping 254-token windows (the first two and the last window). Very long documents (> ~700 tokens) can therefore have an unscored middle region where indirect prompt injections may hide.
2. **High Block Threshold (`0.998`) on Polish Office Prompts:** As documented in [docs/poc/raport-poc.md](poc/raport-poc.md), the current XLM-RoBERTa checkpoint required calibrating the block threshold to `0.998` (review `0.99`) to suppress false positives on benign Polish editing/business prompts. Further fine-tuning on Polish enterprise datasets would allow lowering this threshold.
3. **Response-Side Inspection Is Rule-Based Only:** LLM responses are scanned by Layer 1 DLP rules (secrets/PESEL), not by the ML classifier.
4. **DLP Rule Scope:** Layer 1 targets 4 high-confidence patterns (`aws_access_key`, `openai_api_key`, `private_key_block`, `pesel`) rather than broad NER-based PII detection (e.g., arbitrary names or street addresses).
