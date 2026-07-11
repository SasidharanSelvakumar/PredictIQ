# PredictIQ - AWS Setup: Step-by-Step Click Instructions

Every step is a real action you take in the browser or terminal.
Each step also tells you WHICH project file it connects to and WHY.

---

## TABLE OF CONTENTS

1. Create an AWS Account
2. Launch an EC2 Instance (the server that runs your app)
3. Configure Security Groups (open the right ports)
4. Create and Download a Key Pair (SSH access)
5. Connect to Your EC2 Instance via SSH
6. Install Docker on EC2 (setup_ec2.sh)
7. Assign an Elastic IP (so your server IP never changes)
8. Upload Your Trained Model Files to EC2
9. Clone Your GitHub Repo on EC2
10. Configure the .env File on EC2
11. Start the Application with Docker Compose
12. Verify Everything is Running
13. Set Up GitHub Secrets for CI/CD
14. Test the Automatic Deployment Pipeline
15. What to Do After Every Code Change

---

## STEP 1 - Create an AWS Account

SKIP THIS if you already have an AWS account.

1. Open your browser and go to: https://aws.amazon.com
2. Click the orange button "Create an AWS Account" (top right)
3. Enter your email address and choose an account name (e.g. "predictiq")
4. Click "Verify email address" -> check your email -> enter the 6-digit code
5. Create a root password -> click Continue
6. Choose "Personal" account type
7. Fill in your contact information -> click Continue
8. Enter your credit card details
   NOTE: You will NOT be charged for free tier usage (t2.micro is free for 12 months)
9. Verify your phone number -> enter the code
10. Choose "Basic support - Free" plan
11. Click "Go to AWS Management Console"
12. Sign in with your email and root password

You are now in the AWS Management Console.
The URL looks like: https://console.aws.amazon.com/console/home

---

## STEP 2 - Launch an EC2 Instance

EC2 is a virtual server in the cloud. This is where your Docker containers will run.

CONNECTED TO: docker-compose.yml runs ON this server
              .github/workflows/deploy.yml deploys TO this server

1. In the AWS Console top bar, you will see a search box that says "Search"
2. Type: EC2
3. Click "EC2" in the dropdown (it shows a small computer icon)
4. You are now on the EC2 Dashboard page
5. Look for the orange button "Launch instance" in the middle of the page
6. Click "Launch instance"

You are now on the "Launch an instance" configuration page.

--- Name your instance ---
7. In the "Name and tags" section at the top, click the text box
8. Type: predictiq-server

--- Choose the operating system ---
9. Scroll down to "Application and OS Images (Amazon Machine Image)"
10. You will see quick start options: Amazon Linux, Ubuntu, Windows etc.
11. Click the "Ubuntu" box (it has an orange circle logo)
12. Below that, a dropdown appears for the version
13. Make sure it says: Ubuntu Server 22.04 LTS (HVM), SSD Volume Type
14. If it says something else, click the dropdown and choose 22.04 LTS

--- Choose instance size ---
15. Scroll down to "Instance type"
16. You will see "t2.micro" already selected (it says "Free tier eligible" next to it)
17. KEEP t2.micro selected (it is free for 12 months)
    If you need more RAM for large predictions, choose t2.medium (costs ~.05/hour)

--- Create a Key Pair (for SSH access) ---
18. Scroll down to "Key pair (login)"
19. Click "Create new key pair"
20. A popup window opens
21. In "Key pair name" box, type: predictiq-key
22. Key pair type: RSA (already selected, leave it)
23. Private key file format: .pem (already selected, leave it)
24. Click the orange "Create key pair" button
25. YOUR BROWSER WILL AUTOMATICALLY DOWNLOAD a file called: predictiq-key.pem
    *** SAVE THIS FILE SAFELY. YOU CAN NEVER DOWNLOAD IT AGAIN. ***
    Recommended save location:
      Windows: C:\Users\YourName\.ssh\predictiq-key.pem
      Mac/Linux: ~/.ssh/predictiq-key.pem

--- Configure network/firewall ---
26. Scroll down to "Network settings"
27. Click "Edit" button (top right of the Network settings box)
28. You will see one rule already there: SSH port 22
    Leave that rule as-is (it allows you to connect via terminal)

