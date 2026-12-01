# AWS setup for the Telecom Churn project

Everything here belongs **only to this project**, in one dedicated AWS account, region
`eu-north-1` (Stockholm). Other projects' IAM users, groups, policies, clusters and networks are
never used or changed. The admin policy explicitly **denies** any action on them.

Account-specific values (the account ID and the IDs of other projects' resources that must be
protected) are **not committed**, because this repository is public. They live in
`infra/aws/local/values.json`, which git ignores.

| Resource | Name |
|---|---|
| IAM group | `telecom-churn-developers` |
| IAM user (CLI only, no console) | `telecom-churn-deployer` (member of the group) |
| Customer-managed policy | `telecom-churn-admin-policy` (attached to the **group**) |
| AWS CLI profile | `telecom-churn` |
| GitHub deploy role (OIDC) | `github-telecom-churn-deploy` + `github-deploy-policy` |
| GitHub quota-check role (OIDC, read-only) | `github-telecom-churn-quota-check` + `github-quota-check-policy` |
| ECR repositories | `churn-backend`, `churn-frontend` |
| EKS cluster | `telecom-churn-eks`: phase 1 = **1 × m7i-flex.large** (min = desired = max = 1), own VPC, no NAT gateway |

## Files

| File | Purpose |
|---|---|
| `iam/telecom-churn-admin-policy.json` | Permissions for the group/user that runs eksctl, ECR and Helm commands (placeholders for IDs) |
| `iam/github-oidc-trust-policy.json` | Only this repo's `main` branch may assume the GitHub deploy role |
| `iam/github-deploy-policy.json` | CI/CD may push to the 2 ECR repositories and describe the one cluster. Nothing else. |
| `iam/github-quota-check-trust-policy.json` / `iam/github-quota-check-policy.json` | The scheduled quota check may **only read** the vCPU quota and its request history |
| `eksctl-cluster.yaml` | Cluster definition (phase 1, managed node group) |
| `eksctl-nodegroup-interim.yaml` | Self-managed node group used **now** (same size) until policy v3 is applied |
| `install-monitoring.ps1` | metrics-server + Prometheus/Grafana/Alertmanager on the cluster |
| `set-alert-email.ps1` | Asks for the alert e-mail settings (hidden password prompt) and stores them only in the Secret `alertmanager-churn-email` |
| `open-monitoring.ps1` | Opens Grafana, Prometheus and Alertmanager through a private tunnel (not public on purpose) |
| `deploy-from-workstation.ps1` | Same steps as the CI deploy job: push to ECR, `helm upgrade --atomic`, verify model version |
| `check-account.ps1` | Safety check: stops unless the `telecom-churn` profile is the project account and user |
| `fill-policies.ps1` | Writes ready-to-paste policies with the real IDs into `local/` (git-ignored) |
| `local/values.json` | **Not committed.** `ACCOUNT_ID` and the protected resource IDs (incl. the target group name) |

## Safety built into the admin policy

- EKS, CloudFormation stacks, IAM roles and ECR repositories are allowed **by name** only
  (`telecom-churn-eks`, `eksctl-telecom-churn-eks-*`, `github-telecom-churn-*`, `churn-*`).
- EC2, Auto Scaling and load balancers only work in `eu-north-1`. eksctl needs these to build the VPC and node.
- **Explicit Deny statements** (a Deny always beats an Allow) cover:
  - the other project's EKS clusters
  - any change inside its VPC, plus its VPC, NAT gateway and instances by ID
  - its load balancer and target group, its `mandi-*` ECR repositories and IAM roles
  - anything tagged `eks:cluster-name = mandi-eks` (its node auto-scaling group and launch template)
  - any change to the shared GitHub OIDC provider
  - creating, changing or deleting **any** IAM user, group, access key or login profile
- The GitHub OIDC provider already exists in the account (AWS allows one per URL), so the Telecom
  roles trust it **without modifying it**.

## Verifying the account (before every stage)

1. **Console:** check the Account ID in the account menu (top right) before creating anything.
2. **CLI:** `powershell -File infra/aws/check-account.ps1` must print
   `OK: account <project account>, identity arn:aws:iam::<project account>:user/telecom-churn-deployer`.
