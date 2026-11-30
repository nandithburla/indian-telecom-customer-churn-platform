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
| EKS cluster | `telecom-churn-eks`: phase 1 = **1 × t3.large** (min = desired = max = 1), own VPC, no NAT gateway |

## Files

| File | Purpose |
|---|---|
| `iam/telecom-churn-admin-policy.json` | Permissions for the group/user that runs eksctl, ECR and Helm commands (placeholders for IDs) |
| `iam/github-oidc-trust-policy.json` | Only this repo's `main` branch may assume the GitHub deploy role |
| `iam/github-deploy-policy.json` | CI/CD may push to the 2 ECR repositories and describe the one cluster. Nothing else. |
| `iam/github-quota-check-trust-policy.json` / `iam/github-quota-check-policy.json` | The scheduled quota check may **only read** the vCPU quota and its request history |
| `eksctl-cluster.yaml` | Cluster definition (phase 1) |
| `check-account.ps1` | Safety check: stops unless the `telecom-churn` profile is the project account and user |
| `fill-policies.ps1` | Writes ready-to-paste policies with the real IDs into `local/` (git-ignored) |
| `local/values.json` | **Not committed.** `ACCOUNT_ID` and the protected resource IDs |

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
| Nodes | 1 × t3.large (2 vCPU, 8 GiB) | 2 × t3.large (`eksctl scale nodegroup … --nodes 2`, by hand) |
| Backend | 2 pods, HPA 2–3 | HPA 2–4 (repository variable `EKS_PHASE=2` adds `values-eks-phase2.yaml`) |
| Frontend | 1 pod | 1 pod |

Why: the account's EC2 vCPU quota is 8, and other workloads already use 6. One 2-vCPU node fits now.

**Quota watch:** `.github/workflows/quota-check.yml` runs every 6 hours (enable it with the
variable `QUOTA_CHECK_ENABLED=true` and the secret `AWS_QUOTA_CHECK_ROLE`). It reads the quota with
the read-only role and **opens one GitHub issue** when the increase is approved, or refused. It
never scales the cluster, changes replicas or creates AWS resources.

## Stages (one approval each)

| Stage | Who | Creates | Cost |
|---|---|---|---|
| 1. IAM group, user, policy, access key, CLI profile | You | identity only | free |
| 2. Verification + read-only checks | Me | nothing | free |
| 2b. Apply the updated admin policy (Mandi denies + quota role) | You (console) | new policy version | free |
| 3. ECR repositories | Me | `churn-backend`, `churn-frontend` | ~$0.10/GB-month |
| 4. GitHub roles (trust the existing OIDC provider) | Me | `github-telecom-churn-deploy`, `github-telecom-churn-quota-check` | free |
| 5. EKS cluster (phase 1) + access entry for the deploy role | Me | `telecom-churn-eks` | **billable** |
| 6. Monitoring + first deploy | Me (GitHub secrets/variables by you) | Helm releases | node + load balancer |
| 7. Phase 2 (optional) | Me, after quota approval **and** your approval | second node | +$0.0864/h |
| 8. Teardown | Me | deletes stages 7 → 3 | stops costs |

## Estimated cost (AWS Pricing API, eu-north-1)

| Resource | Price | Phase 1, 8-hour day | Phase 1, 30 days | Phase 2, 8-hour day |
|---|---|---|---|---|
| EKS control plane | $0.10/h | $0.80 | ~$73 | $0.80 |
| t3.large node(s) | $0.0864/h each | $0.69 | ~$63 | $1.38 |
| 20 GB gp3 disk per node | $0.0836/GB-month | ~$0.05 | ~$1.7 | ~$0.10 |
| Load balancer (frontend) | $0.0266/h + $0.0076/GB | ~$0.21 | ~$19 | ~$0.21 |
| Public IPv4 (node(s) + LB) | $0.005/h each | ~$0.08 | ~$7 | ~$0.12 |
| ECR (~1 GB) | ~$0.10/GB-month | ~$0 | ~$0.10 | ~$0 |
| NAT gateway | **none** | $0 | $0 | $0 |
| **Total** | | **≈ $1.85** | **≈ $165** | **≈ $2.60** |