--- Add port 80 for HTTP ---
29. Click "Add security group rule" button (bottom of the rules list)
30. A new rule row appears
31. In "Type" dropdown for the new rule: select "HTTP"
32. "Port range" auto-fills with 80
33. In "Source type": select "Anywhere-IPv4"
    This allows public internet access to your website on port 80

--- Add port 443 for HTTPS ---
34. Click "Add security group rule" again
35. Type dropdown: select "HTTPS"
36. Port auto-fills with 443
37. Source type: "Anywhere-IPv4"

--- Add port 8000 for FastAPI direct access ---
38. Click "Add security group rule" again
39. Type dropdown: select "Custom TCP"
40. Port range: type 8000
41. Source type: select "My IP"
    (restricts FastAPI direct access to only your IP - for debugging)

--- Add port 5000 for MLflow ---
42. Click "Add security group rule" again
43. Type dropdown: select "Custom TCP"
44. Port range: type 5000
45. Source type: select "My IP"

--- Configure storage ---
46. Scroll down to "Configure storage"
47. It shows "8 GiB" by default
48. Click the number 8 and change it to: 20
49. Keep the type as "gp3"
50. (20 GB is enough for Docker images + model files, still within free tier limits)

--- Launch ---
51. Scroll to the very bottom of the page
52. On the right side you see a summary panel
53. Click the orange "Launch instance" button
54. You see a success screen: "Successfully initiated launch of instance"
55. Click "View all instances" link

--- Wait for it to start ---
56. You are now on the Instances list page
57. Find "predictiq-server" in the list
58. Look at the "Instance state" column - it says "Pending" with an orange dot
59. Wait about 1-2 minutes
60. Refresh the page (press F5)
61. It should now say "Running" with a green dot
62. Click on the instance ID (blue link, looks like i-0abc1234567890)
63. On the details page, find "Public IPv4 address"
64. COPY that IP address. Example: 54.123.45.67
    You will need this IP in later steps.

---

## STEP 3 - Verify Your Security Group Rules

Let us confirm all ports are open correctly.

1. In EC2 Dashboard left sidebar, scroll down and click "Security Groups"
   (under "Network & Security" section)
2. Find the security group named "launch-wizard-1" (auto-created with your instance)
3. Click on its Security Group ID (blue link)
4. Click the "Inbound rules" tab at the bottom of the page
5. You should see these 5 rules:

   Type         Protocol  Port   Source
   SSH          TCP       22     Your IP (x.x.x.x/32)
   HTTP         TCP       80     0.0.0.0/0
   HTTPS        TCP       443    0.0.0.0/0
   Custom TCP   TCP       8000   Your IP (x.x.x.x/32)
   Custom TCP   TCP       5000   Your IP (x.x.x.x/32)

If any rule is missing:
6. Click "Edit inbound rules"
7. Click "Add rule" at the bottom
8. Fill in the missing rule
9. Click "Save rules"

WHY THESE PORTS:
  Port 22   -> Your SSH terminal connection (MUST be restricted to your IP)
  Port 80   -> The website - nginx serves React + proxies /api/ here
  Port 443  -> HTTPS (for when you add SSL later)
  Port 8000 -> FastAPI direct access (backend/main.py runs on 8000)
  Port 5000 -> MLflow UI (ml/src/train.py logs experiments here)

CONNECTED TO:
  Port 80 is what users visit -> nginx.conf handles routing on port 80
  Port 8000 is what nginx proxies to -> backend/main.py runs on 8000
  Port 5000 is MLflow -> mlflow service in docker-compose.yml

---

## STEP 4 - Connect to Your EC2 Instance via SSH

CONNECTED TO: You will set up and run the project on this server

--- On WINDOWS ---

1. Open Windows PowerShell (search "PowerShell" in Start menu, right-click, Run as Administrator)
2. Fix the key file permissions (required, SSH refuses keys that are too open):
   Type this command (replace the path with where you saved the .pem file):

   icacls C:\Users\YourName\.ssh\predictiq-key.pem /inheritance:r /grant:r "%USERNAME%:R"

3. Connect to EC2 (replace 54.123.45.67 with your actual EC2 IP from Step 2):

   ssh -i C:\Users\YourName\.ssh\predictiq-key.pem ubuntu@54.123.45.67

4. The first time it asks: "Are you sure you want to continue connecting (yes/no)?"
   Type: yes
   Press Enter
5. You should see a prompt like: ubuntu@ip-172-31-xx-xx:~$
   YOU ARE NOW INSIDE YOUR EC2 SERVER.

