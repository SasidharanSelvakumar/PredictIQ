# 🛡️ PredictIQ — Real-Time Credit Card Fraud Detection

> ML-powered fraud detection system with a React dashboard, FastAPI backend, XGBoost model, MLflow experiment tracking, and one-command Docker deployment.

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-1.x-F7931E?style=flat-square&logo=scikit-learn&logoColor=white)](https://scikit-learn.org)
[![XGBoost](https://img.shields.io/badge/XGBoost-latest-006400?style=flat-square)](https://xgboost.readthedocs.io)
[![MLflow](https://img.shields.io/badge/MLflow-tracked-0194E2?style=flat-square&logo=mlflow&logoColor=white)](https://mlflow.org)
[![Docker](https://img.shields.io/badge/Docker-compose-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)
[![AWS](https://img.shields.io/badge/AWS-EC2-FF9900?style=flat-square&logo=amazonaws&logoColor=white)](https://aws.amazon.com/ec2/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)

---

## 🌐 Live Demo

**[https://your-ec2-ip](https://your-ec2-ip)** ← replace with your EC2 Elastic IP after deployment

---

## ✨ Features

- 🔍 **Real-time fraud prediction** — submit a transaction, get an instant verdict with probability score and risk level
- 📊 **Interactive dashboard** — ROC curve, confusion matrix, and 5 model performance metrics visualized with Recharts
- 🤖 **XGBoost model** — trained on 284,807 real transactions from the Kaggle Credit Card Fraud dataset, tracked with MLflow
- 📋 **Prediction history** — every prediction saved to PostgreSQL and viewable with filters
- 🧪 **Batch predictions** — score multiple transactions in a single API call
- 🧬 **MLflow experiment tracking** — compare Logistic Regression, Random Forest, and XGBoost runs side-by-side
- 🐳 **One-command deployment** — `docker-compose up --build` starts all 4 services
- ☁️ **AWS-ready** — GitHub Actions CI/CD pipeline auto-deploys to EC2 on every push to `main`

---

## 🏗️ Architecture

```
                         ┌─────────────────────────────────┐
                         │         User's Browser           │
                         └──────────────┬──────────────────┘
                                        │ HTTP :80
                         ┌──────────────▼──────────────────┐
                         │          nginx (Docker)          │
                         │  • Serves React SPA (dist/)     │
                         │  • Proxies /api/* → backend:8000│
                         │  • Proxies /mlflow/* → mlflow:5000│
                         └────┬─────────────────┬──────────┘
                              │                 │
              ┌───────────────▼───┐   ┌─────────▼──────────┐
              │  FastAPI Backend  │   │   MLflow Server     │
              │  (Python 3.11)    │   │  (Experiment UI)    │
              │  • /predict       │   │  Port 5000          │
              │  • /batch-predict │   └────────────────────┘
              │  • /model-info    │
              │  • /predictions   │
              │  • /health        │
              └──────┬────────────┘
                     │                    ┌──────────────────┐
              ┌──────▼────────┐           │   ML Pipeline    │
              │  PostgreSQL   │           │ (Python scripts) │
              │  (predictions │           │  preprocess.py   │
              │   audit log)  │           │  train.py        │
              └───────────────┘           │  evaluate.py     │
                                          │  predict.py      │
                                          └──────────────────┘
                                                   │
                                          ┌────────▼─────────┐
                                          │  ml/models/       │
                                          │  model.pkl        │
                                          │  preprocessor.pkl │
                                          │  metrics.json     │
                                          └──────────────────┘
```

---

## 📈 ML Model Performance

Results on held-out test set (15% of 284,807 transactions, never seen during training):

| Model               | Accuracy | Precision | Recall | F1     | ROC-AUC |
|---------------------|----------|-----------|--------|--------|---------|
| Logistic Regression | —        | —         | —      | —      | —       |
| Random Forest       | —        | —         | —      | —      | —       |
| **XGBoost** ✅      | —        | —         | —      | —      | —       |

> Fill in values after running `python ml/src/train.py`. XGBoost typically achieves ROC-AUC > 0.97 on this dataset.

**Why Recall matters most**: Missing a fraud (False Negative) means real financial loss. We optimize for high Recall even at the cost of some Precision.

---

## 🛠️ Tech Stack

| Layer              | Technology                                              |
|--------------------|---------------------------------------------------------|
| **ML Model**       | XGBoost, scikit-learn, imbalanced-learn (SMOTE)         |
| **Experiment Tracking** | MLflow with SQLite backend                         |
| **Backend API**    | FastAPI, Pydantic, SQLAlchemy, uvicorn                  |
| **Database**       | PostgreSQL (production), SQLite (local dev fallback)    |
| **Frontend**       | React 19, Recharts, Vite                                |
| **Proxy / Serve**  | nginx (reverse proxy + static file server)              |
| **Containerization** | Docker, Docker Compose                                |
| **CI/CD**          | GitHub Actions                                          |
| **Cloud**          | AWS EC2 (Ubuntu 22.04), Elastic IP                      |
| **Data**           | Kaggle Credit Card Fraud Detection (284,807 transactions)|

---

## 🚀 Quick Start — Local Development

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/predictiq.git
cd predictiq
```

### 2. Set up Python environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Download the dataset

Download `creditcard.csv` from [Kaggle](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) and place it at:

```
ml/data/creditcard.csv
```

### 4. Train the model

```bash
python ml/src/train.py
```

This trains 3 models, picks the best by ROC-AUC, saves `ml/models/model.pkl`, `ml/models/preprocessor.pkl`, and `ml/models/metrics.json`.

### 5. Generate evaluation data (optional but recommended)

```bash
python ml/src/evaluate.py
```

Saves `ml/models/evaluation_results.json` — required for the ROC curve and confusion matrix charts.

### 6. Start the backend

```bash
uvicorn backend.main:app --reload --port 8000
```

API docs available at: [http://localhost:8000/docs](http://localhost:8000/docs)

### 7. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend available at: [http://localhost:5173](http://localhost:5173)

> The Vite dev server proxies `/api/*` → `localhost:8000` automatically.

---

## 🐳 Docker — Full Stack

Run the entire application (nginx + FastAPI + PostgreSQL + MLflow) with one command:

```bash
# Copy and configure environment variables
cp .env.example .env
# Edit .env if needed (default values work out of the box for Docker)

# Build and start all services
docker-compose up --build

# Run in background (detached mode)
docker-compose up -d --build
```

| Service   | URL                          | Description                     |
|-----------|------------------------------|---------------------------------|
| Frontend  | http://localhost             | React dashboard via nginx       |
| API docs  | http://localhost/api/docs    | FastAPI Swagger UI              |
| MLflow UI | http://localhost/mlflow/     | Experiment tracking dashboard   |
| FastAPI   | http://localhost:8000        | Direct API access (dev/debug)   |

```bash
# View logs
docker-compose logs -f

# Stop everything
docker-compose down

# Stop and remove volumes (WARNING: deletes all predictions)
docker-compose down -v
```

---

## ☁️ AWS Deployment

See the full step-by-step guide: **[AWS_SETUP_GUIDE.md](AWS_SETUP_GUIDE.md)**

**Summary:**
1. Launch EC2 Ubuntu 22.04 instance (t2.micro free tier)
2. Run `setup_ec2.sh` to install Docker
3. Clone repo and run `docker-compose up -d --build`
4. Assign an Elastic IP so your server address never changes
5. Add `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY` to GitHub Secrets
6. Push to `main` — GitHub Actions auto-deploys on every commit

---

## 📡 API Documentation

Base URL: `http://localhost:8000` (local) or `http://your-ec2-ip/api` (production via nginx)

---

### `GET /health`

Health check — verify the API is running and the model is loaded.

**Response:**
```json
{
  "status": "healthy",
  "model": "XGBoost",
  "model_auc": 0.9785,
  "model_recall": 0.8921,
  "api_version": "1.0.0",
  "timestamp": "2026-07-02T10:30:00+00:00"
}
```

---

### `POST /predict`

Predict fraud for a single transaction.

**Request body:**
```json
{
  "Time": 406.0,
  "Amount": 149.62,
  "V1": -1.3598, "V2": -0.0728, "V3": 2.5363, "V4": 1.3782,
  "V5": -0.3383, "V6": 0.4624, "V7": 0.2396, "V8": 0.0987,
  "V9": 0.3638, "V10": 0.0908, "V11": -0.5516, "V12": -0.6178,
  "V13": -0.9914, "V14": -0.3112, "V15": 1.4682, "V16": -0.4704,
  "V17": 0.2080, "V18": 0.0258, "V19": 0.4040, "V20": 0.2514,
  "V21": -0.0183, "V22": 0.2778, "V23": -0.1105, "V24": 0.0669,
  "V25": 0.1285, "V26": -0.1891, "V27": 0.1336, "V28": -0.0211
}
```

**Response:**
```json
{
  "prediction": "Fraud",
  "probability": 0.9997,
  "risk_level": "High",
  "confidence": "High",
  "timestamp": "2026-07-02T10:30:00+00:00"
}
```

---

### `POST /batch-predict`

Predict fraud for multiple transactions in one request.

**Request body:**
```json
{
  "transactions": [
    { "Time": 406.0, "Amount": 149.62, "V1": -1.3598, ... },
    { "Time": 50000, "Amount": 25.00,  "V1": 0.1,     ... }
  ]
}
```

**Response:**
```json
{
  "predictions": [
    { "prediction": "Fraud",      "probability": 0.9997, "risk_level": "High",   "confidence": "High",   "timestamp": "..." },
    { "prediction": "Legitimate", "probability": 0.0012, "risk_level": "Low",    "confidence": "High",   "timestamp": "..." }
  ],
  "total": 2,
  "fraud_count": 1
}
```

---

### `GET /model-info`

Returns model metrics and chart data for the dashboard.

**Response includes:** `model_name`, `accuracy`, `precision`, `recall`, `f1`, `roc_auc`, `training_date`, `dataset_size`, `roc_curve` (fpr/tpr arrays), `confusion_matrix` (TP/TN/FP/FN), `feature_importance` (top 15 features).

---

### `GET /predictions`

Retrieve recent prediction history from the database.

**Query parameters:**
- `limit` (int, default 100, max 1000) — number of records to return
- `prediction_type` (string, optional) — `"Fraud"` or `"Legitimate"`

**Response:**
```json
{
  "total": 47,
  "predictions": [
    {
      "id": 47,
      "input_features": { "Time": 406.0, "Amount": 149.62, ... },
      "prediction": "Fraud",
      "probability": 0.9997,
      "risk_level": "High",
      "confidence": "High",
      "timestamp": "2026-07-02T10:30:00"
    }
  ],
  "filter": null,
  "limit": 100
}
```

---

## 📁 Project Structure

```
predictiq/
├── .env                          # Environment variables (DB_URL, MLflow URI, AWS keys)
├── .github/
│   └── workflows/
│       └── deploy.yml            # GitHub Actions CI/CD pipeline
├── docker-compose.yml            # Orchestrates all 4 Docker services
├── nginx.conf                    # Reverse proxy config (API routing + SPA fallback)
├── requirements.txt              # Python dependencies
├── setup_ec2.sh                  # One-time EC2 server setup script
├── AWS_SETUP_GUIDE.md            # Step-by-step AWS deployment guide
├── README.md                     # This file
│
├── ml/
│   ├── data/
│   │   └── creditcard.csv        # Kaggle dataset (284,807 transactions)
│   ├── models/
│   │   ├── model.pkl             # Trained XGBoost model (saved by train.py)
│   │   ├── preprocessor.pkl      # Fitted StandardScaler (saved by train.py)
│   │   ├── metrics.json          # Model performance metrics (JSON)
│   │   ├── evaluation_results.json # ROC curve + confusion matrix data
│   │   └── *.png                 # Training plots (ROC, confusion matrix, etc.)
│   ├── notebooks/
│   │   └── eda.ipynb             # Exploratory Data Analysis notebook
│   └── src/
│       ├── preprocess.py         # Data loading, scaling, SMOTE, train/val/test split
│       ├── train.py              # Train 3 models, MLflow tracking, save best model
│       ├── evaluate.py           # ROC curve, confusion matrix, feature importance plots
│       └── predict.py            # Production inference (predict_single, predict_batch)
│
├── backend/
│   ├── main.py                   # FastAPI app: routes, CORS, startup, health check
│   ├── schemas.py                # Pydantic input/output validation schemas
│   ├── database.py               # SQLAlchemy ORM model, session management
│   └── Dockerfile                # Backend container (python:3.11-slim + uvicorn)
│
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   └── client.js         # All fetch() calls to the backend API
│   │   ├── components/
│   │   │   ├── MetricsCards.jsx  # Accuracy / Precision / Recall / F1 / AUC cards
│   │   │   ├── RocCurve.jsx      # Recharts LineChart for ROC curve
│   │   │   ├── ConfusionMatrix.jsx # 2×2 matrix with TP/TN/FP/FN visualization
│   │   │   ├── PredictionForm.jsx  # Transaction input form + result card
│   │   │   └── PredictionHistory.jsx # DB history table with filters
│   │   ├── App.jsx               # Root component: state, tabs, data fetching
│   │   └── main.jsx              # React 19 entry point
│   ├── vite.config.js            # Vite config with /api proxy for local dev
│   ├── package.json              # Node dependencies (React 19, Recharts, Vite)
│   └── Dockerfile                # Multi-stage: Node builds → nginx serves
│
└── mlruns/
    └── mlflow.db                 # SQLite database for MLflow experiment history
```

---

## 🎓 What You Learn From This Project

| Concept | Where |
|---------|-------|
| Handling severe class imbalance (0.17% fraud) | `ml/src/preprocess.py` |
| Why SMOTE must be applied after train/test split | `ml/src/preprocess.py` |
| MLflow experiment tracking across multiple model types | `ml/src/train.py` |
| Why ROC-AUC is the right metric for imbalanced data | `ml/src/train.py` |
| Retraining the best model on train+val before final test | `ml/src/train.py` |
| Loading sklearn models once at module import for performance | `ml/src/predict.py` |
| FastAPI Pydantic schema validation and auto-docs | `backend/schemas.py` |
| SQLAlchemy ORM — Python instead of raw SQL | `backend/database.py` |
| Smart SQLite/PostgreSQL fallback in database config | `backend/database.py` |
| Nginx reverse proxy + React SPA routing with try_files | `nginx.conf` |
| Docker multi-stage builds (Node builder → nginx runner) | `frontend/Dockerfile` |
| Docker service networking (service names as hostnames) | `docker-compose.yml` |
| Vite dev proxy to match nginx production routing | `frontend/vite.config.js` |
| Recharts LineChart with numeric X-axis (fpr/tpr) | `RocCurve.jsx` |
| GitHub Actions CI/CD with SSH deployment | `.github/workflows/deploy.yml` |
| AWS EC2 setup, Elastic IPs, security groups | `AWS_SETUP_GUIDE.md` |

---

## 🤝 Contributing

Contributions are welcome! Here's how to get started:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Make your changes and add tests if applicable
4. Run the linter: `cd frontend && npm run lint`
5. Commit with a clear message: `git commit -m "feat: add threshold tuning slider"`
6. Push and open a Pull Request against `main`

**Ideas for contributions:**
- Add a threshold slider to the Predict tab to tune the 0.5 decision boundary
- Add a feature importance chart component using Recharts BarChart
- Implement model retraining via an API endpoint
- Add dark mode to the React dashboard
- Write pytest unit tests for `predict.py` and `evaluate.py`

---

## 📄 License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.

You are free to use, copy, modify, merge, publish, distribute, and sell copies of this software.

---

## 👤 Author

**Sasidharan**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://linkedin.com/in/your-linkedin)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/your-github)

---

<div align="center">
  <sub>Built with ☕ and Python | If this helped you, give it a ⭐</sub>
</div>
