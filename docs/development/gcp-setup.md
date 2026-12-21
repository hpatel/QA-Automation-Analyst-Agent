# QA Agent Platform - GCP/GKE Development Setup

## Overview

This document describes how to set up the Google Cloud Platform (GCP) development environment for the QA Agent Platform. The goal is to run all platform services in GCP while keeping local development lightweight.

## Prerequisites

- Google Cloud account with billing enabled
- `gcloud` CLI installed and authenticated
- `kubectl` installed
- `helm` installed (for Temporal, if self-hosted)
- Docker installed
- `uv` installed (for Python dependency management)

## GCP Project Setup

### 1. Create/Select Project

```bash
# Set project ID (already created: qa-analyst-agent-517400)
export PROJECT_ID=qa-analyst-agent-517400
gcloud config set project $PROJECT_ID

# Enable required APIs
gcloud services enable \
    container.googleapis.com \
    sqladmin.googleapis.com \
    pubsub.googleapis.com \
    storage.googleapis.com \
    secretmanager.googleapis.com \
    logging.googleapis.com \
    monitoring.googleapis.com \
    cloudbuild.googleapis.com \
    artifactregistry.googleapis.com \
    run.googleapis.com \
    vpcaccess.googleapis.com
```

### 2. Set Up Service Accounts

```bash
# Create service account for GKE workloads
gcloud iam service-accounts create qa-agent-workload \
    --display-name="QA Agent Workload Identity" \
    --project=$PROJECT_ID

# Grant necessary roles
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/cloudsql.client"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/pubsub.publisher"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/pubsub.subscriber"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/storage.objectAdmin"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/secretmanager.secretAccessor"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/logging.logWriter"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/monitoring.metricWriter"
```

### 3. Create Artifact Registry Repository

```bash
# Create Docker repository
gcloud artifacts repositories create qa-agent-docker \
    --repository-format=docker \
    --location=us-central1 \
    --description="QA Agent Docker images"

# Configure Docker authentication
gcloud auth configure-docker us-central1-docker.pkg.dev
```

## Cloud SQL (PostgreSQL) Setup

### 1. Create Instance

```bash
# Create PostgreSQL 16 instance
gcloud sql instances create qa-agent-db \
    --database-version=POSTGRES_16 \
    --tier=db-f1-micro \
    --region=us-central1 \
    --network=default \
    --no-assign-ip \
    --enable-google-private-path \
    --project=$PROJECT_ID

# Set root password
gcloud sql users set-password postgres \
    --instance=qa-agent-db \
    --password=<secure-password> \
    --project=$PROJECT_ID
```

### 2. Create Database and User

```bash
# Create database
gcloud sql databases create qa_agent \
    --instance=qa-agent-db \
    --project=$PROJECT_ID

# Create application user
gcloud sql users create qa_agent_user \
    --instance=qa-agent-db \
    --password=<secure-password> \
    --project=$PROJECT_ID
```

### 3. Configure Private IP (for GKE access)

```bash
# Get the private IP
gcloud sql instances describe qa-agent-db \
    --project=$PROJECT_ID \
    --format="value(ipAddresses[0].ipAddress)"
```

## Pub/Sub Setup

### 1. Create Topics

```bash
# Issues topic
gcloud pubsub topics create qa-agent-issues \
    --project=$PROJECT_ID

# Workflows topic
gcloud pubsub topics create qa-agent-workflows \
    --project=$PROJECT_ID
```

### 2. Create Subscriptions

```bash
# Worker subscription for issues
gcloud pubsub subscriptions create qa-agent-worker-sub \
    --topic=qa-agent-issues \
    --ack-deadline=600 \
    --message-retention-duration=7d \
    --project=$PROJECT_ID

# Dead letter topic
gcloud pubsub topics create qa-agent-issues-dlq \
    --project=$PROJECT_ID

# Update subscription with dead letter policy
gcloud pubsub subscriptions update qa-agent-worker-sub \
    --dead-letter-topic=qa-agent-issues-dlq \
    --max-delivery-attempts=5 \
    --project=$PROJECT_ID
```

