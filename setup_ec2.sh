#!/bin/bash
# =============================================================================
# setup_ec2.sh — AWS EC2 Ubuntu Server Setup Script
# =============================================================================
#
# WHAT THIS SCRIPT DOES:
#   Automates the one-time setup of a fresh AWS EC2 Ubuntu instance so it
#   can run the PredictIQ Docker application.
#
# HOW TO USE:
#   1. Launch an EC2 instance (Ubuntu 22.04 LTS recommended, t2.medium or larger)
#   2. SSH into the instance:
#        ssh -i your-key.pem ubuntu@your-ec2-public-ip
#   3. Copy this script to the instance:
#        scp -i your-key.pem setup_ec2.sh ubuntu@your-ec2-ip:~/
#   4. Run it:
#        chmod +x setup_ec2.sh && ./setup_ec2.sh
#   5. Log out and back in (required for Docker group permissions to take effect)
#   6. Clone the repo and start the app:
#        git clone https://github.com/your-username/predictiq.git
#        cd predictiq/predictiq
#        docker-compose up -d
#
# WHAT EACH COMMAND DOES:
#   apt-get update  : Refreshes the package index from Ubuntu's repositories
#                     (like "Check for updates" before installing software)
#   apt-get install : Downloads and installs packages:
#     docker.io     : Docker Engine — the container runtime
#     docker-compose: Docker Compose — multi-container orchestration tool
#     git           : Version control — needed to clone the repository
#   systemctl start docker  : Starts the Docker daemon immediately
#   systemctl enable docker : Makes Docker start automatically on server reboot
#   usermod -aG docker ubuntu: Adds "ubuntu" user to the "docker" group
#                              so you can run docker commands WITHOUT sudo
#                              (takes effect after logout/login)
#
# SECURITY NOTE:
#   Make sure your EC2 Security Group allows inbound traffic on:
#     - Port 22  (SSH)        — for your IP only
#     - Port 80  (HTTP)       — for 0.0.0.0/0 (public access)
#     - Port 443 (HTTPS)      — for 0.0.0.0/0 (if you add SSL later)
#   Do NOT expose ports 5432, 8000, or 5000 to the internet — they are
#   only needed internally between Docker containers.
# =============================================================================

set -e  # Exit immediately if any command fails (prevents partial setup)

echo "============================================"
echo " PredictIQ EC2 Setup — Starting"
echo "============================================"

# ── Step 1: Update package index ─────────────────────────────────────────────
# Always update before installing to get the latest package versions
echo "[1/5] Updating package index..."
sudo apt-get update -y

# ── Step 2: Install Docker, Docker Compose, and Git ──────────────────────────
# -y flag answers "yes" to all prompts (non-interactive install)
echo "[2/5] Installing Docker, Docker Compose, and Git..."
sudo apt-get install -y docker.io docker-compose git

# ── Step 3: Start Docker daemon ───────────────────────────────────────────────
# The Docker daemon (background process) must be running before any
# docker commands work
echo "[3/5] Starting Docker daemon..."
sudo systemctl start docker

# Enable Docker to start automatically when the server reboots
# Without this, you'd have to SSH in and manually start Docker after every reboot
sudo systemctl enable docker

# ── Step 4: Add ubuntu user to docker group ───────────────────────────────────
# By default, only root can run Docker commands (requires sudo).
# Adding ubuntu to the docker group allows running docker without sudo.
# NOTE: This change takes effect only after the user logs out and back in.
echo "[4/5] Adding ubuntu user to docker group..."
sudo usermod -aG docker ubuntu

# ── Step 5: Verify installation ───────────────────────────────────────────────
echo "[5/5] Verifying Docker installation..."
docker --version
docker-compose --version

echo ""
echo "============================================"
echo " Docker setup complete!"
echo "============================================"
echo ""
echo " IMPORTANT: You must log out and back in for"
echo " Docker group permissions to take effect."
echo ""
echo " After logging back in, run:"
echo ""
echo "   git clone https://github.com/YOUR_USERNAME/predictiq.git"
echo "   cd predictiq/predictiq"
echo ""
echo "   # Copy your .env file with real credentials:"
echo "   # Edit .env and set DB_URL to:"
echo "   # postgresql://predictiq:password@db:5432/predictiq"
echo ""
echo "   # Copy your trained model files:"
echo "   # scp -i key.pem ml/models/*.pkl ubuntu@EC2_IP:~/predictiq/predictiq/ml/models/"
echo "   # scp -i key.pem mlruns/mlflow.db ubuntu@EC2_IP:~/predictiq/predictiq/mlruns/"
echo ""
echo "   # Start all services in detached mode:"
echo "   docker-compose up -d"
echo ""
echo "   # -d means 'detached' — containers run in the BACKGROUND."
echo "   # Your terminal is free. The app keeps running after you disconnect."
echo ""
echo "   # Check that all containers started successfully:"
echo "   docker-compose ps"
echo ""
echo "   # Stream logs from all containers:"
echo "   docker-compose logs -f"
echo ""
echo "   # Stop all containers (data is preserved in volumes):"
echo "   docker-compose down"
echo ""
echo "   # App will be live at: http://YOUR_EC2_PUBLIC_IP"
echo "   # API docs at:         http://YOUR_EC2_PUBLIC_IP/api/docs"
echo "   # MLflow at:           http://YOUR_EC2_PUBLIC_IP/mlflow/"
echo "============================================"