--- On MAC/LINUX ---

1. Open Terminal
2. Fix key permissions:

   chmod 400 ~/.ssh/predictiq-key.pem

3. Connect:

   ssh -i ~/.ssh/predictiq-key.pem ubuntu@54.123.45.67

4. Type yes when asked about fingerprint
5. You see: ubuntu@ip-172-31-xx-xx:~$
   YOU ARE NOW INSIDE YOUR EC2 SERVER.

---

## STEP 5 - Install Docker on EC2 (Run setup_ec2.sh)

CONNECTED TO: setup_ec2.sh in your project root installs Docker + Docker Compose

The setup_ec2.sh file is in your predictiq/ project folder on your LOCAL machine.
You need to copy it to EC2 first, then run it.

--- Copy the script to EC2 ---

OPEN A NEW TERMINAL on your LOCAL machine (not the SSH terminal):

Windows PowerShell:
  scp -i C:\Users\YourName\.ssh\predictiq-key.pem 
      C:\Users\YourName\Desktop\PredictIQ\predictiq\setup_ec2.sh 
      ubuntu@54.123.45.67:~/

Mac/Linux:
  scp -i ~/.ssh/predictiq-key.pem \
      ~/Desktop/PredictIQ/predictiq/setup_ec2.sh \
      ubuntu@54.123.45.67:~/

--- Run the script on EC2 ---

Go back to your SSH terminal (the one that shows ubuntu@...) and run:

  chmod +x setup_ec2.sh
  ./setup_ec2.sh

Watch the output. It will print:
  [1/5] Updating package index...
  [2/5] Installing Docker, Docker Compose, and Git...
  [3/5] Starting Docker daemon...
  [4/5] Adding ubuntu user to docker group...
  [5/5] Verifying Docker installation...
  Docker version 24.x.x ...
  Docker Compose version 1.x.x ...
  Docker setup complete!

--- MANDATORY: Log out and back in ---

This step is required. Docker group permissions only take effect in a new session.

  exit

You are back on your local machine now. Connect again:

  ssh -i ~/.ssh/predictiq-key.pem ubuntu@54.123.45.67

Now verify Docker works without sudo:

  docker --version
  docker-compose --version

If both print version numbers, setup_ec2.sh worked correctly.

---

## STEP 6 - Assign an Elastic IP (Static IP Address)

WHY: Every time you stop and start EC2, AWS gives it a NEW IP address.
     Your GitHub Secret EC2_HOST would break. Your CI/CD would stop working.
     Elastic IP is a fixed IP that stays the same forever.

CONNECTED TO: EC2_HOST secret in .github/workflows/deploy.yml uses this IP

1. In the AWS Console, click the search bar at the top
2. Type: EC2
3. Click EC2
4. In the left sidebar, scroll down to "Network & Security"
5. Click "Elastic IPs"
6. You see a page saying "You do not have any Elastic IP addresses" (if first time)
7. Click the orange "Allocate Elastic IP address" button (top right)
8. On the next page, keep all defaults
9. Click the orange "Allocate" button
10. You see a green banner: "New address request succeeded"
11. You now have an Elastic IP like: 18.222.333.44
    This is YOUR permanent IP address.

--- Attach the Elastic IP to your EC2 instance ---

12. The Elastic IP is listed in the table. Click the checkbox next to it.
13. Click "Actions" dropdown button (top right area)
14. Click "Associate Elastic IP address"
15. A form appears:
    - "Resource type": Instance (already selected)
    - "Instance": Click the dropdown -> find your "predictiq-server" -> click it
    - "Private IP address": auto-fills, leave it
16. Click "Associate"
17. Green banner: "Address associated successfully"

--- Update your EC2 connection ---

18. Go back to: EC2 -> Instances -> click predictiq-server
19. You now see TWO IP fields:
    - Public IPv4 address: (old IP, no longer used)
    - Elastic IP addresses: 18.222.333.44 (use this from now on)
20. COPY the Elastic IP. This is the only IP you use for everything from here.
21. To reconnect via SSH now use the Elastic IP:

    ssh -i predictiq-key.pem ubuntu@18.222.333.44

COST: Elastic IP is FREE while attached to a RUNNING instance.
      You are charged .005/hour only if the IP exists but is NOT attached.
      Always release Elastic IPs you are not using.

---

## STEP 7 - Upload Your Trained Model Files to EC2