## Cloud Storage Setup

### 1. Create Buckets

```bash
# Artifacts bucket
gcloud storage buckets create gs://qa-agent-artifacts-bucket \
    --project=$PROJECT_ID \
    --location=us-central1 \
    --uniform-bucket-level-access

# Test results bucket
gcloud storage buckets create gs://qa-agent-test-results-bucket \
    --project=$PROJECT_ID \
    --location=us-central1 \
    --uniform-bucket-level-access

# Set lifecycle rules (optional)
cat > lifecycle.json <<EOF
{
  "lifecycle": {
    "rule": [
      {
        "action": {"type": "Delete"},
        "condition": {"age": 90}
      }
    ]
  }
}
EOF

gcloud storage buckets update gs://qa-agent-test-results --lifecycle-file=lifecycle.json
```

## Secret Manager Setup

### 1. Create Secrets

```bash
# Database password
echo -n "<db-password>" | gcloud secrets create db-password \
    --data-file=- \
    --project=$PROJECT_ID

# Slack tokens
echo -n "<slack-bot-token>" | gcloud secrets create slack-bot-token \
    --data-file=- \
    --project=$PROJECT_ID

echo -n "<slack-signing-secret>" | gcloud secrets create slack-signing-secret \
    --data-file=- \
    --project=$PROJECT_ID

echo -n "<slack-app-token>" | gcloud secrets create slack-app-token \
    --data-file=- \
    --project=$PROJECT_ID

# Jira credentials
echo -n "<jira-api-token>" | gcloud secrets create jira-api-token \
    --data-file=- \
    --project=$PROJECT_ID

# GitHub token
echo -n "<github-token>" | gcloud secrets create github-token \
    --data-file=- \
    --project=$PROJECT_ID

# Confluence token
echo -n "<confluence-api-token>" | gcloud secrets create confluence-api-token \
    --data-file=- \
    --project=$PROJECT_ID

# Pinecone API key
echo -n "<pinecone-api-key>" | gcloud secrets create pinecone-api-key \
    --data-file=- \
    --project=$PROJECT_ID

# Google API key (Gemini)
echo -n "<google-api-key>" | gcloud secrets create google-api-key \
    --data-file=- \
    --project=$PROJECT_ID

# Temporal Cloud API key
echo -n "<temporal-api-key>" | gcloud secrets create temporal-api-key \
    --data-file=- \
    --project=$PROJECT_ID

# Langfuse keys
echo -n "<langfuse-public-key>" | gcloud secrets create langfuse-public-key \
    --data-file=- \
    --project=$PROJECT_ID

echo -n "<langfuse-secret-key>" | gcloud secrets create langfuse-secret-key \
    --data-file=- \
    --project=$PROJECT_ID
```

### 2. Grant Access to Workload Identity

```bash
# Grant secret accessor role
for secret in db-password slack-bot-token slack-signing-secret slack-app-token \
    jira-api-token github-token confluence-api-token pinecone-api-key \
    google-api-key temporal-api-key langfuse-public-key langfuse-secret-key; do
    gcloud secrets add-iam-policy-binding $secret \
        --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
        --role="roles/secretmanager.secretAccessor" \
        --project=$PROJECT_ID
done
```

## GKE Cluster Setup (Autopilot)

### 1. Create Autopilot Cluster

```bash
# Create Autopilot cluster
gcloud container clusters create-auto qa-agent-dev \
    --region=us-central1 \
    --project=$PROJECT_ID \
    --release-channel=regular \
    --network=default \
    --subnetwork=default \
    --cluster-ipv4-cidr=/17 \
    --services-ipv4-cidr=/22

# Get credentials
gcloud container clusters get-credentials qa-agent-dev \
    --region=us-central1 \
    --project=$PROJECT_ID
```

