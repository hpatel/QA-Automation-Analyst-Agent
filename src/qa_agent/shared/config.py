"""Configuration management for QA Agent Platform."""

from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import SettingsConfigDict


class TemporalConfig(BaseModel):
    """Temporal configuration."""

    address: str = Field(default="localhost:7233")
    namespace: str = Field(default="quickstart-qa-agent-dev")
    api_key: str = Field(default="")
    tls_enabled: bool = Field(default=False)
    tls_cert_path: str = Field(default="")
    tls_key_path: str = Field(default="")

    @field_validator("address")
    @classmethod
    def _clean_address(cls, v: str) -> str:
        """Strip protocol prefixes, trailing slashes, and whitespace from Temporal address."""
        v = v.strip()
        # Remove protocol prefix if present
        for prefix in ("https://", "http://", "grpc://", "grpcs://"):
            if v.startswith(prefix):
                v = v[len(prefix):]
        # Remove trailing slash
        v = v.rstrip("/")
        return v


class DatabaseConfig(BaseModel):
    """Database configuration."""

    host: str = Field(default="localhost")
    port: int = Field(default=5432)
    name: str = Field(default="qa_agent")
    user: str = Field(default="postgres")
    password: str = Field(default="postgres")
    pool_size: int = Field(default=10)
    max_overflow: int = Field(default=20)

    @property
    def url(self) -> str:
        """Get async database URL."""
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

    @property
    def sync_url(self) -> str:
        """Get sync database URL for Alembic."""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


class PubSubConfig(BaseModel):
    """Pub/Sub configuration."""

    project_id: str = Field(default="")
    topic_issues: str = Field(default="qa-agent-issues")
    topic_workflows: str = Field(default="qa-agent-workflows")
    subscription_worker: str = Field(default="qa-agent-worker-sub")
    emulator_host: str | None = Field(default=None)


class StorageConfig(BaseModel):
    """Cloud Storage configuration."""

    bucket_artifacts: str = Field(default="qa-agent-artifacts")
    bucket_test_results: str = Field(default="qa-agent-test-results")
    use_emulator: bool = Field(default=False)
    emulator_host: str | None = Field(default=None)


class PineconeConfig(BaseModel):
    """Pinecone configuration."""

    api_key: str = Field(default="")
    environment: str = Field(default="us-central1-gcp")
    index_name: str = Field(default="qa-agent-knowledge")
    namespace: str = Field(default="default")
    host: str = Field(default="")


class LLMConfig(BaseModel):
    """LLM configuration."""

    model: str = Field(default="gemini-1.5-pro")
    temperature: float = Field(default=0.1)
    max_tokens: int = Field(default=8192)
    api_key: str = Field(default="")


class SlackConfig(BaseModel):
    """Slack configuration."""

    bot_token: str = Field(default="")
    signing_secret: str = Field(default="")
    app_token: str = Field(default="")
    channels_monitored: str = Field(default="")

    @property
    def channels_list(self) -> list[str]:
        """Get list of monitored channel IDs."""
        if not self.channels_monitored:
            return []
        return [c.strip() for c in self.channels_monitored.split(",") if c.strip()]


class JiraConfig(BaseModel):
    """Jira configuration."""

    url: str = Field(default="")
    username: str = Field(default="")
    api_token: str = Field(default="")
    project_key: str = Field(default="QA")


class GitHubConfig(BaseModel):
    """GitHub configuration."""

    token: str = Field(default="")
    org: str = Field(default="")
    webhook_secret: str = Field(default="")


class ConfluenceConfig(BaseModel):
    """Confluence configuration."""

    url: str = Field(default="")
    username: str = Field(default="")
    api_token: str = Field(default="")
    space_key: str = Field(default="QA")


class ObservabilityConfig(BaseModel):
    """Observability configuration."""

    otel_endpoint: str = Field(default="")
    otel_headers: str = Field(default="")
    service_name: str = Field(default="qa-agent")
    langfuse_public_key: str = Field(default="")
    langfuse_secret_key: str = Field(default="")
    langfuse_host: str = Field(default="https://cloud.langfuse.com")