3. **Every** AWS, eksctl and helm command for this project uses `--profile telecom-churn` and runs
   only after that check passes. The `default` profile is never used.
4. kubectl and helm always name the context explicitly (`--context` / `--kube-context`).

## Phased deployment

| | Phase 1 | Phase 2 |
|---|---|---|
| When | Now | Only after the vCPU quota increase (8 → 16) **and** explicit approval |
| Nodes | 1 × m7i-flex.large (2 vCPU, 8 GiB) | 2 × m7i-flex.large (`eksctl scale nodegroup … --nodes 2`, by hand; node group `workers-interim` while the interim group is in use) |
| Backend | 2 pods, HPA 2–3 | HPA 2–4 (repository variable `EKS_PHASE=2` adds `values-eks-phase2.yaml`) |
| Frontend | 1 pod | 1 pod |

Why: the account's EC2 vCPU quota is 8, and other workloads already use 6. One 2-vCPU node fits now.

**Quota watch:** `.github/workflows/quota-check.yml` runs every 6 hours (enable it with the
variable `QUOTA_CHECK_ENABLED=true` and the secret `AWS_QUOTA_CHECK_ROLE`). It reads the quota with
the read-only role and **opens one GitHub issue** when the increase is approved, or refused. It
never scales the cluster, changes replicas or creates AWS resources.

## Stages and current status (1 December 2026)

| Stage | Who | Creates | Status |
|---|---|---|---|
| 1. IAM group, user, policy, access key, CLI profile | You | identity only | ✅ done |
| 2. Verification + read-only checks | Me | nothing | ✅ done |
| 2b. Admin policy v2 (Mandi denies + quota role) | You (console) | new policy version | ✅ done |
| 3. ECR repositories (scan on push, keep last 10 images) | Me | `churn-backend`, `churn-frontend` | ✅ done |
| 4. GitHub roles (trust the existing OIDC provider) | Me | `github-telecom-churn-deploy`, `github-telecom-churn-quota-check` | ✅ done |
| 5. EKS cluster + one node + access entry for the deploy role | Me | `telecom-churn-eks` | ✅ running (interim node group, see below) |
| 6. Monitoring + first deploy | Me | Helm releases `monitoring`, `metrics-server`, `churn` | ✅ done, 13/13 end-to-end on AWS |
| 6b. Admin policy v3 (2 read permissions for managed node groups) | You (console) | new policy version | ⏳ to do |
| 6c. GitHub secret + variables for the CI deploy job and quota check | You (GitHub settings) | repository settings | ⏳ to do |
| 7. Phase 2 (optional) | Me, after quota approval **and** your approval | second node | not started |
| 8. Teardown | Me | deletes stages 7 → 3 | when the demo is over |

### What happened during stage 5

- **Free Tier plan:** the account only launches free-tier-eligible instance types, and `t3.large`
  was refused. `m7i-flex.large` has the same 2 vCPU / 8 GiB and is eligible, so both node-group files use it.
- **Managed node group blocked by two missing read permissions:** `eks:DescribeAddonConfiguration`
  (eksctl reads the vpc-cni add-on settings) and `iam:GetRole` on the EKS service-linked roles (EKS checks
  that its node-group role exists). The `vpc-cni` add-on was created directly instead, and the node runs in
  a **self-managed** node group (`eksctl-nodegroup-interim.yaml`, an Auto Scaling group with min = max = 1).
  Both permissions are now in `iam/telecom-churn-admin-policy.json` (v3).

### To do (you)

1. **Apply policy v3:** `powershell -File infra/aws/fill-policies.ps1`, then paste
   `local/telecom-churn-admin-policy.filled.json` into IAM → Policies → `telecom-churn-admin-policy` → Edit → JSON
   (same steps as v2; check the account ID first).
