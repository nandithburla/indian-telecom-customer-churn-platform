# AWS EKS Setup (for the final cloud demonstration)

This guide prepares AWS so the `deploy` job in `.github/workflows/ci-cd.yml` can push
images to ECR and deploy to EKS. For this project it **has been run** (see
[infra/aws/README.md](../infra/aws/README.md) for the exact state and the two problems found). Every value in
`<ANGLE_BRACKETS>` is a placeholder. Never commit real account IDs, ARNs or keys.

> **Cost warning:** an EKS cluster costs money every hour it exists, even when idle
> (control plane + worker nodes + load balancer). Create it only for the demo and
> delete it the same day (step 9).

## 0. Placeholders used below

| Placeholder | Example | Where it is used |
|---|---|---|
| `<ACCOUNT_ID>` | 12-digit AWS account number | IAM policies |
| `<REGION>` | `ap-south-1` (Mumbai) | everywhere |
| `<CLUSTER_NAME>` | `churn-platform-eks` | eksctl, GitHub variable |
| `<GITHUB_OWNER>/<REPO>` | `your-username/indian-telecom-churn-prediction-platform` | OIDC trust policy |

## 1. Budget alert (do this first)

In the AWS console: **Billing → Budgets → Create budget → Monthly cost budget**, with an
email alert at a small amount. This warns you if anything is left running.

## 2. ECR repositories (one per image)

```bash
aws ecr create-repository --repository-name churn-backend  --region <REGION> --image-scanning-configuration scanOnPush=true
aws ecr create-repository --repository-name churn-frontend --region <REGION> --image-scanning-configuration scanOnPush=true
```

The names must stay `churn-backend` and `churn-frontend`, because the workflow uses them.

## 3. EKS cluster

For this project the cluster is defined in **`infra/aws/eksctl-cluster.yaml`**
(`telecom-churn-eks`, eu-north-1, **one m7i-flex.large**, min = desired = max = 1, no NAT gateway):

```bash
powershell -File infra/aws/check-account.ps1          # must print the project account and telecom-churn-deployer
eksctl create cluster -f infra/aws/eksctl-cluster.yaml --profile telecom-churn
```

One m7i-flex.large (2 vCPU, 8 GiB, the same size as a t3.large; the account is on the AWS Free Tier plan, which only launches free-tier-eligible types) runs the phase-1 app (backend 2–3 pods, frontend 1) plus the
monitoring stack. Creating the cluster takes about 15–20 minutes. A second node is added only
after the vCPU quota increase **and** explicit approval:
`eksctl scale nodegroup --cluster telecom-churn-eks --name workers --nodes 2 --nodes-min 2 --nodes-max 2 --profile telecom-churn`.

If `eksctl create cluster` stops at the `vpc-cni` add-on or the managed node group with an
`AccessDenied` for `eks:DescribeAddonConfiguration` or `iam:GetRole`, the admin policy is older than v3.
Either apply v3, or create the add-on with `aws eks create-addon --addon-name vpc-cni` and use the
self-managed node group in `infra/aws/eksctl-nodegroup-interim.yaml` (this is what the project runs now).

The config disables the NAT gateway, which eksctl would otherwise create (billed per hour plus per GB).
The nodes then sit in public subnets, which is acceptable for a short demo. Pods stay protected:
only the frontend LoadBalancer is exposed, and the backend Service is ClusterIP (internal only).

## 4. Let GitHub log in to AWS with OIDC (no stored keys)

**4a. Register GitHub as an identity provider** (once per AWS account):

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

**4b. Create a role that only this repository's `main` branch can assume.**
Save this as `trust-policy.json` **outside the repository**:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com" },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
        "token.actions.githubusercontent.com:sub": "repo:<GITHUB_OWNER>/<REPO>:ref:refs/heads/main"
      }
    }
  }]
}
```

```bash
aws iam create-role --role-name github-churn-deploy --assume-role-policy-document file://trust-policy.json
```

**4c. Give the role only what the pipeline needs.** Save as `deploy-policy.json`
(again outside the repository):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*" },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage"
      ],
      "Resource": [
        "arn:aws:ecr:<REGION>:<ACCOUNT_ID>:repository/churn-backend",
        "arn:aws:ecr:<REGION>:<ACCOUNT_ID>:repository/churn-frontend"
      ]
    },
    { "Effect": "Allow", "Action": "eks:DescribeCluster", "Resource": "arn:aws:eks:<REGION>:<ACCOUNT_ID>:cluster/<CLUSTER_NAME>" }
  ]
}
```

