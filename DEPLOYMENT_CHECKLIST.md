# QA Agent Platform - Deployment Checklist

## Overview
This document lists all the crucial API endpoints, configuration, and secrets needed to deploy and test the QA Agent Platform with actual applications.

---

## 1. Required GCP Resources (Run `infrastructure/provision.sh`)

### Core Infrastructure
- [ ] GKE Autopilot cluster: `qa-agent-prod` (us-central1)
- [ ] Cloud SQL PostgreSQL 16: `qa-agent-db` (private IP, db-custom-2-7680)
- [ ] Cloud SQL database: `qa_agent` with user `qa_agent_user`
- [ ] Artifact Registry: `qa-agent-docker` (us-central1)
- [ ] Pub/Sub topics: `qa-agent-issues`, `qa-agent-workflows`
- [ ] Pub/Sub subscription: `qa-agent-worker-sub` (with DLQ)
- [ ] GCS buckets: `qa-agent-artifacts`, `qa-agent-test-results` (90-day lifecycle)
- [ ] Secret Manager: All secrets (see below)
- [ ] GKE Workload Identity: `qa-agent-workload` service account

### Required IAM Roles for `qa-agent-workload`
- `roles/cloudsql.client`
- `roles/pubsub.publisher`
- `roles/pubsub.subscriber`
- `roles/storage.objectAdmin`
- `roles/secretmanager.secretAccessor`
- `roles/logging.logWriter`
- `roles/monitoring.metricWriter`

---

## 2. Required Secrets in Secret Manager

| Secret Name | Description | Required |
|-------------|-------------|----------|
| `db-password` | Cloud SQL password for `qa_agent_user` | ✅ |
| `slack-bot-token` | Slack Bot User OAuth Token (xoxb-) | ✅ |
| `slack-signing-secret` | Slack Signing Secret | ✅ |
| `slack-app-token` | Slack App-Level Token (xapp-) | ✅ |
| `jira-api-token` | Jira API Token | ✅ |
| `github-token` | GitHub Personal Access Token (repo, workflow) | ✅ |
| `confluence-api-token` | Confluence API Token | ✅ |
| `pinecone-api-key` | Pinecone API Key | ✅ |
| `google-api-key` | Google AI Studio API Key (Gemini) | ✅ |
| `temporal-api-key` | Temporal Cloud API Key | ✅ |
| `temporal-tls-cert` | Temporal Cloud mTLS Certificate | ✅ |
| `temporal-tls-key` | Temporal Cloud mTLS Private Key | ✅ |
| `langfuse-public-key` | Langfuse Public Key | Optional |
| `langfuse-secret-key` | Langfuse Secret Key | Optional |

---

## 3. GitHub Repository Secrets

| Secret Name | Value |
|-------------|-------|
| `GCP_PROJECT_ID` | `qa-analyst-agent-517400` |
| `GCP_REGION` | `us-central1` |
| `WIF_PROVIDER` | `projects/<project-number>/locations/global/workloadIdentityPools/github-actions-pool/providers/github-provider` |
| `WIF_SERVICE_ACCOUNT` | `github-actions@qa-analyst-agent-517400.iam.gserviceaccount.com` |
| `ARTIFACT_REGISTRY` | `us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker` |

---

## 4. Crucial API Endpoints

### Application Registry
```
POST   /api/v1/applications              # Create application
GET    /api/v1/applications              # List applications
GET    /api/v1/applications/{id}         # Get application
PATCH  /api/v1/applications/{id}         # Update application
DELETE /api/v1/applications/{id}         # Delete application
```

### Service Registry
```
POST   /api/v1/services                  # Create service
GET    /api/v1/services                  # List services (filter: application_id)
GET    /api/v1/services/{id}             # Get service
PATCH  /api/v1/services/{id}             # Update service
DELETE /api/v1/services/{id}             # Delete service
```

### Dependency Management
```
POST   /api/v1/dependencies              # Create dependency
GET    /api/v1/dependencies              # List dependencies (filter: source/target)
GET    /api/v1/dependencies/graph/{source_type}/{source_id}  # Dependency graph
DELETE /api/v1/dependencies/{id}         # Delete dependency
```

