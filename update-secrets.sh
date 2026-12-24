#!/bin/bash
export PROJECT_ID=qa-analyst-agent-517400

# Map .env.dev keys to Secret Manager secret names
declare -A SECRET_MAP=(
  [TEMPORAL__ADDRESS]="temporal-address"
  [TEMPORAL__API_KEY]="temporal-api-key"
  [TEMPORAL__NAMESPACE]="temporal-namespace"
  [DB_PASSWORD]="db-password"
  [SLACK_BOT_TOKEN]="slack-bot-token"
  [SLACK_SIGNING_SECRET]="slack-signing-secret"
  [SLACK_APP_TOKEN]="slack-app-token"
  [JIRA_API_TOKEN]="jira-api-token"
  [GITHUB_TOKEN]="github-token"
  [CONFLUENCE_API_TOKEN]="confluence-api-token"
  [PINECONE_API_KEY]="pinecone-api-key"
  [GOOGLE_API_KEY]="google-api-key"
  [LANGFUSE_PUBLIC_KEY]="langfuse-public-key"
  [LANGFUSE_SECRET_KEY]="langfuse-secret-key"
)

for env_key in "${!SECRET_MAP[@]}"; do
  secret_name="${SECRET_MAP[$env_key]}"
  value=$(grep "^${env_key}=" .env.dev | cut -d'=' -f2-)
  
  if [ -n "$value" ]; then
    echo -n "$value" | gcloud secrets versions add "$secret_name" \
      --data-file=- \
      --project="$PROJECT_ID"
    echo "Updated: $secret_name"
  else
    echo "Skipped: $env_key not found in .env.dev"
  fi
done