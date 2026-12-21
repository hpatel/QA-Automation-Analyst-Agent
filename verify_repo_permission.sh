gcloud iam workload-identity-pools providers describe github-provider \
  --project=qa-analyst-agent-517400 \
  --location=global \
  --workload-identity-pool=github-actions-pool

gcloud iam service-accounts get-iam-policy \
  github-actions@qa-analyst-agent-517400.iam.gserviceaccount.com \
  --project=qa-analyst-agent-517400