### Environment Management
```
POST   /api/v1/environments              # Create environment
GET    /api/v1/environments              # List environments (filter: type, is_active)
GET    /api/v1/environments/{id}         # Get environment
PATCH  /api/v1/environments/{id}         # Update environment
DELETE /api/v1/environments/{id}         # Delete environment
```

### Issue Management
```
POST   /api/v1/issues                    # Create issue (from Slack intake)
GET    /api/v1/issues                    # List issues (filter: status, app, service, severity)
GET    /api/v1/issues/{id}               # Get issue with full details
PATCH  /api/v1/issues/{id}               # Update issue
POST   /api/v1/issues/{id}/lifecycle     # Add lifecycle event
```

### Workflow Management
```
POST   /api/v1/workflows/investigation   # Start investigation workflow
GET    /api/v1/workflows/{workflow_id}   # Get workflow status
POST   /api/v1/workflows/{workflow_id}/signal  # Send signal (e.g., human approval)
GET    /api/v1/workflows                 # List workflows
GET    /api/v1/workflows/{workflow_id}/history  # Execution history
```

### Test Execution
```
POST   /api/v1/test-executions           # Create test execution
GET    /api/v1/test-executions           # List executions (filter: issue, workflow, type, status)
GET    /api/v1/test-executions/{id}      # Get execution with results/evidence
PATCH  /api/v1/test-executions/{id}      # Update execution status/results
GET    /api/v1/test-executions/{id}/generated-tests  # List generated tests
```

### Health Check
```
GET    /health                           # Health check endpoint
```

---

## 5. Slack Integration Setup

### Slack App Configuration
1. Create Slack App at https://api.slack.com/apps
2. Enable Socket Mode
3. Add Bot Token Scopes:
   - `channels:history`, `channels:read`
   - `groups:history`, `groups:read`
   - `chat:write`, `chat:write.public`
   - `reactions:read`
4. Subscribe to Events:
   - `message.channels`
   - `message.groups`
   - `app_mention`
5. Install to Workspace
6. Add Bot Token, Signing Secret, App Token to Secret Manager

### Slack Channels to Monitor
Configure in `.env` or Secret Manager:
```
SLACK_CHANNELS_MONITORED=C123456,C789012
```

---

## 6. External Integrations Configuration

### Jira
- URL: `https://your-domain.atlassian.net`
- Username: Email of bot user
- API Token: From Atlassian account settings
- Project Key: e.g., `QA`

### GitHub
- Token: Personal Access Token with `repo`, `workflow` scopes
- Organization: Your GitHub org

### Confluence
- URL: `https://your-domain.atlassian.net/wiki`
- Username: Email of bot user
- API Token: From Atlassian account settings
- Space Key: e.g., `QA`

### Pinecone
- Index: `qa-agent-knowledge` (768-dim, cosine)
- Environment: `us-east-1-aws` (or your region)
- Host: From Pinecone console

### Temporal Cloud
- Namespace: `qa-agent-dev` (or `qa-agent-prod`)
- Address: `your-account.tmprl.cloud:7233`
- API Key: From Temporal Cloud console
- TLS Cert/Key: Download from Temporal Cloud namespace settings

---

## 7. Application Registration (Test with 2 Applications)

### Application 1: Web Application
```json
POST /api/v1/applications
{
  "name": "WebApp",
  "description": "Customer-facing web application",
  "business_owner": "product-team",
  "technical_owner": "frontend-team",
  "slack_channels": ["C123456"],
  "github_repos": ["org/webapp-frontend", "org/webapp-backend"],
  "confluence_spaces": ["WEB"],
  "tech_stack": ["React", "Node.js", "PostgreSQL", "Redis"],
  "environments": ["staging", "integration", "production"],
  "test_suites": ["unit", "integration", "e2e", "performance"]
}
```

