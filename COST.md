# AI381 Lab 5 • AKS monthly estimate

Assume East US, Linux, USD pay-as-you-go, 730 hours. These are planning assumptions with rounded disk and network allowances. Check the [Azure calculator](https://azure.microsoft.com/en-us/pricing/calculator/) and [VM retail rates](https://prices.azure.com/api/retail/prices?$filter=armSkuName%20eq%20%27Standard_D4s_v5%27%20and%20armRegionName%20eq%20%27eastus%27) before provisioning.

Use a shared Linux system pool of Standard_D4s_v5 nodes (4 vCPU, 16 GiB each). [AKS system pool requirements](https://learn.microsoft.com/azure/aks/use-system-pools) exclude B-series and call for at least two nodes with at least four vCPUs each. The lab uses two. The larger scenario adds a third for maintenance headroom.

| Monthly item | Lab | Larger cluster |
|---|---:|---:|
| [AKS management](https://azure.microsoft.com/en-us/pricing/details/kubernetes-service/) Free or Standard at $0.10/h | 0.00 | 73.00 |
| Nodes at $0.192 × 730 each | 280.32 | 420.48 |
| 128 GiB Standard SSD OS disks at $9.60 each | 19.20 | 28.80 |
| Prometheus Standard SSD, 32 or 64 GiB | 2.40 | 4.80 |
| Standard load balancer, public IP and traffic allowance for 50 or 100 GB | 26.00 | 30.00 |
| Public GHCR or private ACR Basic | 0.00 | 5.00 |
| **Total USD/month** | **327.92** | **562.08** |

Each API pod requests 100m CPU and 256 MiB with limits of 500m and 512 MiB. Scaling from one to five raises requests by 400m and 1 GiB. Five pods can consume up to 2.5 vCPUs and 2.5 GiB. Reserve capacity for Kubernetes, Envoy, Argo CD, Prometheus and Grafana when checking allocatable resources. The standalone monitoring server and Grafana request 75m and 224 MiB combined, excluding sidecars and Pushgateway.

HPA changes pod count. With spare capacity, extra replicas add $0 in VM charges. Each additional full-month node with disk costs $149.76. Stopping the lab outside 220 active hours would save about $195.84 in node compute alone. Disks and reserved IPs can still incur charges. Excludes tax, backups, managed monitoring and traffic beyond the allowance. The larger budget alone does not guarantee application availability with a one-replica minimum.