### 2. Configure Workload Identity

```bash
# Enable Workload Identity on cluster (already enabled by default in Autopilot)
# Create Kubernetes service account
kubectl create serviceaccount qa-agent-workload \
    --namespace=default

# Annotate with GCP service account
kubectl annotate serviceaccount qa-agent-workload \
    iam.gke.io/gcp-service-account=qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com \
    --namespace=default
```

### 3. Create Namespaces

```bash
kubectl create namespace qa-agent
kubectl create namespace monitoring
```

### 4. Install Secrets Store CSI Driver (for Secret Manager)

```bash
# Add Helm repo
helm repo add secrets-store-csi-driver https://kubernetes-sigs.github.io/secrets-store-csi-driver/charts
helm repo update

# Install
helm install csi-secrets-store secrets-store-csi-driver/secrets-store-csi-driver \
    --namespace kube-system \
    --set syncSecret.enabled=true \
    --set enableSecretRotation=true

# Install GCP provider
helm repo add gcp-secrets-store https://googlecloudplatform.github.io/secrets-store-csi-driver-provider-gcp/charts
helm repo update

helm install gcp-secrets-store gcp-secrets-store/gcp-secrets-store-csi-driver \
    --namespace kube-system
```

## Temporal Cloud Setup

### 1. Create Temporal Cloud Account

1. Sign up at https://cloud.temporal.io
2. Create a namespace: `qa-agent-dev`
3. Generate API key
4. Note the address (e.g., `your-account.tmprl.cloud:7233`)

### 2. Store Credentials in Secret Manager

```bash
# Already done above with temporal-api-key secret
```

### 3. Configure TLS (if required)

Temporal Cloud requires mTLS. Download certificates and store in Secret Manager:

```bash
# Store cert and key as secrets
gcloud secrets create temporal-tls-cert --data-file=tls.crt --project=$PROJECT_ID
gcloud secrets create temporal-tls-key --data-file=tls.key --project=$PROJECT_ID
```

## Pinecone Setup

### 1. Create Pinecone Index

1. Sign up at https://pinecone.io
2. Create project in `us-central1-gcp` region
3. Create index: `qa-agent-knowledge`
   - Dimensions: 768 (for Gemini embeddings)
   - Metric: cosine
   - Pod type: starter (for dev) or p1.x1 (for prod)
4. Get API key

### 2. Store API Key

```bash
# Already done above with pinecone-api-key secret
```

## GitHub Actions Deployment Setup

### 1. Create GitHub Service Account

```bash
# Create service account for GitHub Actions
gcloud iam service-accounts create github-actions \
    --display-name="GitHub Actions Deployer" \
    --project=$PROJECT_ID

# Grant roles
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:github-actions@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/artifactregistry.writer"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:github-actions@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/cloudbuild.builds.builder"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:github-actions@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/container.developer"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:github-actions@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/iam.serviceAccountUser"
```

### 2. Create Workload Identity Pool for GitHub

```bash
# Create workload identity pool
gcloud iam workload-identity-pools create github-actions-pool \
    --location=global \
    --display-name="GitHub Actions Pool" \
    --project=$PROJECT_ID

# Create provider
gcloud iam workload-identity-pools providers create-oidc github-provider \
    --location=global \
    --workload-identity-pool=github-actions-pool \
    --display-name="GitHub Provider" \
    --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --project=$PROJECT_ID

# Allow GitHub repo to impersonate service account
gcloud iam service-accounts add-iam-policy-binding github-actions@$PROJECT_ID.iam.gserviceaccount.com \
    --role="roles/iam.workloadIdentityUser" \
    --member="principalSet://iam.googleapis.com/projects/$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')/locations/global/workloadIdentityPools/github-actions-pool/attribute.repository/hpatel/QA-Automation-Analyst-Agent" \
    --project=$PROJECT_ID
```