CONNECTED TO: docker-compose.yml mounts ./ml/models:/app/ml/models
              The backend container reads model.pkl from this folder

The model files are in your LOCAL machine at:
  predictiq/ml/models/model.pkl
  predictiq/ml/models/preprocessor.pkl
  predictiq/ml/models/metrics.json
  predictiq/ml/models/evaluation_results.json

These files are NOT in git (they are large binary files).
You must copy them manually to EC2.

--- First, create the models folder on EC2 ---

SSH into EC2 and run:
  mkdir -p /home/ubuntu/predictiq/ml/models

--- Copy model files from your local machine to EC2 ---

OPEN A NEW TERMINAL on your LOCAL machine and run these 4 commands.
Replace 18.222.333.44 with your Elastic IP.
Replace the local path with where YOUR project is.

Windows PowerShell (run each line separately):

  scp -i C:\Users\YourName\.ssh\predictiq-key.pem 
      C:\Users\YourName\Desktop\PredictIQ\predictiq\ml\models\model.pkl 
      ubuntu@18.222.333.44:~/predictiq/ml/models/

  scp -i C:\Users\YourName\.ssh\predictiq-key.pem 
      C:\Users\YourName\Desktop\PredictIQ\predictiq\ml\models\preprocessor.pkl 
      ubuntu@18.222.333.44:~/predictiq/ml/models/

  scp -i C:\Users\YourName\.ssh\predictiq-key.pem 
      C:\Users\YourName\Desktop\PredictIQ\predictiq\ml\models\metrics.json 
      ubuntu@18.222.333.44:~/predictiq/ml/models/

  scp -i C:\Users\YourName\.ssh\predictiq-key.pem 
      C:\Users\YourName\Desktop\PredictIQ\predictiq\ml\models\evaluation_results.json 
      ubuntu@18.222.333.44:~/predictiq/ml/models/

Mac/Linux (run each line):

  scp -i ~/.ssh/predictiq-key.pem \
      ~/Desktop/PredictIQ/predictiq/ml/models/model.pkl \
      ubuntu@18.222.333.44:~/predictiq/ml/models/

  scp -i ~/.ssh/predictiq-key.pem \
      ~/Desktop/PredictIQ/predictiq/ml/models/preprocessor.pkl \
      ubuntu@18.222.333.44:~/predictiq/ml/models/

  scp -i ~/.ssh/predictiq-key.pem \
      ~/Desktop/PredictIQ/predictiq/ml/models/metrics.json \
      ubuntu@18.222.333.44:~/predictiq/ml/models/

  scp -i ~/.ssh/predictiq-key.pem \
      ~/Desktop/PredictIQ/predictiq/ml/models/evaluation_results.json \
      ubuntu@18.222.333.44:~/predictiq/ml/models/

--- Verify files arrived on EC2 ---

In your SSH terminal:
  ls /home/ubuntu/predictiq/ml/models/

You should see: model.pkl  preprocessor.pkl  metrics.json  evaluation_results.json

WHY model.pkl must exist before docker-compose up:
  backend/main.py imports ml.src.predict on startup
  predict.py runs MODEL = joblib.load("ml/models/model.pkl") at import time
  If model.pkl is missing, the import fails and the backend container crashes immediately

---

## STEP 8 - Clone Your GitHub Repo on EC2

CONNECTED TO: .github/workflows/deploy.yml does git pull inside /home/ubuntu/predictiq

IF you have not pushed to GitHub yet:
  On your LOCAL machine:
    git init
    git add .
    git commit -m "initial commit"
    git branch -M main
    git remote add origin https://github.com/YOUR_USERNAME/predictiq.git
    git push -u origin main

Now on EC2 (SSH terminal):

1. Navigate to home directory:
   cd ~

2. Clone your repository:
   git clone https://github.com/YOUR_USERNAME/predictiq.git

   Type your GitHub username and password/token if asked.
   (For password: use a GitHub Personal Access Token, not your account password.
    Go to GitHub -> Settings -> Developer Settings -> Personal Access Tokens
    -> Tokens (classic) -> Generate new token -> check 'repo' scope -> copy token)

3. Verify the folder was created:
   ls
   You should see: predictiq  setup_ec2.sh

4. Go into the project:
   cd predictiq

5. Verify the structure:
   ls
   You should see: backend  docker-compose.yml  frontend  ml  nginx.conf  .env  requirements.txt

