# AWS EC2 Deployment Guide — PredictIQ

This guide walks you through launching an EC2 instance, installing dependencies,
deploying PredictIQ with Docker Compose, and wiring up GitHub Actions for
automatic deployments on every push to `main`.

---

## Prerequisites

- An AWS account (free tier is sufficient for testing with `t2.micro`)
- Your PredictIQ repository on GitHub
- The AWS CLI or access to the AWS Management Console

---

## Step 1: Launch EC2 Instance

1. Go to **AWS Console → EC2 → Launch Instance**
2. **Name**: `predictiq-server` (or whatever you prefer)
3. **AMI**: Choose **Ubuntu Server 22.04 LTS** (HVM, SSD Volume Type)
4. **Instance type**: `t2.micro` (free tier eligible) — upgrade to `t2.medium` if you need more RAM for model inference
5. **Key pair**: Click **Create new key pair**
   - Name it something memorable (e.g. `predictiq-key`)
   - Type: RSA, Format: `.pem`
   - **Download the `.pem` file immediately** — AWS will never let you download it again
   - Store it somewhere safe (e.g. `~/.ssh/predictiq-key.pem`)
6. **Security group** — Under "Network settings", create a new security group with these inbound rules:

   | Type       | Protocol | Port  | Source      | Purpose                        |
   |------------|----------|-------|-------------|--------------------------------|
   | SSH        | TCP      | 22    | My IP       | Your terminal access           |
   | HTTP       | TCP      | 80    | 0.0.0.0/0   | Public web traffic via Nginx   |
   | HTTPS      | TCP      | 443   | 0.0.0.0/0   | SSL (when you add a cert)      |
   | Custom TCP | TCP      | 5000  | My IP       | MLflow UI (restrict to your IP)|
   | Custom TCP | TCP      | 8000  | My IP       | FastAPI direct access (debug)  |

   > **Security tip**: Ports 5000 and 8000 should be restricted to **your IP only**.
   > They are proxied through Nginx on port 80 in production — direct external
   > access is only needed for debugging.

7. **Storage**: 20 GB gp3 is fine for most use cases (free tier includes 30 GB)
8. Click **Launch instance**

---

## Step 2: Connect to EC2

Once the instance shows **Running** status (usually ~1 minute):

```bash
# Fix permissions on your .pem file — SSH refuses keys that are too open
chmod 400 ~/.ssh/predictiq-key.pem

# Connect (replace with your actual EC2 public IP from the console)
ssh -i ~/.ssh/predictiq-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

> **Finding your public IP**: EC2 Console → Instances → click your instance →
> look for "Public IPv4 address" in the details panel.

---

## Step 3: Setup EC2

Copy the setup script to your instance (run this on your LOCAL machine):

```bash
scp -i ~/.ssh/predictiq-key.pem setup_ec2.sh ubuntu@YOUR_EC2_PUBLIC_IP:~/
```

Then SSH in and run it:

```bash
ssh -i ~/.ssh/predictiq-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
chmod +x setup_ec2.sh
./setup_ec2.sh
```

The script installs Docker, Docker Compose, and Git, then starts the Docker daemon.

**After the script completes, log out and log back in:**

```bash
exit
ssh -i ~/.ssh/predictiq-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

> This logout/login is mandatory. Adding your user to the `docker` group only
> takes effect in a new shell session. Without it, every `docker` command
> will fail with "permission denied".

---

## Step 4: Clone and Run

```bash
# Clone your repository (replace with your actual GitHub URL)
git clone https://github.com/YOUR_USERNAME/predictiq.git
cd predictiq

# Create your environment file from the example
cp .env.example .env

# Edit .env and fill in real values (database password, secret key, etc.)
nano .env

# Copy trained model files from your local machine (run on LOCAL machine):
# scp -i ~/.ssh/predictiq-key.pem ml/models/model.pkl ubuntu@EC2_IP:~/predictiq/ml/models/
# scp -i ~/.ssh/predictiq-key.pem ml/models/preprocessor.pkl ubuntu@EC2_IP:~/predictiq/ml/models/

# Build images and start all containers in the background
docker-compose up -d --build

# Verify everything started
docker-compose ps

# Stream live logs (Ctrl+C to stop watching, containers keep running)
docker-compose logs -f
```

Your app will be live at `http://YOUR_EC2_PUBLIC_IP` once all containers are healthy.

---

## Step 5: Add GitHub Secrets

GitHub Secrets let you store sensitive values (IPs, passwords, SSH keys) in
GitHub's encrypted vault. Your workflow file references them as
`${{ secrets.SECRET_NAME }}` — GitHub injects the real values at runtime and
**masks them in all logs** so they never appear in plain text.

