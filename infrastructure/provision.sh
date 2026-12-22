#!/bin/bash
# Provisioning script for QA Agent Platform GCP Infrastructure
# Run this script to set up all required GCP resources

set -euo pipefail

PROJECT_ID="qa-analyst-agent-517400"
REGION="us-central1"
ZONE="us-central1-a"
CLUSTER_NAME="qa-agent-prod"
DB_INSTANCE="qa-agent-db"
DB_NAME="qa_agent"
DB_USER="qa_agent_user"
ARTIFACT_REGISTRY="qa-agent-docker"
PUBSUB_TOPIC_ISSUES="qa-agent-issues"
PUBSUB_TOPIC_WORKFLOWS="qa-agent-workflows"
PUBSUB_SUBSCRIPTION="qa-agent-worker-sub"
GCS_BUCKET_ARTIFACTS="qa-agent-artifacts"
GCS_BUCKET_TEST_RESULTS="qa-agent-test-results"

echo "=== Provisioning QA Agent Platform Infrastructure ==="
echo "Project: $PROJECT_ID"
echo "Region: $REGION"

# Enable required APIs
echo "Enabling required APIs..."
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
    vpcaccess.googleapis.com \
    --project=$PROJECT_ID

# Create Artifact Registry repository
echo "Creating Artifact Registry repository..."
gcloud artifacts repositories create $ARTIFACT_REGISTRY \
    --repository-format=docker \
    --location=$REGION \
    --description="QA Agent Docker images" \
    --project=$PROJECT_ID || echo "Repository may already exist"

# Configure Docker authentication
gcloud auth configure-docker ${REGION}-docker.pkg.dev --quiet

# Create Cloud SQL instance
echo "Creating Cloud SQL PostgreSQL instance..."
gcloud sql instances create $DB_INSTANCE \
    --database-version=POSTGRES_16 \
    --tier=db-custom-2-7680 \
    --region=$REGION \
    --network=default \
    --no-assign-ip \
    --enable-google-private-path \
    --project=$PROJECT_ID || echo "Instance may already exist"

# Create database
echo "Creating database..."
gcloud sql databases create $DB_NAME \
    --instance=$DB_INSTANCE \
    --project=$PROJECT_ID || echo "Database may already exist"

# Create database user
echo "Creating database user..."
DB_PASSWORD=$(openssl rand -base64 32)
gcloud sql users create $DB_USER \
    --instance=$DB_INSTANCE \
    --password=$DB_PASSWORD \
    --project=$PROJECT_ID || echo "User may already exist"

# Store DB password in Secret Manager
echo "Storing DB password in Secret Manager..."
echo -n "$DB_PASSWORD" | gcloud secrets create db-password \
    --data-file=- \
    --project=$PROJECT_ID || echo "Secret may already exist"

# Create Pub/Sub topics
echo "Creating Pub/Sub topics..."
gcloud pubsub topics create $PUBSUB_TOPIC_ISSUES --project=$PROJECT_ID || echo "Topic may exist"
gcloud pubsub topics create $PUBSUB_TOPIC_WORKFLOWS --project=$PROJECT_ID || echo "Topic may exist"

# Create Pub/Sub subscription
echo "Creating Pub/Sub subscription..."
gcloud pubsub subscriptions create $PUBSUB_SUBSCRIPTION \
    --topic=$PUBSUB_TOPIC_ISSUES \
    --ack-deadline=600 \
    --message-retention-duration=7d \
    --project=$PROJECT_ID || echo "Subscription may exist"

# Create dead letter topic
gcloud pubsub topics create ${PUBSUB_TOPIC_ISSUES}-dlq --project=$PROJECT_ID || echo "DLQ topic may exist"
gcloud pubsub subscriptions update $PUBSUB_SUBSCRIPTION \
    --dead-letter-topic=${PUBSUB_TOPIC_ISSUES}-dlq \
    --max-delivery-attempts=5 \
    --project=$PROJECT_ID || echo "DLQ policy may exist"

# Create GCS buckets
echo "Creating GCS buckets..."
gcloud storage buckets create gs://$GCS_BUCKET_ARTIFACTS \
    --project=$PROJECT_ID \
    --location=$REGION \
    --uniform-bucket-level-access || echo "Bucket may exist"

gcloud storage buckets create gs://$GCS_BUCKET_TEST_RESULTS \
    --project=$PROJECT_ID \
    --location=$REGION \
    --uniform-bucket-level-access || echo "Bucket may exist"

# Set lifecycle rule for test results (90 days)
cat > /tmp/lifecycle.json <<EOF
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
gcloud storage buckets update gs://$GCS_BUCKET_TEST_RESULTS --lifecycle-file=/tmp/lifecycle.json

# Create GKE Autopilot cluster
echo "Creating GKE Autopilot cluster..."
gcloud container clusters create-auto $CLUSTER_NAME \
    --region=$REGION \
    --project=$PROJECT_ID \
    --release-channel=regular \
    --network=default \
    --subnetwork=default \
    --cluster-ipv4-cidr=/17 \
    --services-ipv4-cidr=/22 || echo "Cluster may already exist"

# Get cluster credentials
gcloud container clusters get-credentials $CLUSTER_NAME --region=$REGION --project=$PROJECT_ID

# Create service account for workloads
echo "Creating workload service account..."
gcloud iam service-accounts create qa-agent-workload \
    --display-name="QA Agent Workload Identity" \
    --project=$PROJECT_ID || echo "Service account may exist"