---

## STEP 9 - Configure the .env File on EC2

CONNECTED TO: docker-compose.yml reads .env via env_file: .env
              backend/database.py reads DB_URL from .env
              The DB_URL must point to the 'db' service name

Your .env file is in the repo. Check its contents on EC2:

  cat .env

You should see:
  DB_URL=postgresql://predictiq:password@db:5432/predictiq
  MLFLOW_TRACKING_URI=http://mlflow:5000
  AWS_BUCKET=predictiq-models
  AWS_ACCESS_KEY_ID=your_key
  AWS_SECRET_ACCESS_KEY=your_secret

The DB_URL is already correct for Docker (uses 'db' as hostname).
DO NOT change DB_URL.

If you want to update any values, use nano:

  nano .env

Use arrow keys to move. Edit the values. Press Ctrl+X to exit. Press Y to save. Press Enter.

---

## STEP 10 - Start the Application with Docker Compose

CONNECTED TO: docker-compose.yml - runs all 4 services (db, mlflow, backend, nginx)

You are on EC2, in the ~/predictiq folder.

1. Build and start all services in the background:

   docker-compose up -d --build

   What you see while it runs:
     Pulling postgres...  (downloads postgres:15 image from Docker Hub)
     Building backend...  (pip install -r requirements.txt inside Docker)
     Building nginx...    (npm install + npm run build inside Docker, then nginx:alpine)
     Creating network predictiq_default
     Creating predictiq_db_1
     Creating predictiq_mlflow_1
     Creating predictiq_backend_1
     Creating predictiq_nginx_1

   First time: takes 3-8 minutes.
   Next time: much faster (cached layers).

2. Check all 4 containers are running:

   docker-compose ps

   Expected output (State should be "Up" for all):
     Name                     State   Ports
     predictiq_db_1           Up      0.0.0.0:5432->5432/tcp
     predictiq_mlflow_1       Up      0.0.0.0:5000->5000/tcp
     predictiq_backend_1      Up      0.0.0.0:8000->8000/tcp
     predictiq_nginx_1        Up      0.0.0.0:80->80/tcp

   If any container shows "Exit" or "Restarting", check its logs:
     docker-compose logs backend
     docker-compose logs nginx
     docker-compose logs db

---

## STEP 11 - Verify Everything is Running

CONNECTED TO: All services must be healthy before CI/CD can work

Run these verification checks on EC2 one by one:

--- Check 1: Health endpoint ---

  curl http://localhost/api/health

Expected response:
  {"status":"healthy","model":"XGBoost","model_auc":0.9785,...}

If you get "Connection refused": nginx is not running. Check: docker-compose logs nginx
If you get "502 Bad Gateway": backend is not running. Check: docker-compose logs backend
If you get "model":"Unknown": model.pkl was not found. Check Step 7 (upload model files)

--- Check 2: Open the website in your browser ---

Open a new tab in your browser.
Type your Elastic IP in the address bar:
  http://18.222.333.44

(Replace with your actual Elastic IP)

You should see the PredictIQ dashboard with:
  - Blue header with "PredictIQ Fraud Detection"
  - Green dot "API Connected"
  - Dashboard tab with 5 metric cards
  - ROC Curve chart
  - Confusion Matrix

If the page does not load:
  - Check that port 80 is open in your security group (Step 3)
  - Check: docker-compose ps -> is nginx container "Up"?

--- Check 3: API documentation ---

In browser:
  http://18.222.333.44/api/docs

You should see the FastAPI Swagger UI with all 5 routes listed.
You can click "Try it out" on any route and test it directly from the browser.

--- Check 4: MLflow UI ---

In browser:
  http://18.222.333.44/mlflow/

You should see the MLflow experiment tracking dashboard.
Click "fraud-detection" experiment to see your training runs.

--- Check 5: Test a prediction ---

In browser, go to: http://18.222.333.44
Click "Predict" tab.
Click "Load Sample Fraud Transaction" button.
Click "Analyze Transaction" button.
You should see: FRAUD result with high probability.

---

## STEP 12 - Set Up GitHub Secrets for CI/CD

CONNECTED TO: .github/workflows/deploy.yml uses these secrets to SSH into your EC2

GitHub Secrets store sensitive values (IP, SSH key) encrypted.
Your deploy.yml file refers to them as: ${{ secrets.EC2_HOST }}
GitHub injects the real values when the pipeline runs.
They are NEVER visible in logs or to other people.

