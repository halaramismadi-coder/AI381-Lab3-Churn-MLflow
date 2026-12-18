# Azure Kubernetes Service (AKS) Monthly Cost Estimate

This document estimates the monthly cost of running the **AI381 Churn API** deployment (plus Gateway API, Argo CD, and Prometheus/Grafana observability) on **Azure Kubernetes Service (AKS)** in East US (pay-as-you-go Linux pricing, 730 hours/month).

---

## 1. Workload Footprint (from `deploy/` and `observability/`)

| Component | Namespace | CPU Request / Limit | Memory Request / Limit | Replicas |
|---|---|---|---|---|
| `churn-api` | `churn-ml` | `100m` / `500m` | `256Mi` / `512Mi` | `1` min – `5` max (HPA) |
| Envoy Gateway (`eg` proxy + controller) | `envoy-gateway-system` | `~200m` | `~384Mi` | `1–2` |
| Argo CD | `argocd` | `~450m` | `~1.0Gi` | `1` per component |
| Prometheus + Grafana + Alertmanager | `monitoring` | `~175m` req | `~448Mi` req | `1` each |
| Kubernetes system pods (`kube-system`) | `kube-system` | `~300m` | `~500Mi` | per node |

**Total baseline resource requests:** ~`1.2 vCPU`, ~`2.6 GiB RAM` (rising to ~`1.6 vCPU`, ~`3.6 GiB RAM` at HPA peak of 5 `churn-api` replicas).

---

## 2. Monthly Cost Breakdown (AKS)

### Option A: Single-Node Dev / Lab Cluster (Comparable to Minikube)

| Azure Resource | Specification | Est. Monthly Cost (USD) |
|---|---|---|
| **AKS Control Plane** | Free tier (no SLA) | `$0.00` |
| **Worker Node Pool** | 1 × `Standard_B2ms` (2 vCPU, 8 GiB RAM) | `~$60.74` |
| **Managed OS Disk** | 1 × 128 GiB Standard SSD (`E10`) | `~$9.60` |
| **Prometheus Storage (PVC)** | 1 × 32 GiB Standard SSD (`E4`) | `~$2.40` |
| **Azure Standard Load Balancer** | 1 public IP + 1 LB rule (Envoy Gateway) + ~50 GB egress | `~$26.00` |
| **Container Registry** | GHCR (public image) = `$0.00` (or ACR Basic = `$5.00`) | `$0.00` |
| **Total (Dev / Lab)** | | **`~$98.74 / month`** |

### Option B: Production-Ready HA Cluster (Multi-Node + Uptime SLA)

| Azure Resource | Specification | Est. Monthly Cost (USD) |
|---|---|---|
| **AKS Control Plane** | Standard tier with Uptime SLA (`$0.10/hr × 730h`) | `$73.00` |
| **Worker Node Pool** | 2 × `Standard_D2s_v5` (2 vCPU, 8 GiB RAM each) | `~$140.16` |
| **Managed OS Disks** | 2 × 128 GiB Standard SSD (`E10`) | `~$19.20` |
| **Prometheus Storage (PVC)** | 1 × 64 GiB Standard SSD (`E6`) | `~$4.80` |
| **Azure Standard Load Balancer** | Public IP + LB rules + ~100 GB outbound data | `~$30.00` |
| **Azure Container Registry (ACR)** | Basic tier (private images, 10 GiB) | `$5.00` |
| **Total (Production HA)** | | **`~$272.16 / month`** |

---

## 3. Scaling & Cost Drivers

1. **HPA Scale-Out (`1` → `5` replicas):** Moving from 1 to 5 `churn-api` replicas adds `400m` CPU / `1 GiB` RAM in requests. On Option A (`Standard_B2ms`, 8 GiB) or Option B (2 × `D2s_v5`, 16 GiB total), all 5 pods fit inside existing node headroom — **marginal compute cost is `$0` until cluster autoscaler adds a new node** (`+$61–$70/mo` per extra node).
2. **Fixed Platform Overhead:** The AKS Standard SLA (`$73/mo`) and Load Balancer (`~$26–$30/mo`) dominate small clusters, representing over **35–50%** of total cost before any ML workload runs.
3. **Observability Footprint:** Running Prometheus + Grafana + Argo CD inside the cluster consumes roughly half of the baseline memory; managed services (Azure Monitor / Managed Grafana) shift this from node RAM to per-metric/per-user billing.

## 4. Cost Optimization Levers

- **Use AKS Free Tier for non-production (`-$73/mo`):** Only enable Standard SLA in production.
- **Right-size or Spot User Node Pools:** Isolate `churn-api` onto an Azure Spot node pool (`~60–80%` compute discount) while keeping `argocd` and `monitoring` on a small on-demand system pool.
- **Cluster Autoscaler + Scale-to-Zero Schedules:** Stop dev/staging AKS clusters overnight/weekends (`az aks stop`), cutting compute by `~65%`.
- **1-Year / 3-Year Reserved Instances:** Saves `~35–55%` on baseline `D2s_v5` compute if the cluster runs 24/7.