# Grant IAM roles to workload service account
echo "Granting IAM roles to workload service account..."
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
    --role="roles/artifactregistry.reader"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/monitoring.metricWriter"

# Grant Artifact Registry reader to GKE node default service account
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
    --role="roles/artifactregistry.reader"

# Create Kubernetes service account and bind to GCP service account
kubectl create serviceaccount qa-agent-workload --namespace=default --dry-run=client -o yaml | kubectl apply -f -
kubectl annotate serviceaccount qa-agent-workload \
    iam.gke.io/gcp-service-account=qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com \
    --namespace=default --overwrite

# Create namespaces
kubectl create namespace qa-agent --dry-run=client -o yaml | kubectl apply -f -
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -

gcloud iam service-accounts add-iam-policy-binding qa-agent-workload@$PROJECT_ID.iam.gserviceaccount.com \
    --role="roles/iam.workloadIdentityUser" \
    --member="serviceAccount:$PROJECT_ID.svc.id.goog[default/qa-agent-workload]" \
    --project=$PROJECT_ID

# Install Secrets Store CSI Driver
echo "Installing Secrets Store CSI Driver..."
helm repo add secrets-store-csi-driver https://kubernetes-sigs.github.io/secrets-store-csi-driver/charts
helm repo update
helm install csi-secrets-store secrets-store-csi-driver/secrets-store-csi-driver \
    --namespace kube-system \
    --set syncSecret.enabled=true \
    --set enableSecretRotation=true || echo "CSI driver may exist"

# Install GCP provider for CSI driver
helm repo add gcp-secrets-store https://googlecloudplatform.github.io/secrets-store-csi-driver-provider-gcp/charts
helm repo update
helm install gcp-secrets-store gcp-secrets-store/gcp-secrets-store-csi-driver \
    --namespace kube-system || echo "GCP provider may exist"

# Create GitHub Actions service account
echo "Creating GitHub Actions service account..."
gcloud iam service-accounts create github-actions \
    --display-name="GitHub Actions Deployer" \
    --project=$PROJECT_ID || echo "Service account may exist"

# Grant roles to GitHub Actions service account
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

# Create Workload Identity Pool for GitHub Actions
echo "Creating Workload Identity Pool for GitHub Actions..."
gcloud iam workload-identity-pools create github-actions-pool \
    --location=global \
    --display-name="GitHub Actions Pool" \
    --project=$PROJECT_ID || echo "Pool may exist"

gcloud iam workload-identity-pools providers create-oidc github-provider \
    --location=global \
    --workload-identity-pool=github-actions-pool \
    --display-name="GitHub Provider" \
    --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --project=$PROJECT_ID || echo "Provider may exist"

# Allow GitHub repo to impersonate service account
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
gcloud iam service-accounts add-iam-policy-binding github-actions@$PROJECT_ID.iam.gserviceaccount.com \
    --role="roles/iam.workloadIdentityUser" \
    --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github-actions-pool/attribute.repository/Hardik-Patel/QA-Automation-Analyst-Agent" \
    --project=$PROJECT_ID

# Store remaining secrets in Secret Manager
echo "Storing remaining secrets in Secret Manager..."
# Note: You need to manually add these secrets with actual values:
# - slack-bot-token
# - slack-signing-secret
# - slack-app-token
# - jira-api-token
# - github-token
# - confluence-api-token
# - pinecone-api-key
# - google-api-key
# - temporal-address
# - temporal-api-key
# - langfuse-public-key
# - langfuse-secret-key

echo ""
echo "=== Provisioning Complete ==="
echo ""
echo "Next steps:"
echo "1. Add the following secrets to Secret Manager with actual values:"
echo "   - slack-bot-token"
echo "   - slack-signing-secret"
echo "   - slack-app-token"
echo "   - jira-api-token"
echo "   - github-token"
echo "   - confluence-api-token"
echo "   - pinecone-api-key"
echo "   - google-api-key"
echo "   - temporal-address"
echo "   - temporal-api-key"
echo "   - langfuse-public-key"
echo "   - langfuse-secret-key"
echo ""
echo "2. Add these GitHub repository secrets:"
echo "   - GCP_PROJECT_ID: $PROJECT_ID"
echo "   - GCP_REGION: $REGION"
echo "   - WIF_PROVIDER: projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github-actions-pool/providers/github-provider"
echo "   - WIF_SERVICE_ACCOUNT: github-actions@$PROJECT_ID.iam.gserviceaccount.com"
echo "   - ARTIFACT_REGISTRY: ${REGION}-docker.pkg.dev/$PROJECT_ID/qa-agent-docker"
echo ""
echo "3. Apply Kubernetes manifests:"
echo "   kubectl apply -f k8s/namespace.yaml"
echo "   kubectl apply -f k8s/secret-provider-class.yaml"
echo "   kubectl apply -f k8s/api-deployment.yaml"
echo "   kubectl apply -f k8s/worker-deployment.yaml"
echo "   kubectl apply -f k8s/ingress.yaml"
echo ""
echo "4. Configure DNS for qa-agent.yourdomain.com to point to the ingress IP"
echo ""
echo "5. Run database migrations:"
echo "   kubectl exec -n qa-agent deployment/qa-agent-api -- alembic upgrade head"
echo ""
echo "DB Password (stored in Secret Manager): $DB_PASSWORD"