### 3. Configure GitHub Repository Secrets

Add these secrets to GitHub repository (Settings → Secrets → Actions):

| Secret Name | Value |
|-------------|-------|
| `GCP_PROJECT_ID` | `qa-analyst-agent-517400` |
| `GCP_REGION` | `us-central1` |
| `WIF_PROVIDER` | `projects/<project-number>/locations/global/workloadIdentityPools/github-actions-pool/providers/github-provider` |
| `WIF_SERVICE_ACCOUNT` | `github-actions@qa-analyst-agent-517400.iam.gserviceaccount.com` |
| `ARTIFACT_REGISTRY` | `us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker` |

## Local Development Setup

### 1. Authenticate with GCP

```bash
# Login
gcloud auth login
gcloud auth application-default login

# Set project
gcloud config set project qa-analyst-agent-517400
```

### 2. Connect to GKE

```bash
gcloud container clusters get-credentials qa-agent-dev \
    --region=us-central1 \
    --project=qa-analyst-agent-517400
```

### 3. Run Local Services with Cloud Dependencies

Option A: Use docker-compose with emulators (recommended for fast iteration)
```bash
docker-compose up -d
```

Option B: Port-forward to cloud services
```bash
# Cloud SQL Proxy
cloud-sql-proxy qa-analyst-agent-517400:us-central1:qa-agent-db --port=5432

# Pub/Sub Emulator (local)
gcloud beta emulators pubsub start --project=qa-analyst-agent-517400-dev --host-port=localhost:8085
export PUBSUB_EMULATOR_HOST=localhost:8085

# GCS Emulator (local)
docker run -p 4443:4443 fsouza/fake-gcs-server
export GCS_EMULATOR_HOST=localhost:4443
```

### 4. Run Application Locally

```bash
# Install dependencies
uv sync --all-extras

# Run API
uv run python -m qa_agent.api.main

# Run Worker (in separate terminal)
uv run python -m qa_agent.workers.main
```

## Deployment to GKE

### 1. Build and Push Images

```bash
# Build API image
docker build -f Dockerfile.api -t us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-api:v0.1.0 .

# Build Worker image
docker build -f Dockerfile.worker -t us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-worker:v0.1.0 .

# Push
docker push us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-api:v0.1.0
docker push us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-worker:v0.1.0
```

### 2. Deploy with kubectl

```bash
# Create namespace
kubectl apply -f k8s/namespace.yaml

# Create secrets from Secret Manager (using CSI driver)
kubectl apply -f k8s/secret-provider-class.yaml

# Deploy API
kubectl apply -f k8s/api-deployment.yaml

# Deploy Worker
kubectl apply -f k8s/worker-deployment.yaml

# Deploy ingress (if needed)
kubectl apply -f k8s/ingress.yaml
```

### 3. Kubernetes Manifests (create in k8s/ directory)

```yaml
# k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: qa-agent
  labels:
    name: qa-agent
```