### Application 2: Distributed Backend
```json
POST /api/v1/applications
{
  "name": "BackendServices",
  "description": "Distributed backend microservices",
  "business_owner": "platform-team",
  "technical_owner": "backend-team",
  "slack_channels": ["C789012"],
  "github_repos": ["org/user-service", "org/order-service", "org/payment-service"],
  "confluence_spaces": ["BACKEND"],
  "tech_stack": ["Go", "gRPC", "Kafka", "PostgreSQL", "Cassandra"],
  "environments": ["staging", "integration", "production"],
  "test_suites": ["unit", "integration", "contract", "chaos"]
}
```

### Services for BackendServices
```json
POST /api/v1/services
{
  "name": "User Service",
  "application_id": "<backend-app-id>",
  "api_endpoints": ["/api/v1/users", "/api/v1/users/{id}"],
  "repository": "org/user-service",
  "runtime": "Go 1.21",
  "database_dependencies": ["users_db"],
  "cache_dependencies": ["redis-cache"],
  "messaging_dependencies": ["user-events"],
  "external_integrations": ["auth-provider"],
  "ownership": "backend-team"
}
```

### Dependencies
```json
POST /api/v1/dependencies
{
  "source_type": "service",
  "source_id": "<user-service-id>",
  "target_type": "database",
  "target_id": "<users-db-id>",
  "relationship": "reads/writes user data",
  "criticality": "critical",
  "environments": ["staging", "integration", "production"]
}
```

---

## 8. Environment Registration

```json
POST /api/v1/environments
{
  "name": "staging",
  "display_name": "Staging Environment",
  "type": "staging",
  "application_versions": {"<webapp-id>": "v1.2.3", "<backend-id>": "v2.1.0"},
  "service_versions": {"<user-service-id>": "v1.0.5"},
  "config_references": {"config-map": "staging-config"},
  "database_dependencies": {"users_db": "staging-users-db"},
  "messaging_dependencies": {"kafka": "staging-kafka"},
  "credentials_refs": {"db-password": "staging-db-password"},
  "test_fixtures": {"users": "staging-users.json"},
  "health_checks": {"api": "/health", "user-service": "/health"},
  "automation_capabilities": {"playwright": true, "pytest": true}
}
```

---

## 9. Deployment Steps

### 1. Run Provisioning
```bash
chmod +x infrastructure/provision.sh
./infrastructure/provision.sh
```

### 2. Add Secrets to Secret Manager
```bash
# For each secret:
echo -n "actual-value" | gcloud secrets create secret-name --data-file=- --project=qa-analyst-agent-517400
```

### 3. Add GitHub Repository Secrets
Go to GitHub repo → Settings → Secrets and variables → Actions → New repository secret

### 4. Apply Kubernetes Manifests
```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/secret-provider-class.yaml
kubectl apply -f k8s/api-deployment.yaml
kubectl apply -f k8s/worker-deployment.yaml
kubectl apply -f k8s/ingress.yaml
```

### 5. Run Database Migrations
```bash
kubectl exec -n qa-agent deployment/qa-agent-api -- alembic upgrade head
```

### 6. Verify Deployment
```bash
# Check pods
kubectl get pods -n qa-agent

# Check services
kubectl get services -n qa-agent

# Check ingress
kubectl get ingress -n qa-agent

# Health check
curl http://<ingress-ip>/health
```

---

## 10. Testing with Real Applications

### 1. Register Applications
```bash
curl -X POST http://<ingress-ip>/api/v1/applications \
  -H "Content-Type: application/json" \
  -d @webapp.json

curl -X POST http://<ingress-ip>/api/v1/applications \
  -H "Content-Type: application/json" \
  -d @backend.json
```

### 2. Register Services & Dependencies
```bash
curl -X POST http://<ingress-ip>/api/v1/services \
  -H "Content-Type: application/json" \
  -d @user-service.json

curl -X POST http://<ingress-ip>/api/v1/dependencies \
  -H "Content-Type: application/json" \
  -d @user-service-deps.json
```

### 3. Register Environments
```bash
curl -X POST http://<ingress-ip>/api/v1/environments \
  -H "Content-Type: application/json" \
  -d @staging-env.json
```