--- Navigate to GitHub Secrets ---

1. Open your browser and go to: https://github.com
2. Click on your repository "predictiq" (or search for it)
3. You are on the repo main page showing your code
4. Look at the tabs near the top: Code, Issues, Pull requests, Actions, Projects, Security, Insights, Settings
5. Click "Settings" (the last tab, gear icon)
6. You are on the repository settings page
7. Look at the LEFT sidebar
8. Scroll down in the left sidebar until you see "Security" section
9. Under "Security", click "Secrets and variables"
10. A submenu expands: click "Actions"
11. You are now on "Actions secrets and variables" page
12. You see two tabs: "Secrets" and "Variables" - make sure "Secrets" tab is selected

--- Add Secret 1: EC2_HOST ---

13. Click the green "New repository secret" button
14. In the "Name" field, type exactly: EC2_HOST
    (uppercase, underscore, no spaces)
15. In the "Secret" field, paste your Elastic IP address
    Example: 18.222.333.44
    (just the IP, no http://, no slash, no port number)
16. Click the green "Add secret" button
17. You see "EC2_HOST" appear in the secrets list

--- Add Secret 2: EC2_USER ---

18. Click "New repository secret" again
19. Name: EC2_USER
20. Secret: ubuntu
    (always 'ubuntu' for Ubuntu AMI - lowercase)
21. Click "Add secret"

--- Add Secret 3: EC2_SSH_KEY ---

This is the most important secret. It is the full content of your .pem file.

FIRST: Get the .pem file content.

Windows PowerShell (run on your local machine):
  type C:\Users\YourName\.ssh\predictiq-key.pem

Mac/Linux Terminal:
  cat ~/.ssh/predictiq-key.pem

The output looks like this:
  -----BEGIN RSA PRIVATE KEY-----
  MIIEowIBAAKCAQEA3mNdDCxz9nJlEi3ZkzGJl...
  ... (many lines of text) ...
  kDqrLRH5ZGOkdp8XGjhN7Eo=
  -----END RSA PRIVATE KEY-----

COPY THE ENTIRE OUTPUT including the -----BEGIN----- and -----END----- lines.

22. Back on GitHub, click "New repository secret"
23. Name: EC2_SSH_KEY
24. In the "Secret" field: PASTE everything you copied
    (the entire key including BEGIN and END lines)
25. Click "Add secret"

Your secrets page should now show 3 secrets:
  EC2_HOST
  EC2_SSH_KEY
  EC2_USER

---

## STEP 13 - Test the Automatic Deployment Pipeline

CONNECTED TO: .github/workflows/deploy.yml runs on every push to main branch

--- Trigger a test deployment ---

On your LOCAL machine, make a small change to any file.
Example: open README.md and add one space somewhere. Save.

Then in your terminal (local machine):

  cd path/to/predictiq
  git add .
  git commit -m "test: trigger CI/CD pipeline"
  git push origin main

--- Watch it run on GitHub ---

1. Open your browser and go to your GitHub repo
2. Click the "Actions" tab (near the top, between Pull requests and Projects)
3. You see a workflow run named "test: trigger CI/CD pipeline" at the top of the list
4. It has an orange spinning circle (in progress) or yellow dot
5. Click on the workflow run name to open it
6. You see the job "deploy" with steps listed:
     Set up job
     Checkout code
     Deploy to EC2
     Verify deployment
     Complete job
7. Each step has a triangle arrow. Click "Deploy to EC2" to expand it.
8. Watch the live logs scrolling:
     Executing script on remote server...
     cd /home/ubuntu/predictiq
     git pull origin main
     Already up to date.  (or shows files changed)
     docker-compose down
     Stopping predictiq_nginx_1 ...
     Stopping predictiq_backend_1 ...
     docker-compose up -d --build
     Building backend... done
     Starting predictiq_db_1 ... done
     Starting predictiq_backend_1 ... done
     Starting predictiq_nginx_1 ... done
     Deployment complete!
9. Then "Verify deployment" step runs:
     curl -f http://localhost/api/health
     {"status":"healthy",...}
     Health check passed!

10. All steps show green checkmarks
11. The workflow shows a green circle: SUCCESS

--- If it FAILS ---

Click the red X step to see the error logs.

Common failures:
  "Connection refused" -> EC2_HOST secret has wrong IP, or EC2 is stopped
  "Permission denied" -> EC2_SSH_KEY content was pasted incorrectly
  "Health check failed" -> Docker container crashed, SSH into EC2 and run:
                           docker-compose logs backend
  "git pull" auth error -> repo is private, need to set up deploy key or token

---

## STEP 14 - What to Do After Every Code Change

CONNECTED TO: This is your normal workflow from now on

Every time you change any code:

1. Make your changes in VS Code (or any editor)
2. Test locally if needed:
   - Backend: uvicorn backend.main:app --reload --port 8000
   - Frontend: cd frontend && npm run dev

3. Push to GitHub:
   git add .
   git commit -m "describe what you changed"
   git push origin main

4. GitHub Actions automatically:
   - SSHes into your EC2
   - Runs git pull to get your changes
   - Rebuilds Docker images
   - Restarts all containers
   - Runs health check
   - Reports pass or fail

5. Wait ~2-3 minutes, then visit http://YOUR_ELASTIC_IP to see changes live

That is it. One push = automatic deployment.

---

## STEP 15 - Useful EC2 Management Commands

Keep these handy for debugging:

--- SSH into EC2 ---

  ssh -i predictiq-key.pem ubuntu@YOUR_ELASTIC_IP

--- Once inside EC2 ---

  cd ~/predictiq              <- go to project folder

  docker-compose ps           <- see all container status
  docker-compose logs -f      <- stream all logs (Ctrl+C to stop)
  docker-compose logs backend <- see backend logs only
  docker-compose down         <- stop all containers
  docker-compose up -d        <- start all containers (no rebuild)

  git log --oneline -5        <- see last 5 commits (verify latest code is here)
  git status                  <- check if anything is uncommitted

--- Restart just one service ---

  docker-compose restart backend    <- restart only FastAPI
  docker-compose restart nginx      <- restart only nginx

--- After uploading new model files (no code change) ---

  docker-compose restart backend    <- picks up new model.pkl without full rebuild

--- Check disk space (important for t2.micro) ---

  df -h                             <- disk usage
  docker system prune -f            <- remove unused Docker images (frees space)

--- Check memory ---

  free -h                           <- RAM usage

---

## FULL SETUP CHECKLIST

Print this and check each box as you complete it:

LOCAL SETUP
  [ ] Python 3.11 installed
  [ ] Node.js 18 installed
  [ ] Docker Desktop installed
  [ ] creditcard.csv downloaded to ml/data/
  [ ] pip install -r requirements.txt done
  [ ] python ml/src/train.py run -> model.pkl exists
  [ ] python ml/src/evaluate.py run -> evaluation_results.json exists
  [ ] Local test: uvicorn + npm run dev -> http://localhost:5173 works

AWS EC2 SETUP
  [ ] AWS account created
  [ ] EC2 instance launched (Ubuntu 22.04, t2.micro)
  [ ] Security group: ports 22, 80, 443, 5000, 8000 open
  [ ] .pem key file downloaded and saved safely
  [ ] SSH connection to EC2 works
  [ ] setup_ec2.sh copied to EC2 and run
  [ ] Logged out and back in (docker group)
  [ ] docker --version works without sudo on EC2
  [ ] Elastic IP allocated and associated with instance
  [ ] Elastic IP noted down

PROJECT DEPLOYMENT
  [ ] Code pushed to GitHub (main branch)
  [ ] git clone done on EC2 at ~/predictiq
  [ ] model.pkl uploaded to EC2:~/predictiq/ml/models/
  [ ] preprocessor.pkl uploaded
  [ ] metrics.json uploaded
  [ ] evaluation_results.json uploaded
  [ ] .env file verified on EC2 (DB_URL correct)
  [ ] docker-compose up -d --build run on EC2
  [ ] docker-compose ps shows all 4 containers "Up"
  [ ] http://YOUR_ELASTIC_IP loads the dashboard

CI/CD PIPELINE
  [ ] EC2_HOST secret added to GitHub (Elastic IP)
  [ ] EC2_USER secret added (ubuntu)
  [ ] EC2_SSH_KEY secret added (full .pem file content)
  [ ] Test push made to main branch
  [ ] GitHub Actions -> green checkmark
  [ ] Website shows the change

---

*Written for PredictIQ project by Sasidharan.*
*Every click, every command, every file path is specific to your project.*