```yaml
# k8s/secret-provider-class.yaml
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: qa-agent-secrets
  namespace: qa-agent
spec:
  provider: gke
  parameters:
    projectID: qa-analyst-agent-517400
    secrets: |
      - resourceName: "projects/qa-analyst-agent-517400/secrets/db-password/versions/latest"
        fileName: "db-password"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/slack-bot-token/versions/latest"
        fileName: "slack-bot-token"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/slack-signing-secret/versions/latest"
        fileName: "slack-signing-secret"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/slack-app-token/versions/latest"
        fileName: "slack-app-token"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/jira-api-token/versions/latest"
        fileName: "jira-api-token"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/github-token/versions/latest"
        fileName: "github-token"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/confluence-api-token/versions/latest"
        fileName: "confluence-api-token"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/pinecone-api-key/versions/latest"
        fileName: "pinecone-api-key"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/google-api-key/versions/latest"
        fileName: "google-api-key"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/temporal-api-key/versions/latest"
        fileName: "temporal-api-key"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/temporal-tls-cert/versions/latest"
        fileName: "temporal-tls.crt"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/temporal-tls-key/versions/latest"
        fileName: "temporal-tls.key"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/langfuse-public-key/versions/latest"
        fileName: "langfuse-public-key"
      - resourceName: "projects/qa-analyst-agent-517400/secrets/langfuse-secret-key/versions/latest"
        fileName: "langfuse-secret-key"
  secretObjects:
    - secretName: qa-agent-secrets
      type: Opaque
      data:
        - objectName: db-password
          key: DB_PASSWORD
        - objectName: slack-bot-token
          key: SLACK_BOT_TOKEN
        - objectName: slack-signing-secret
          key: SLACK_SIGNING_SECRET
        - objectName: slack-app-token
          key: SLACK_APP_TOKEN
        - objectName: jira-api-token
          key: JIRA_API_TOKEN
        - objectName: github-token
          key: GITHUB_TOKEN
        - objectName: confluence-api-token
          key: CONFLUENCE_API_TOKEN
        - objectName: pinecone-api-key
          key: PINECONE_API_KEY
        - objectName: google-api-key
          key: GOOGLE_API_KEY
        - objectName: temporal-api-key
          key: TEMPORAL_API_KEY
        - objectName: temporal-tls.crt
          key: TEMPORAL_TLS_CERT
        - objectName: temporal-tls.key
          key: TEMPORAL_TLS_KEY
        - objectName: langfuse-public-key
          key: LANGFUSE_PUBLIC_KEY
        - objectName: langfuse-secret-key
          key: LANGFUSE_SECRET_KEY
```

```yaml
# k8s/api-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: qa-agent-api
  namespace: qa-agent
  labels:
    app: qa-agent-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: qa-agent-api
  template:
    metadata:
      labels:
        app: qa-agent-api
      annotations:
        # Reload pods when secrets change
        secrets-store.csi.k8s.io/reload: "true"
    spec:
      serviceAccountName: qa-agent-workload
      containers:
        - name: api
          image: us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-api:v0.1.0
          ports:
            - containerPort: 8080
          env:
            - name: APP_ENV
              value: "production"
            - name: TEMPORAL__ADDRESS
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: TEMPORAL__ADDRESS
            - name: TEMPORAL__NAMESPACE
              value: "qa-agent-dev"
            - name: TEMPORAL__API_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: TEMPORAL__API_KEY
            - name: TEMPORAL__TLS_CERT_PATH
              value: "/secrets/temporal-tls.crt"
            - name: TEMPORAL__TLS_KEY_PATH
              value: "/secrets/temporal-tls.key"
            - name: DB_HOST
              value: "/cloudsql/qa-analyst-agent-517400:us-central1:qa-agent-db"
            - name: DB_PORT
              value: "5432"
            - name: DB_NAME
              value: "qa_agent"
            - name: DB_USER
              value: "qa_agent_user"
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: DB_PASSWORD
            - name: PUBSUB_PROJECT_ID
              value: "qa-analyst-agent-517400"
            - name: GCS_BUCKET_ARTIFACTS
              value: "qa-agent-artifacts"
            - name: GCS_BUCKET_TEST_RESULTS
              value: "qa-agent-test-results"
            - name: PINECONE_API_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: PINECONE_API_KEY
            - name: PINECONE_ENVIRONMENT
              value: "us-central1-gcp"
            - name: PINECONE_INDEX_NAME
              value: "qa-agent-knowledge"
            - name: GOOGLE_API_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: GOOGLE_API_KEY
            - name: SLACK_BOT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: SLACK_BOT_TOKEN
            - name: SLACK_SIGNING_SECRET
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: SLACK_SIGNING_SECRET
            - name: SLACK_APP_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: SLACK_APP_TOKEN
            - name: JIRA_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: JIRA_API_TOKEN
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: GITHUB_TOKEN
            - name: CONFLUENCE_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: CONFLUENCE_API_TOKEN
            - name: LANGFUSE_PUBLIC_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: LANGFUSE_PUBLIC_KEY
            - name: LANGFUSE_SECRET_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: LANGFUSE_SECRET_KEY
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: "https://otel-collector:4317"
          volumeMounts:
            - name: secrets
              mountPath: "/secrets"
              readOnly: true
            - name: cloudsql
              mountPath: "/cloudsql"
          resources:
            requests:
              memory: "512Mi"
              cpu: "250m"
            limits:
              memory: "1Gi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 30
          readinessProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
      volumes:
        - name: secrets
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: qa-agent-secrets
        - name: cloudsql
          emptyDir: {}
      # Cloud SQL Proxy sidecar
      - name: cloudsql-proxy
        image: gcr.io/cloud-sql-connectors/cloud-sql-proxy:2.8.0
        args:
          - "--structured-logs"
          - "--port=5432"
          - "qa-analyst-agent-517400:us-central1:qa-agent-db"
        volumeMounts:
          - name: cloudsql
            mountPath: "/cloudsql"
        resources:
          requests:
            memory: "64Mi"
            cpu: "50m"
---
apiVersion: v1
kind: Service
metadata:
  name: qa-agent-api
  namespace: qa-agent
spec:
  selector:
    app: qa-agent-api
  ports:
    - port: 80
      targetPort: 8080
  type: ClusterIP
```

