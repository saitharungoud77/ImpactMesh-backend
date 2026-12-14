# Backend on AWS (Terraform)

Creates, in your account's default VPC:

| Resource | What it is |
|---|---|
| **EC2** (Amazon Linux 2023, `m7i-flex.large`, Elastic IP) | Runs the FastAPI backend on port 8000 and the three mock APIs (8101-8103, local only) as systemd services |
| **RDS PostgreSQL** (`db.t4g.micro`, encrypted, private) | The `impactmesh` database; optionally the `carsales` demo database too |
| **S3 docs bucket** (private, encrypted, versioned) | `knowledge/` (documents the root-cause agent and the chat bot use) and `context/` (project notes) |
| **SSM Parameter Store** (SecureString) | Database URL and password, admin password, OpenAI key; the instance reads them at boot |
| **Security groups** | Port 8000 only from CloudFront; port 80 (website) only if you set `web_cidr`; PostgreSQL only from the instance; SSH only if you set `ssh_cidr` |
| **IAM role** | Session Manager access, read its own SSM settings, read the docs bucket |

## Deploy

Needs Terraform 1.6+, the AWS CLI signed in to your account, and the code pushed to git.

```powershell
cd terraform
Copy-Item terraform.tfvars.example terraform.tfvars   # fill in repo_url, admin_username, admin_password
terraform init
terraform validate
terraform plan
terraform apply
```

The instance needs about 10 minutes after `apply` to install packages and start. Watch it:

```powershell
aws ssm start-session --target (terraform output -raw instance_id)
sudo tail -f /var/log/impactmesh-setup.log      # ends with "ImpactMesh backend ready"
systemctl status impactmesh-api
```

Then deploy the frontend (`terraform/` in the `ImpactMesh-frontend` repo) with `backend_domain` set to:

```powershell
terraform output -raw web_domain
```

## Day to day

| Task | How |
|---|---|
| New code | Push to `main`, then `.\backend-deploy.ps1` updates the instance. Or `terraform apply -replace=aws_instance.backend` (fresh instance, same database) |
| Update a knowledge document | Edit it in `knowledge/`, `terraform apply` (uploads to S3), then on the instance: `sudo systemctl restart impactmesh-api` after `aws s3 sync s3://<docs_bucket>/knowledge/ /opt/impactmesh/backend/knowledge/` |
| Logs | `journalctl -u impactmesh-api -f` (via Session Manager) |
| Reset an admin password | `cd /opt/impactmesh/backend; sudo -u impactmesh .venv/bin/python -m app.auth.create_admin --visible` |
| Demo data | In the app: **Connect → Reset demo scenario / Reset car-sales scenario** (carsales is registered automatically when `load_carsales = true`) |

## Notes

- **Secrets**: kept in SSM, not in user data. They are also in the Terraform state, so keep the state private
  (the commented `backend "s3"` block in `versions.tf` stores it in an S3 bucket).
- **HTTPS**: browsers reach CloudFront over HTTPS. CloudFront to the instance is plain HTTP on port 8000,
  limited to CloudFront's addresses. For production put an Application Load Balancer with an ACM certificate
  in front of the instance and switch the CloudFront origin to HTTPS.
- **AI model**: set `openai_api_key` for model-written root-cause text and the chat bot. Without it the backend
  uses template text and the chat bot says it cannot reach a model.
- **Uploaded files** on the Data Quality page are kept on the instance disk (`data/uploads`).
- **AWS Free plan**: defaults fit it (`m7i-flex.large`, `db.t4g.micro`, 1-day backups, gp2). On a Paid plan you can
  set `instance_type`, `db_backup_retention_days = 7` and `db_storage_type = "gp3"` in `terraform.tfvars`.
- **Cost**: EC2 + RDS run all the time; `terraform destroy` removes everything
  (with `db_skip_final_snapshot = true` the database is deleted without a snapshot).

## HTTPS website from this instance

nginx on the instance serves the built frontend and forwards `/api/` to the backend on 127.0.0.1:8000, so the
app is one address. It gets a free **Let's Encrypt** certificate for `web_domain` and renews it twice a day;
port 80 only redirects to HTTPS and answers the certificate checks. The frontend on Amplify forwards `/api` here.

1. In `terraform.tfvars` set `web_cidr = "0.0.0.0/0"` (Let's Encrypt must reach port 80), then `terraform apply`.
   `web_domain` defaults to `<ip with dashes>.sslip.io`, a free name that always points at the Elastic IP; set it
   to your own domain once its DNS points at the IP.
2. Publish the frontend, and again after every frontend change:

```powershell
cd terraform
.\web-deploy.ps1          # npm build, upload dist + web.sh to the docs bucket, run web.sh on the instance
```

`terraform output -raw web_url` is the address (`https://...`).

## Updating the backend

Pushing to `main` runs `.github/workflows/backend.yml` (tests, then this update). By hand: push, then from `terraform\`:

```powershell
.\backend-deploy.ps1      # upload knowledge + context docs, then git pull + update.sh on the instance (SSM)
```

It pulls `main`, installs changed packages, syncs the knowledge documents, restarts the four services and waits
for `/api/health`. The instance keeps this repo in `/opt/impactmesh/backend`.