```bash
aws iam put-role-policy --role-name github-churn-deploy --policy-name churn-deploy --policy-document file://deploy-policy.json
```

**4d. Allow the role to use kubectl on the cluster (EKS access entry):**

```bash
aws eks create-access-entry --cluster-name <CLUSTER_NAME> --region <REGION> \
  --principal-arn arn:aws:iam::<ACCOUNT_ID>:role/github-churn-deploy

aws eks associate-access-policy --cluster-name <CLUSTER_NAME> --region <REGION> \
  --principal-arn arn:aws:iam::<ACCOUNT_ID>:role/github-churn-deploy \
  --policy-arn arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy \
  --access-scope type=cluster
```

Access entries need the cluster's authentication mode to be `API` or `API_AND_CONFIG_MAP`.

*Note on least privilege:* cluster-admin is broad. It is acceptable here because the
cluster is short-lived and used only for this project. In a real company, the role would
get a narrower policy scoped to the `churn-platform` namespace.

## 5. GitHub settings

In the repository: **Settings → Secrets and variables → Actions**

| Type | Name | Value |
|---|---|---|
| Secret | `AWS_ROLE_TO_ASSUME` | `arn:aws:iam::<ACCOUNT_ID>:role/github-churn-deploy` |
| Variable | `AWS_REGION` | `<REGION>` |
| Variable | `EKS_CLUSTER_NAME` | `<CLUSTER_NAME>` |
| Variable | `AWS_DEPLOY_ENABLED` | `true` (only when you want deployments to run) |

The next push to `main` then runs the deploy job.

## 6. Monitoring on EKS

Point kubectl at the cluster and confirm the context. All commands below act on it.

```bash
aws eks update-kubeconfig --name <CLUSTER_NAME> --region <REGION>
kubectl config current-context
```

**metrics-server** (needed by the HPA). Install it **without** the local values file,
because EKS kubelet certificates are valid:

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 -n kube-system
```

**Prometheus, Grafana and Alertmanager.** Use **only** `monitoring-values.yaml`.
The `-local` file is for Docker Desktop only.

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version 94.2.2 -n monitoring --create-namespace \
  -f helm/monitoring-values.yaml --wait --timeout 12m
```

`monitoring-values.yaml` already turns off scraping of etcd, the scheduler, the controller
manager and kube-proxy. AWS manages these on EKS and Prometheus cannot reach them, so
leaving them on would only create false `TargetDown` alerts.

**Our alert rules and dashboards** (after the app has been deployed once by the pipeline,
so the `churn-platform` namespace exists; the app's Helm chart already contains the ServiceMonitor):

```bash
kubectl apply -k monitoring/
```

**Open Grafana privately** (it is not exposed to the internet):

```bash
kubectl -n monitoring port-forward svc/monitoring-grafana 3001:80
```

Notes:
- Prometheus stores data on the pod's temporary disk. Data is lost if the pod restarts,
  which is fine for a demo. Permanent storage would need the EBS CSI driver add-on.
- The app's public URL is the load balancer address shown by
  `kubectl -n churn-platform get svc frontend`. It may take a few minutes to start working.

## 7. Check the deployment

```bash
kubectl -n churn-platform get pods,svc,hpa
kubectl -n churn-platform rollout status deployment/backend
```

The workflow's last step also checks that `/api/model-info` reports the new commit SHA.

## 8. HPA demo on EKS

```bash
kubectl apply -f k8s/demo/load-test-job.yaml
kubectl -n churn-platform get hpa backend --watch
```

## 9. Delete everything after the demo (stops the costs)

These commands are **destructive**. Run them on purpose, after the demo.

```bash
# Set AWS_DEPLOY_ENABLED to false in GitHub first, so a push cannot redeploy.
helm uninstall monitoring -n monitoring
kubectl delete namespace churn-platform          # removes the load balancer
eksctl delete cluster --name <CLUSTER_NAME> --region <REGION>
aws ecr delete-repository --repository-name churn-backend  --region <REGION> --force
aws ecr delete-repository --repository-name churn-frontend --region <REGION> --force
```

Delete the `churn-platform` namespace **before** the cluster, so AWS removes the
load balancer it created for the frontend.