class TestExecutionConfig(BaseModel):
    """Test execution configuration."""

    playwright_browsers_path: str = Field(default="/ms-playwright")
    pytest_timeout: int = Field(default=300)
    parallel_workers: int = Field(default=4, alias="TEST_PARALLEL_WORKERS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class FeatureFlags(BaseModel):
    """Feature flags."""

    enable_ui_automation: bool = Field(default=False)
    enable_test_generation: bool = Field(default=False)
    enable_pr_creation: bool = Field(default=False)
    enable_human_approval: bool = Field(default=True)


class Settings(BaseModel):
    """Main application settings."""

    app_env: str = Field(default="development")
    app_name: str = Field(default="qa-agent")
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")

    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8080)
    api_workers: int = Field(default=1)

    gcp_project_id: str = Field(default="")
    gcp_region: str = Field(default="us-central1")
    gcp_zone: str = Field(default="us-central1-a")

    temporal: TemporalConfig = Field(default_factory=TemporalConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    pubsub: PubSubConfig = Field(default_factory=PubSubConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    pinecone: PineconeConfig = Field(default_factory=PineconeConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    slack: SlackConfig = Field(default_factory=SlackConfig)
    jira: JiraConfig = Field(default_factory=JiraConfig)
    github: GitHubConfig = Field(default_factory=GitHubConfig)
    confluence: ConfluenceConfig = Field(default_factory=ConfluenceConfig)
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig)
    test_execution: TestExecutionConfig = Field(default_factory=TestExecutionConfig)
    feature_flags: FeatureFlags = Field(default_factory=FeatureFlags)

    @classmethod
    def from_env(cls, env_file: str = ".env") -> "Settings":
        """Load settings from environment file."""
        import os

        from dotenv import load_dotenv

        load_dotenv(env_file, override=True)

        def get_env(key: str, default: str = "") -> str:
            return os.getenv(key, default)

        def get_env_bool(key: str, default: bool = False) -> bool:
            val = os.getenv(key, "").lower()
            return val in ("true", "1", "yes", "on")

        def get_env_int(key: str, default: int = 0) -> int:
            val = os.getenv(key, "")
            return int(val) if val else default

        return cls(
            app_env=get_env("APP_ENV", "development"),
            app_name=get_env("APP_NAME", "qa-agent"),
            log_level=get_env("LOG_LEVEL", "INFO"),
            log_format=get_env("LOG_FORMAT", "json"),
            api_host=get_env("API_HOST", "0.0.0.0"),
            api_port=get_env_int("API_PORT", 8080),
            api_workers=get_env_int("API_WORKERS", 1),
            gcp_project_id=get_env("GCP_PROJECT_ID", ""),
            gcp_region=get_env("GCP_REGION", "us-central1"),
            gcp_zone=get_env("GCP_ZONE", "us-central1-a"),
            temporal=TemporalConfig(
                address=get_env("TEMPORAL__ADDRESS", "localhost:7233"),
                namespace=get_env("TEMPORAL__NAMESPACE", "quickstart-qa-agent-dev"),
                api_key=get_env("TEMPORAL__API_KEY", ""),
                tls_enabled=get_env_bool("TEMPORAL__TLS_ENABLED", False),
                tls_cert_path=get_env("TEMPORAL__TLS_CERT_PATH", ""),
                tls_key_path=get_env("TEMPORAL__TLS_KEY_PATH", ""),
            ),
            database=DatabaseConfig(
                host=get_env("DATABASE__HOST", "localhost"),
                port=get_env_int("DATABASE__PORT", 5432),
                name=get_env("DATABASE__NAME", "qa_agent"),
                user=get_env("DATABASE__USER", "postgres"),
                password=get_env("DATABASE__PASSWORD", "postgres"),
                pool_size=get_env_int("DATABASE__POOL_SIZE", 10),
                max_overflow=get_env_int("DATABASE__MAX_OVERFLOW", 20),
            ),
            pubsub=PubSubConfig(
                project_id=get_env("PUBSUB__PROJECT_ID", ""),
                topic_issues=get_env("PUBSUB__TOPIC_ISSUES", "qa-agent-issues"),
                topic_workflows=get_env("PUBSUB__TOPIC_WORKFLOWS", "qa-agent-workflows"),
                subscription_worker=get_env("PUBSUB__SUBSCRIPTION_WORKER", "qa-agent-worker-sub"),
                emulator_host=get_env("PUBSUB__EMULATOR_HOST") or None,
            ),
            storage=StorageConfig(
                bucket_artifacts=get_env("STORAGE__BUCKET_ARTIFACTS", "qa-agent-artifacts"),
                bucket_test_results=get_env("STORAGE__BUCKET_TEST_RESULTS", "qa-agent-test-results"),
                use_emulator=get_env_bool("STORAGE__USE_EMULATOR", False),
                emulator_host=get_env("STORAGE__EMULATOR_HOST") or None,
            ),
            pinecone=PineconeConfig(
                api_key=get_env("PINECONE__API_KEY", ""),
                environment=get_env("PINECONE__ENVIRONMENT", "us-central1-gcp"),
                index_name=get_env("PINECONE__INDEX_NAME", "qa-agent-knowledge"),
                namespace=get_env("PINECONE__NAMESPACE", "default"),
                host=get_env("PINECONE__HOST", ""),
            ),
            llm=LLMConfig(
                model=get_env("LLM__MODEL", "gemini-1.5-pro"),
                temperature=float(get_env("LLM__TEMPERATURE", "0.1")),
                max_tokens=get_env_int("LLM__MAX_TOKENS", 8192),
                api_key=get_env("LLM__API_KEY", ""),
            ),
            slack=SlackConfig(
                bot_token=get_env("SLACK__BOT_TOKEN", ""),
                signing_secret=get_env("SLACK__SIGNING_SECRET", ""),
                app_token=get_env("SLACK__APP_TOKEN", ""),
                channels_monitored=get_env("SLACK__CHANNELS_MONITORED", ""),
            ),
            jira=JiraConfig(
                url=get_env("JIRA__URL", ""),
                username=get_env("JIRA__USERNAME", ""),
                api_token=get_env("JIRA__API_TOKEN", ""),
                project_key=get_env("JIRA__PROJECT_KEY", "QA"),
            ),
            github=GitHubConfig(
                token=get_env("GITHUB__TOKEN", ""),
                org=get_env("GITHUB__ORG", ""),
                webhook_secret=get_env("GITHUB__WEBHOOK_SECRET", ""),
            ),
            confluence=ConfluenceConfig(
                url=get_env("CONFLUENCE__URL", ""),
                username=get_env("CONFLUENCE__USERNAME", ""),
                api_token=get_env("CONFLUENCE__API_TOKEN", ""),
                space_key=get_env("CONFLUENCE__SPACE_KEY", "QA"),
            ),
            observability=ObservabilityConfig(
                otel_endpoint=get_env("OTEL_EXPORTER_OTLP_ENDPOINT", ""),
                otel_headers=get_env("OTEL_EXPORTER_OTLP_HEADERS", ""),
                service_name=get_env("OTEL_SERVICE_NAME", "qa-agent"),
                langfuse_public_key=get_env("LANGFUSE_PUBLIC_KEY", ""),
                langfuse_secret_key=get_env("LANGFUSE_SECRET_KEY", ""),
                langfuse_host=get_env("LANGFUSE_HOST", "https://cloud.langfuse.com"),
            ),
            test_execution=TestExecutionConfig(
                playwright_browsers_path=get_env("PLAYWRIGHT_BROWSERS_PATH", "/ms-playwright"),
                pytest_timeout=get_env_int("PYTEST_TIMEOUT", 300),
                parallel_workers=get_env_int("TEST_PARALLEL_WORKERS", 4),
            ),
            feature_flags=FeatureFlags(
                enable_ui_automation=get_env_bool("ENABLE_UI_AUTOMATION", False),
                enable_test_generation=get_env_bool("ENABLE_TEST_GENERATION", False),
                enable_pr_creation=get_env_bool("ENABLE_PR_CREATION", False),
                enable_human_approval=get_env_bool("ENABLE_HUMAN_APPROVAL", True),
            ),
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Settings":
        """Load settings from YAML file (for environment-specific configs)."""
        with open(path) as f:
            data = yaml.safe_load(f)
        return cls(**data)


# Global settings instance
settings = Settings.from_env()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings
