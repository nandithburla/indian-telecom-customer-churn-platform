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
| GitHub quota-check role (no longer used) | `github-telecom-churn-quota-check` (removed at teardown) |
| ECR repositories | `churn-backend`, `churn-frontend` |
| EKS cluster | `telecom-churn-eks`: **1 × m7i-flex.large** (min = desired = max = 1), own VPC, no NAT gateway |

## Files

| File | Purpose |
|---|---|
| `iam/telecom-churn-admin-policy.json` | Permissions for the group/user that runs eksctl, ECR and Helm commands (placeholders for IDs) |
| `iam/github-oidc-trust-policy.json` | Only this repo's `main` branch may assume the GitHub deploy role |
| `iam/github-deploy-policy.json` | CI/CD may push to the 2 ECR repositories and describe the one cluster. Nothing else. |
| `iam/github-quota-check-trust-policy.json` / `iam/github-quota-check-policy.json` | Read-only role of the dropped quota watch (kept for reference) |
| `eksctl-cluster.yaml` | Cluster definition (control plane, VPC without NAT gateway, add-ons; no nodes) |
| `eksctl-nodegroup-interim.yaml` | The project's only worker node: self-managed node group `workers-interim`, 1 × m7i-flex.large |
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

## Sizing (final decision, 1 December 2026)

The project stays on **one** worker node: no vCPU quota increase, no second node, no managed node group.

| | Setting |
|---|---|
| Node | 1 × m7i-flex.large (2 vCPU, 8 GiB) in the self-managed node group `workers-interim` (min = desired = max = 1) |
| Backend | 2 pods, HPA 2–3 at 70 % CPU (3 pods still fit on the node; tested) |
| Frontend | 1 pod |

Why: the account's EC2 vCPU quota is 8, and other workloads already use 6, so exactly one 2-vCPU node fits.
The node group keeps its first name, `workers-interim`, because renaming it would mean replacing the node.

## Stages and current status (1 December 2026)

| Stage | Who | Creates | Status |
|---|---|---|---|
| 1. IAM group, user, policy, access key, CLI profile | You | identity only | ✅ done |
| 2. Verification + read-only checks | Me | nothing | ✅ done |
| 2b. Admin policy v2 (Mandi denies) | You (console) | new policy version | ✅ done |
| 3. ECR repositories (scan on push, keep last 10 images) | Me | `churn-backend`, `churn-frontend` | ✅ done |
| 4. GitHub deploy role (trusts the existing OIDC provider) | Me | `github-telecom-churn-deploy` | ✅ done |
| 5. EKS cluster + one node + access entry for the deploy role | Me | `telecom-churn-eks`, node group `workers-interim` | ✅ running |
| 6. Monitoring + first deploy (from the workstation) | Me | Helm releases `monitoring`, `metrics-server`, `churn` | ✅ done, 13/13 end-to-end on AWS |
| 6c. GitHub secret + variables, first deploy **from GitHub Actions** | You + me | repository settings, Helm revision 2 | see "CI/CD deploy" below |
| 7. Teardown | Me, after your explicit approval | deletes stages 6 → 3 | when the evaluation is over |

Not used any more: the read-only role `github-telecom-churn-quota-check` (from the dropped quota watch; it has no
cost and is removed at teardown) and admin policy v3 (only needed for a managed node group; optional).

### What happened during stage 5

- **Free Tier plan:** the account only launches free-tier-eligible instance types, and `t3.large`
  was refused. `m7i-flex.large` has the same 2 vCPU / 8 GiB and is eligible.
- **Managed node group blocked by two missing read permissions:** `eks:DescribeAddonConfiguration`
  (eksctl reads the vpc-cni add-on settings) and `iam:GetRole` on the EKS service-linked roles. The `vpc-cni`
  add-on was created directly instead, and the node runs in a **self-managed** node group
  (`eksctl-nodegroup-interim.yaml`, an Auto Scaling group with min = max = 1). That is now the final setup.

### Rebuild from scratch (reproducible path)

```powershell
powershell -File infra/aws/check-account.ps1
eksctl create cluster -f infra/aws/eksctl-cluster.yaml --profile telecom-churn      # control plane only, no nodes
aws eks create-addon --cluster-name telecom-churn-eks --addon-name vpc-cni --region eu-north-1 --profile telecom-churn   # only if eksctl stopped at vpc-cni (policy v2)
eksctl create nodegroup -f infra/aws/eksctl-nodegroup-interim.yaml --profile telecom-churn
powershell -File infra/aws/install-monitoring.ps1
```

Then deploy from GitHub Actions (below) or with `infra/aws/deploy-from-workstation.ps1`.

### CI/CD deploy (GitHub Actions)

GitHub → Settings → Secrets and variables → Actions:

| Type | Name | Value | Status |
|---|---|---|---|
| Secret | `AWS_ROLE_TO_ASSUME` | ARN of `github-telecom-churn-deploy` | ✅ set |
| Variable | `AWS_REGION` | `eu-north-1` | ✅ set |
| Variable | `EKS_CLUSTER_NAME` | `telecom-churn-eks` | ✅ set |
| Variable | `AWS_DEPLOY_ENABLED` | no longer read by the workflow | automatic deploy on push was removed after AWS was shut down |

Get the role ARN on your computer (it contains the account ID, so it is kept out of this repository):
`aws iam get-role --role-name github-telecom-churn-deploy --query Role.Arn --output text --profile telecom-churn`

- **Automatic deploy:** switched off. AWS was shut down for cost, so pushes to `main` test, build and scan but never deploy.
  To bring it back after a rebuild, add the push condition again to the `deploy` job in `.github/workflows/ci-cd.yml`.
- **Manual deploy:** Actions → CI/CD → **Run workflow** on `main`, tick **"Deploy this commit to EKS"**. The deploy job
  runs only after the tests, the model quality gate, the image build and the Trivy scan have passed.
- **What it does:** prints the OIDC identity, assumes the deploy role (no stored AWS keys), pushes both images
  tagged with the commit SHA to ECR, `helm upgrade --atomic` (rolling update, `maxUnavailable: 0`), and checks that
  `/api/model-info` reports that commit. If anything fails, Helm restores the previous release automatically.
- **Manual rollback:** `helm rollback churn <revision> -n churn-platform`.
- **OIDC subject:** GitHub sends the immutable form
  `repo:nandithburla@150075721/indian-telecom-customer-churn-platform@1476893018:ref:refs/heads/main`
  (owner and repository IDs included). The role's trust policy (`iam/github-oidc-trust-policy.json`) must match it
  exactly; the older form without the IDs was refused (`Not authorized to perform sts:AssumeRoleWithWebIdentity`).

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

| Resource | Price | 8-hour day | 30 days |
|---|---|---|---|
| EKS control plane | $0.10/h | $0.80 | ~$73 |
| m7i-flex.large node | $0.1018/h each | $0.81 | ~$74 |
| 20 GB gp3 disk per node | $0.0836/GB-month | ~$0.05 | ~$1.7 |
| Load balancer (frontend) | $0.0266/h + $0.0076/GB | ~$0.21 | ~$19 |
| Public IPv4 (node + LB) | $0.005/h each | ~$0.08 | ~$7 |
| ECR (~1 GB) | ~$0.10/GB-month | ~$0 | ~$0.10 |
| NAT gateway | **none** | $0 | $0 |
| **Total** | | **≈ $1.95** | **≈ $175** |
