# Kubernetes (K3s) Deployment Runbook

Production-oriented single-node **K3s** deployment of **PromptGuard AI** using **Kustomize** and **Bitnami Sealed Secrets** (GitOps). All commands below assume you run them from the repository root.

---

## 1. Target Environment & Resource Budget

Verified on a **Debian Linux Server VM (KVM)** with no GUI:

- **CPU:** `4 vCPU` with KVM `host-passthrough` (exposes AVX2/FMA instructions required for fast CPU inference in PyTorch / XLM-RoBERTa)
- **RAM:** `6 GiB` (measured steady-state usage of the entire node including K3s, Traefik, Sealed Secrets, and all 8 PromptGuard pods: **~2.7 GiB / 45%**)
- **Disk:** `30 GiB` thin-provisioned `qcow2` (leaves headroom below Kubelet's 85% `DiskPressure` threshold)
- **Swap:** disabled (`swapoff -a`) for deterministic container memory limits

---

## 2. Manifest Layout (`k8s/`)

| File                           | Purpose                                                                                                                                                     |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `k8s/kustomization.yaml`       | Entrypoint for `kubectl apply -k k8s/` + `configMapGenerator` for Grafana dashboard and alerts                                                              |
| `k8s/00-namespace.yaml`        | `promptguard` namespace with Pod Security Admission (`enforce: baseline`, `warn`/`audit: restricted`)                                                       |
| `k8s/01-configmap.yaml`        | Non-secret runtime configuration (DB host, ML thresholds, `CLASSIFIER_FAIL_CLOSED=true`, LLM endpoint/model)                                                |
| `k8s/02-sealed-secrets.yaml`   | Encrypted Bitnami `SealedSecret` safe to commit to Git                                                                                                      |
| `k8s/10-postgres.yaml`         | PostgreSQL 15 `StatefulSet` (`local-path` `2Gi` PVC) + `ClusterIP` Service                                                                                  |
| `k8s/11-alembic-job.yaml`      | Dedicated `restricted`-compliant `Job` running `alembic upgrade head` (eliminates multi-replica migration races)                                            |
| `k8s/20-ml-classifier.yaml`    | Offline XLM-RoBERTa `Deployment` (`Recreate` strategy, `startup`/`readiness`/`liveness` probes) + Service                                                   |
| `k8s/21-api-gateway.yaml`      | FastAPI proxy `Deployment` (`uvicorn --root-path /api`, selective `secretKeyRef`, `/health` & `/health/db` probes) + Service                                |
| `k8s/30-frontends.yaml`        | `frontend-chat` and `frontend-ciso` (`nginx/nginx-unprivileged`, UID `101`, read-only rootfs)                                                               |
| `k8s/40-ingress.yaml`          | Traefik v3 `IngressRoute` + `Middleware`s (OWASP headers, `1 MiB` body limit, `/api/chat` rate limit `10/min` burst `5`, `/api/metrics` blocked with `404`) |
| `k8s/50-network-policies.yaml` | `default-deny-ingress` + 7 least-privilege `NetworkPolicy` rules                                                                                            |
| `k8s/60-monitoring.yaml`       | `postgres-exporter`, `prometheus` (`7d` retention, `2Gi` PVC), `grafana` (`1Gi` PVC, `grafana.promptguard.internal`)                                        |
| `k8s/files/`                   | Local copies of Grafana dashboard JSON and alert rules synced from `grafana/` for Kustomize's root-only load restrictor                                     |

---

## 3. From Zero to Running Cluster

### Step 1 — Host Hardening (Debian VM)

- Create a non-root sudo user, copy your SSH public key, and disable root/password SSH login.
- Disable swap persistently for deterministic container memory limits:

```bash
sudo swapoff -a
sudo sed -i '/\sswap\s/s/^/#/' /etc/fstab
```

- Enable UFW allowing SSH (`22`), Traefik (`80`, `443`), K3s API (`6443`), and K3s internal CIDRs (`10.42.0.0/16`, `10.43.0.0/16`):

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 6443/tcp
sudo ufw allow from 10.42.0.0/16 to any
sudo ufw allow from 10.43.0.0/16 to any
sudo ufw enable
```

### Step 2 — Install K3s (Debian VM) & Configure Workstation

Install `kubectl` and `kubeseal` on your workstation first, then on the **Debian VM** pin the static IP (e.g., `192.168.122.5` via libvirt DHCP reservation) into the API Server TLS certificate and keep `kubeconfig` restricted to `0600`:

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server --tls-san 192.168.122.5 --write-kubeconfig-mode 0600" sh -
```

Fetch the kubeconfig to your **workstation**, replace `127.0.0.1` with the VM IP, and point `kubectl` at it:

```bash
mkdir -p ~/.kube
ssh <user>@192.168.122.5 "sudo cat /etc/rancher/k3s/k3s.yaml" \
  | sed 's/127.0.0.1/192.168.122.5/g' > ~/.kube/promptguard-k3s.yaml
chmod 600 ~/.kube/promptguard-k3s.yaml
export KUBECONFIG=~/.kube/promptguard-k3s.yaml
kubectl get nodes
```

### Step 3 — Install Bitnami Sealed Secrets & Provision Secrets (Workstation)

```bash
kubectl apply -f https://github.com/bitnami/sealed-secrets/releases/download/v0.35.0/controller.yaml
kubectl -n kube-system rollout status deployment/sealed-secrets-controller
```

> **Fresh cluster note:** The committed `k8s/02-sealed-secrets.yaml` is encrypted with the original cluster's keypair and cannot be decrypted by a newly installed controller. Before Step 4, either restore your controller key backup (see [Section 6](#6-disaster-recovery-for-sealed-secrets)) **or** re-seal `k8s/02-sealed-secrets.yaml` for the new cluster:
>
> ```bash
> PG_USER="pguser"
> PG_PASS="$(openssl rand -hex 16)"
> kubectl create secret generic promptguard-secrets \
>   --namespace promptguard \
>   --from-literal=POSTGRES_USER="$PG_USER" \
>   --from-literal=POSTGRES_PASSWORD="$PG_PASS" \
>   --from-literal=DATA_SOURCE_NAME="postgresql://${PG_USER}:${PG_PASS}@postgres:5432/promptguard_db?sslmode=disable" \
>   --from-literal=PROXY_SECRET_KEY="$(openssl rand -hex 32)" \
>   --from-literal=OPENAI_API_KEY="<your-llm-api-key>" \
>   --from-literal=GRAFANA_ADMIN_USER="admin" \
>   --from-literal=GRAFANA_ADMIN_PASSWORD="$(openssl rand -hex 16)" \
>   --dry-run=client -o yaml \
> | kubeseal --format yaml > k8s/02-sealed-secrets.yaml
> ```

### Step 4 — Deploy the Entire Stack (Workstation)

```bash
kubectl apply -k k8s/
kubectl -n promptguard wait --for=condition=complete job/alembic-migrate --timeout=600s
kubectl -n promptguard get pods,pvc,svc
```

> **Cold-start tip:** On a brand-new node, containerd pulls all images (including the offline `ml-classifier` weights) in parallel. If `job/alembic-migrate` ever fails with `DeadlineExceeded` before PostgreSQL finishes initializing, re-run it and restart `api-gateway`:
>
> ```bash
> kubectl -n promptguard delete job alembic-migrate --ignore-not-found
> kubectl apply -f k8s/11-alembic-job.yaml
> kubectl -n promptguard wait --for=condition=complete job/alembic-migrate --timeout=180s
> kubectl -n promptguard rollout restart deployment/api-gateway
> ```

Add local host entries on your workstation:

```bash
echo "192.168.122.5 promptguard.internal grafana.promptguard.internal" | sudo tee -a /etc/hosts
```

### Step 5 — Create the First User & Grant CISO Role

Create an initial CISO operator directly through the gateway CLI inside the cluster (recommended):

```bash
kubectl -n promptguard exec -it deploy/api-gateway -- \
  python -m app.cli create-user admin@example.com --role ciso
```

Alternatively, register via the API and promote the account via CLI:

```bash
curl -X POST http://promptguard.internal/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"<min-8-chars>"}'

kubectl -n promptguard exec deploy/api-gateway -- \
  python -m app.cli set-role admin@example.com ciso
```

### Cluster URLs

| Service            | URL                                    |
| ------------------ | -------------------------------------- |
| **Secure Chat**    | `http://promptguard.internal/`         |
| **CISO Dashboard** | `http://promptguard.internal/ciso/`    |
| **API Swagger**    | `http://promptguard.internal/api/docs` |
| **Grafana**        | `http://grafana.promptguard.internal/` |

---

## 4. Day-2 Operations (Rebooting Host / Starting the Cluster)

K3s is a **stateful cluster** managed by `systemd`. Unlike `docker compose up`, you do **not** need to re-apply manifests after restarting your workstation or the Debian VM.

1. Start the Debian KVM VM (via Virt-Manager or `virsh start <vm-name>`).
2. Wait ~30–60 seconds for K3s and all pods (including `ml-classifier` model load) to become `Ready`.
3. In your workstation shell, export `KUBECONFIG` and verify pod health:

   ```bash
   export KUBECONFIG=~/.kube/promptguard-k3s.yaml
   kubectl -n promptguard get pods
   ```

4. Only run `kubectl apply -k k8s/` when you **modify manifests** in `k8s/` (always use **`-k`**, never `-f`, because `k8s/` uses Kustomize).

---

## 5. Rotating Secrets or Updating the LLM API Key

To update a single key (for example `OPENAI_API_KEY`) without regenerating the remaining secrets:

```bash
kubectl create secret generic promptguard-secrets \
  --namespace promptguard \
  --from-literal=OPENAI_API_KEY="$NEW_LLM_API_KEY" \
  --dry-run=client -o yaml \
| kubeseal --format yaml --merge-into k8s/02-sealed-secrets.yaml

kubectl apply -f k8s/02-sealed-secrets.yaml
kubectl -n promptguard rollout restart deployment/api-gateway
```

_(If you also changed `LLM_API_BASE` or `LLM_MODEL` in `k8s/01-configmap.yaml`, apply it before restarting `api-gateway`.)_

---

## 6. Disaster Recovery for Sealed Secrets

`k8s/02-sealed-secrets.yaml` is asymmetrically encrypted with the private key generated inside **this specific cluster** by `sealed-secrets-controller`.

If you rebuild K3s from scratch on a new VM, the new controller will have a **different keypair** and will not be able to decrypt the committed `02-sealed-secrets.yaml`. You have two recovery options:

1. **Restore the controller's master key backup (recommended for DR):**
   Back up the key **offline / outside Git** right after cluster setup:

   ```bash
   kubectl -n kube-system get secret -l sealedsecrets.bitnami.com/sealed-secrets-key -o yaml > sealed-secrets-key-backup.yaml
   chmod 600 sealed-secrets-key-backup.yaml
   ```

   On a fresh cluster, apply `sealed-secrets-key-backup.yaml` **before** installing `sealed-secrets-controller`, then run `kubectl apply -k k8s/`.

2. **Re-seal secrets for the new cluster:**
   Generate a fresh `k8s/02-sealed-secrets.yaml` using the `kubectl create secret ... | kubeseal` command in [Step 3](#step-3--install-bitnami-sealed-secrets--provision-secrets-workstation) (providing all 7 keys: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DATA_SOURCE_NAME`, `PROXY_SECRET_KEY`, `OPENAI_API_KEY`, `GRAFANA_ADMIN_USER`, and `GRAFANA_ADMIN_PASSWORD`).