2. **GitHub → Settings → Secrets and variables → Actions:**

   | Type | Name | Value |
   |---|---|---|
   | Secret | `AWS_ROLE_TO_ASSUME` | ARN of `github-telecom-churn-deploy` |
   | Secret | `AWS_QUOTA_CHECK_ROLE` | ARN of `github-telecom-churn-quota-check` |
   | Variable | `AWS_REGION` | `eu-north-1` |
   | Variable | `EKS_CLUSTER_NAME` | `telecom-churn-eks` |
   | Variable | `AWS_DEPLOY_ENABLED` | `true` |
   | Variable | `QUOTA_CHECK_ENABLED` | `true` (only after the quota request below) |
   | Variable | `EKS_PHASE` | **do not set** (only `2` after quota approval and your approval) |

   Get the two role ARNs on your computer (they contain the account ID, so they are kept out of this repository):
   `aws iam get-role --role-name github-telecom-churn-deploy --query Role.Arn --output text --profile telecom-churn`
   (and the same with `github-telecom-churn-quota-check`).

   **What happens next:** with `AWS_DEPLOY_ENABLED=true`, **every push to `main`** (and a manual
   "Run workflow") runs the deploy job: images of that commit go to ECR, then `helm upgrade --atomic`
   does a rolling update (`maxUnavailable: 0`, so no downtime) and checks the model version. If it
   fails, Helm restores the previous release automatically. A new release also starts the backend pods
   with an empty drift window. Manual rollback: `helm rollback churn <revision> -n churn-platform`.

3. **vCPU quota request (8 → 16):** Service Quotas → AWS services → Amazon EC2 → *Running On-Demand
   Standard (A, C, D, H, I, M, R, T, Z) instances* (`L-1216C47A`) → Request increase at account level → 16.
4. **Optional, after step 1:** move to the managed node group (short downtime, because the quota allows one node):
   `eksctl delete nodegroup -f infra/aws/eksctl-nodegroup-interim.yaml --approve --profile telecom-churn`, then
   `eksctl create nodegroup -f infra/aws/eksctl-cluster.yaml --profile telecom-churn`.

### Opening the app, Grafana and Prometheus

- **App:** the address AWS gave the load balancer (`kubectl -n churn-platform get svc frontend`). AWS always names it
  `<random id>.eu-north-1.elb.amazonaws.com`, and it cannot be renamed. A short name needs a domain name with a
  CNAME record pointing to that address (see "Custom domain" below).
- **Grafana / Prometheus / Alertmanager:** `powershell -File infra/aws/open-monitoring.ps1`. They are kept private
  (no load balancer), so only someone with the project's AWS access can open them. The script opens
  http://localhost:3000 (Grafana, user `admin`, the password is copied to the clipboard), http://localhost:9090
  (Prometheus) and http://localhost:9093 (Alertmanager).

**Custom domain (optional):** register a domain, add a `CNAME` record such as `churn.<your-domain>` → the load
balancer address, then wait for DNS. For HTTPS, request a free AWS Certificate Manager certificate for that name
and add it to the frontend Service (annotation `service.beta.kubernetes.io/aws-load-balancer-ssl-cert`).

**Stop all costs** (after the demo): `helm uninstall churn -n churn-platform` (removes the load balancer), then
`eksctl delete cluster --name telecom-churn-eks --region eu-north-1 --profile telecom-churn`.

## Estimated cost (AWS Pricing API, eu-north-1)

| Resource | Price | Phase 1, 8-hour day | Phase 1, 30 days | Phase 2, 8-hour day |
|---|---|---|---|---|
| EKS control plane | $0.10/h | $0.80 | ~$73 | $0.80 |
| m7i-flex.large node(s) | $0.1018/h each | $0.81 | ~$74 | $1.63 |
| 20 GB gp3 disk per node | $0.0836/GB-month | ~$0.05 | ~$1.7 | ~$0.10 |
| Load balancer (frontend) | $0.0266/h + $0.0076/GB | ~$0.21 | ~$19 | ~$0.21 |
| Public IPv4 (node(s) + LB) | $0.005/h each | ~$0.08 | ~$7 | ~$0.12 |
| ECR (~1 GB) | ~$0.10/GB-month | ~$0 | ~$0.10 | ~$0 |
| NAT gateway | **none** | $0 | $0 | $0 |
| **Total** | | **≈ $1.95** | **≈ $175** | **≈ $2.86** |