**Why not just hardcode the values in `deploy.yml`?**
Your workflow file is committed to your repo. If your repo is public (or
becomes public later), hardcoded credentials would be exposed to the entire
internet. Secrets solve this by keeping credentials out of your codebase
entirely.

### How to add secrets:

Go to: **GitHub repo → Settings → Secrets and variables → Actions → New repository secret**

Add these three secrets:

| Secret Name   | Value                                              |
|---------------|----------------------------------------------------|
| `EC2_HOST`    | Your EC2 public IP (e.g. `54.123.45.67`)           |
| `EC2_USER`    | `ubuntu`                                           |
| `EC2_SSH_KEY` | Full content of your `.pem` file (see below)       |

### How to get the `.pem` file content for `EC2_SSH_KEY`:

```bash
# Mac / Linux — prints the key content to your terminal
cat ~/.ssh/predictiq-key.pem

# Windows (PowerShell)
Get-Content ~\.ssh\predictiq-key.pem
```

Copy the **entire output**, including the header and footer lines:

```
-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA...
...many lines of base64...
-----END RSA PRIVATE KEY-----
```

Paste that entire block as the value for `EC2_SSH_KEY`. GitHub stores it
encrypted — no one else can read it.

---

## Step 6: Assign an Elastic IP

By default, AWS assigns your EC2 instance a **new public IP every time it
stops and starts**. This means:

- Your `EC2_HOST` GitHub Secret would go stale after every instance restart
- Any DNS records pointing to your server would break
- You'd have to manually update the IP in multiple places every time

An **Elastic IP** is a static public IPv4 address that you own independently
of any instance. Once you associate it with your EC2 instance, the IP stays
the same no matter how many times the instance is stopped, rebooted, or even
replaced.

**How to allocate and associate:**

1. AWS Console → **EC2 → Elastic IPs** (left sidebar, under "Network & Security")
2. Click **Allocate Elastic IP address** → **Allocate**
3. Select the newly allocated IP → **Actions → Associate Elastic IP address**
4. Choose your EC2 instance from the dropdown → **Associate**

> **Cost**: Elastic IPs are **free** while associated with a running instance.
> You are charged ~$0.005/hour only if the IP is allocated but NOT associated
> (i.e. you're "holding" a public IP without using it). Always release Elastic
> IPs you no longer need.

After associating, update your `EC2_HOST` GitHub Secret with the new Elastic IP.
From this point on, the IP never changes.

---

## Step 7: Test the Deployment Pipeline

1. Make any small change to your code (e.g. update a comment or README)
2. Commit and push to `main`:

   ```bash
   git add .
   git commit -m "test: trigger CI/CD pipeline"
   git push origin main
   ```

3. Go to your GitHub repo → **Actions** tab
4. You'll see a workflow run named after your commit message — click it to watch live logs
5. The pipeline runs two jobs:
   - **Deploy**: SSHs into EC2, pulls latest code, rebuilds and restarts containers
   - **Verify**: SSHs back in and hits `/api/health` to confirm the app is up

If either step fails, GitHub marks the run as ❌ and sends you an email notification.
Your previous deployment keeps running until a successful deploy replaces it.

---

## Deployment Flow Summary

```
You push to main
       │
       ▼
GitHub Actions runner (ubuntu-latest VM)
       │
       ├── Checkout code
       │
       ├── SSH into EC2 (appleboy/ssh-action)
       │     git pull origin main
       │     docker-compose down
       │     docker-compose up -d --build
       │
       └── SSH into EC2 again
             curl -f http://localhost/api/health
             → HTTP 200: ✅ Deploy successful
             → Non-200 / error: ❌ Deploy failed, pipeline aborted
```

---

## Troubleshooting

**SSH connection refused in GitHub Actions**
- Confirm `EC2_HOST` secret matches your current Elastic IP
- Check your EC2 security group allows inbound TCP on port 22

**Health check fails immediately after deploy**
- Containers may need a few seconds to become healthy
- Add a `sleep 10` before the `curl` command in the verify step

**`docker-compose: command not found` on EC2**
- Re-run `setup_ec2.sh` or manually install: `sudo apt-get install -y docker-compose`

**Permission denied running docker**
- You haven't logged out and back in since running `setup_ec2.sh`
- Fix: `exit`, reconnect, then retry

**Models not loading after fresh deploy**
- Model `.pkl` files are not in the repo (gitignored). Copy them manually:
  ```bash
  scp -i key.pem ml/models/*.pkl ubuntu@EC2_IP:~/predictiq/ml/models/
  ```