```yaml
# k8s/worker-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: qa-agent-worker
  namespace: qa-agent
  labels:
    app: qa-agent-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: qa-agent-worker
  template:
    metadata:
      labels:
        app: qa-agent-worker
      annotations:
        secrets-store.csi.k8s.io/reload: "true"
    spec:
      serviceAccountName: qa-agent-workload
      containers:
        - name: worker
          image: us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-worker:v0.1.0
          env:
            - name: APP_ENV
              value: "production"
            - name: TEMPORAL__ADDRESS
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: TEMPORAL__ADDRESS
            - name: TEMPORAL__NAMESPACE
              value: "qa-agent-dev"
            - name: TEMPORAL__API_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: TEMPORAL__API_KEY
            - name: TEMPORAL__TLS_CERT_PATH
              value: "/secrets/temporal-tls.crt"
            - name: TEMPORAL__TLS_KEY_PATH
              value: "/secrets/temporal-tls.key"
            - name: DB_HOST
              value: "/cloudsql/qa-analyst-agent-517400:us-central1:qa-agent-db"
            - name: DB_PORT
              value: "5432"
            - name: DB_NAME
              value: "qa_agent"
            - name: DB_USER
              value: "qa_agent_user"
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: DB_PASSWORD
            - name: PUBSUB_PROJECT_ID
              value: "qa-analyst-agent-517400"
            - name: GCS_BUCKET_ARTIFACTS
              value: "qa-agent-artifacts"
            - name: GCS_BUCKET_TEST_RESULTS
              value: "qa-agent-test-results"
            - name: PINECONE_API_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: PINECONE_API_KEY
            - name: PINECONE_ENVIRONMENT
              value: "us-central1-gcp"
            - name: PINECONE_INDEX_NAME
              value: "qa-agent-knowledge"
            - name: GOOGLE_API_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: GOOGLE_API_KEY
            - name: SLACK_BOT_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: SLACK_BOT_TOKEN
            - name: SLACK_SIGNING_SECRET
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: SLACK_SIGNING_SECRET
            - name: SLACK_APP_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: SLACK_APP_TOKEN
            - name: JIRA_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: JIRA_API_TOKEN
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: GITHUB_TOKEN
            - name: CONFLUENCE_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: CONFLUENCE_API_TOKEN
            - name: LANGFUSE_PUBLIC_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: LANGFUSE_PUBLIC_KEY
            - name: LANGFUSE_SECRET_KEY
              valueFrom:
                secretKeyRef:
                  name: qa-agent-secrets
                  key: LANGFUSE_SECRET_KEY
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: "https://otel-collector:4317"
            - name: PLAYWRIGHT_BROWSERS_PATH
              value: "/ms-playwright"
          volumeMounts:
            - name: secrets
              mountPath: "/secrets"
              readOnly: true
            - name: cloudsql
              mountPath: "/cloudsql"
          resources:
            requests:
              memory: "1Gi"
              cpu: "500m"
            limits:
              memory: "2Gi"
              cpu: "1000m"
      volumes:
        - name: secrets
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: qa-agent-secrets
        - name: cloudsql
          emptyDir: {}
      # Cloud SQL Proxy sidecar
      - name: cloudsql-proxy
        image: gcr.io/cloud-sql-connectors/cloud-sql-proxy:2.8.0
        args:
          - "--structured-logs"
          - "--port=5432"
          - "qa-analyst-agent-517400:us-central1:qa-agent-db"
        volumeMounts:
          - name: cloudsql
            mountPath: "/cloudsql"
        resources:
          requests:
            memory: "64Mi"
            cpu: "50m"
```