### 4. Test Slack Integration
1. Post a message in monitored Slack channel:
   > "API returning 500 on /api/v1/users endpoint - users reporting errors"
2. Check if issue is created:
   ```bash
   curl http://<ingress-ip>/api/v1/issues
   ```

### 4. Trigger Investigation Workflow
```bash
curl -X POST http://<ingress-ip>/api/v1/workflows/investigation \
  -H "Content-Type: application/json" \
  -d '{"issue_id": "<issue-id>", "correlation_id": "<correlation-id>", "priority": "P1"}'
```

### 5. Monitor Workflow
```bash
curl http://<ingress-ip>/api/v1/workflows/<workflow-id>
```

### 5. Check Results
```bash
curl http://<ingress-ip>/api/v1/issues/<issue-id>
curl http://<ingress-ip>/api/v1/test-executions?issue_id=<issue-id>
```

---

## 11. Monitoring & Observability

### Key Metrics to Watch
- Workflow duration and success rate
- Agent token usage and costs
- Environment readiness check results
- Lock contention and wait times
- Test execution pass/fail rates

### Logs
```bash
# API logs
kubectl logs -n qa-agent -l app=qa-agent-api -c api

# Worker logs
kubectl logs -n qa-agent -l app=qa-agent-worker -c worker

# Cloud SQL Proxy
kubectl logs -n qa-agent -l app=qa-agent-api -c cloudsql-proxy
```

### Tracing
- OpenTelemetry endpoint: Configure in `.env`
- Langfuse: Add keys to Secret Manager

---

## 12. Cost Optimization Notes

### Development
- Use `db-f1-micro` for Cloud SQL (~$7/month)
- Use Autopilot GKE (pay per pod)
- Use starter Pinecone pod (~$70/month) or local mock
- Use Temporal Cloud dev namespace (free tier)
- Stop GKE cluster when not in use

### Production
- Use appropriate Cloud SQL tier
- Use GKE Standard with autoscaling
- Use production Pinecone pods
- Use Temporal Cloud production namespace

---

## 13. Troubleshooting

### Common Issues
| Issue | Solution |
|-------|----------|
| DB connection failed | Check Cloud SQL Proxy, private IP, IAM roles |
| Temporal connection failed | Verify TLS certs, namespace, API key |
| Pinecone connection failed | Check API key, host, index name |
| Slack not receiving messages | Verify bot token, signing secret, app token, channel membership |
| Lock acquisition timeout | Check for stale locks, increase TTL |
| Environment readiness fails | Verify health checks, DB connectivity, credentials |

### Useful Commands
```bash
# Check pod logs
kubectl logs -n qa-agent -l app=qa-agent-api -c api

# Check CSI driver
kubectl logs -n kube-system -l app=csi-secrets-store

# Check Cloud SQL Proxy
kubectl logs -n qa-agent -l app=qa-agent-api -c cloudsql-proxy

# Describe resources
kubectl describe pod -n qa-agent -l app=qa-agent-api
kubectl describe secretproviderclass -n qa-agent qa-agent-secrets

# Test connectivity
kubectl exec -n qa-agent -it <pod-name> -c api -- curl http://localhost:8080/health

# Clean up expired locks
kubectl exec -n qa-agent deployment/qa-agent-api -- python -c "
from qa_agent.environment.concurrency import get_lock_manager
import asyncio
lm = get_lock_manager()
asyncio.run(lm.initialize())
print(asyncio.run(lm.cleanup_expired_locks()))
"
```

---

## 14. Rollback Procedure

```bash
# Rollback API deployment
kubectl rollout undo deployment/qa-agent-api -n qa-agent

# Rollback Worker deployment
kubectl rollout undo deployment/qa-agent-worker -n qa-agent

# Check rollout status
kubectl rollout status deployment/qa-agent-api -n qa-agent
```

---

## 15. Support Contacts

- Platform Team: platform-team@company.com
- On-call: #qa-agent-oncall (Slack)
- Documentation: Confluence space `QA`
- Runbooks: Confluence space `QA` → Runbooks