## Monitoring and Observability

### 1. Deploy OpenTelemetry Collector

```bash
# Add Helm repo
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update

# Install
helm install otel-collector open-telemetry/opentelemetry-collector \
    --namespace monitoring \
    --set mode=daemonset \
    --set config.exporters.otlp.endpoint="https://your-otel-endpoint:4317" \
    --set config.exporters.otlp.headers.authorization="Bearer <token>"
```

### 2. Configure Cloud Logging/Monitoring

GKE Autopilot automatically sends logs to Cloud Logging. For custom metrics:

```bash
# Enable custom metrics
gcloud services enable monitoring.googleapis.com
```

## Cost Optimization

### Development Environment
- Use `db-f1-micro` for Cloud SQL (~$7/month)
- Use Autopilot GKE (pay per pod)
- Use starter Pinecone pod (~$70/month) or local mock
- Use Temporal Cloud dev namespace (free tier)
- Stop GKE cluster when not in use: `gcloud container clusters resize qa-agent-dev --node-pool=default-pool --num-nodes=0 --region=us-central1`

### Production Environment
- Use appropriate Cloud SQL tier
- Use GKE Standard with autoscaling
- Use production Pinecone pods
- Use Temporal Cloud production namespace

## Troubleshooting

### Common Issues

1. **Workload Identity not working**
   - Verify service account annotation on KSA
   - Check IAM policy binding on GSA
   - Ensure GKE cluster has Workload Identity enabled

2. **Cloud SQL connection failed**
   - Verify private IP configuration
   - Check Cloud SQL Proxy sidecar logs
   - Verify VPC peering / private service connect

3. **Secret Manager access denied**
   - Verify secret accessor role on workload identity
   - Check SecretProviderClass configuration
   - Verify CSI driver pods are running

4. **Temporal connection failed**
   - Verify TLS certificates
   - Check namespace and API key
   - Verify network connectivity from GKE

5. **Pub/Sub messages not received**
   - Check subscription exists and is active
   - Verify ack deadline
   - Check dead letter queue

### Useful Commands

```bash
# Check pod logs
kubectl logs -n qa-agent -l app=qa-agent-api -c api
kubectl logs -n qa-agent -l app=qa-agent-worker -c worker

# Check CSI driver
kubectl logs -n kube-system -l app=csi-secrets-store

# Check Cloud SQL Proxy
kubectl logs -n qa-agent -l app=qa-agent-api -c cloudsql-proxy

# Describe resources
kubectl describe pod -n qa-agent -l app=qa-agent-api
kubectl describe secretproviderclass -n qa-agent qa-agent-secrets

# Test connectivity
kubectl exec -n qa-agent -it <pod-name> -c api -- curl http://localhost:8080/health
```