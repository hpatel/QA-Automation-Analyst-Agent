"""Initial schema migration.

Revision ID: 001
Revises: 
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create issues table
    op.create_table(
        'issues',
        sa.Column('issue_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('source', sa.String(50), nullable=False),
        sa.Column('source_ref', sa.String(255), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('description', sa.Text),
        sa.Column('category', sa.String(50), nullable=False),
        sa.Column('severity', sa.String(20), nullable=False),
        sa.Column('priority', sa.String(10), nullable=False),
        sa.Column('status', sa.String(30), nullable=False, server_default='DETECTED'),
        sa.Column('application_ids', postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=False, server_default='{}'),
        sa.Column('service_ids', postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=False, server_default='{}'),
        sa.Column('environment', sa.String(50)),
        sa.Column('error_message', sa.Text),
        sa.Column('endpoints', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('reproduction_info', sa.Text),
        sa.Column('workflow_id', sa.String(255)),
        sa.Column('correlation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('parent_issue_id', postgresql.UUID(as_uuid=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('completed_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('source', 'source_ref', name='uq_issues_source_ref'),
        sa.ForeignKeyConstraint(['parent_issue_id'], ['issues.issue_id'], name='fk_issues_parent'),
    )
    
    op.create_index('idx_issues_status', 'issues', ['status'])
    op.create_index('idx_issues_correlation', 'issues', ['correlation_id'])
    op.create_index('idx_issues_application', 'issues', ['application_ids'], postgresql_using='gin')
    op.create_index('idx_issues_service', 'issues', ['service_ids'], postgresql_using='gin')
    op.create_index('idx_issues_workflow', 'issues', ['workflow_id'])
    
    # Create issue_lifecycle table
    op.create_table(
        'issue_lifecycle',
        sa.Column('id', sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column('issue_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('from_state', sa.String(30)),
        sa.Column('to_state', sa.String(30), nullable=False),
        sa.Column('actor', sa.String(100), nullable=False),
        sa.Column('metadata', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.ForeignKeyConstraint(['issue_id'], ['issues.issue_id'], name='fk_issue_lifecycle_issue'),
    )
    
    op.create_index('idx_issue_lifecycle_issue', 'issue_lifecycle', ['issue_id'])
    
    # Create applications table
    op.create_table(
        'applications',
        sa.Column('application_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('name', sa.String(200), nullable=False, unique=True),
        sa.Column('description', sa.Text),
        sa.Column('business_owner', sa.String(100)),
        sa.Column('technical_owner', sa.String(100)),
        sa.Column('slack_channels', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('github_repos', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('confluence_spaces', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('tech_stack', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('environments', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('test_suites', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
    )
    
    # Create services table
    op.create_table(
        'services',
        sa.Column('service_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('application_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('api_endpoints', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('repository', sa.String(500)),
        sa.Column('runtime', sa.String(100)),
        sa.Column('database_dependencies', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('cache_dependencies', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('messaging_dependencies', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('external_integrations', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('ownership', sa.String(100)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.ForeignKeyConstraint(['application_id'], ['applications.application_id'], name='fk_services_application'),
        sa.UniqueConstraint('application_id', 'name', name='uq_services_app_name'),
    )
    
    op.create_index('idx_services_application', 'services', ['application_id'])
    
    # Create dependencies table
    op.create_table(
        'dependencies',
        sa.Column('dependency_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('source_type', sa.String(30), nullable=False),
        sa.Column('source_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('target_type', sa.String(30), nullable=False),
        sa.Column('target_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('relationship', sa.String(200)),
        sa.Column('criticality', sa.String(20), nullable=False, server_default='medium'),
        sa.Column('version', sa.String(50)),
        sa.Column('environments', postgresql.ARRAY(sa.Text), nullable=False, server_default='{}'),
        sa.Column('verified_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.UniqueConstraint('source_type', 'source_id', 'target_type', 'target_id', name='uq_dependencies_unique'),
    )
    
    op.create_index('idx_dependencies_source', 'dependencies', ['source_type', 'source_id'])
    op.create_index('idx_dependencies_target', 'dependencies', ['target_type', 'target_id'])
    
    # Create environments table
    op.create_table(
        'environments',
        sa.Column('environment_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('name', sa.String(100), nullable=False, unique=True),
        sa.Column('display_name', sa.String(200)),
        sa.Column('type', sa.String(30), nullable=False),
        sa.Column('application_versions', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('service_versions', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('config_references', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('database_dependencies', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('messaging_dependencies', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('credentials_refs', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('test_fixtures', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('health_checks', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('automation_capabilities', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
    )
    
    # Create test_executions table
    op.create_table(
        'test_executions',
        sa.Column('execution_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('issue_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('workflow_id', sa.String(255)),
        sa.Column('test_type', sa.String(30), nullable=False),
        sa.Column('target_service_id', postgresql.UUID(as_uuid=True)),
        sa.Column('environment', sa.String(50), nullable=False),
        sa.Column('test_selection_criteria', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('status', sa.String(30), nullable=False, server_default='PENDING'),
        sa.Column('results', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('evidence', postgresql.JSONB, nullable=False, server_default='{}'),
        sa.Column('started_at', sa.DateTime(timezone=True)),
        sa.Column('completed_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.ForeignKeyConstraint(['issue_id'], ['issues.issue_id'], name='fk_test_executions_issue'),
        sa.ForeignKeyConstraint(['target_service_id'], ['services.service_id'], name='fk_test_executions_service'),
    )
    
    op.create_index('idx_test_executions_issue', 'test_executions', ['issue_id'])
    op.create_index('idx_test_executions_workflow', 'test_executions', ['workflow_id'])
    
    # Create generated_tests table
    op.create_table(
        'generated_tests',
        sa.Column('test_id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('issue_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('execution_id', postgresql.UUID(as_uuid=True)),
        sa.Column('service_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('test_type', sa.String(30), nullable=False),
        sa.Column('file_path', sa.String(500), nullable=False),
        sa.Column('test_code', sa.Text, nullable=False),
        sa.Column('detects_defect', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('validation_status', sa.String(30), nullable=False, server_default='PENDING'),
        sa.Column('pr_url', sa.String(500)),
        sa.Column('pr_status', sa.String(30)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('validated_at', sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(['issue_id'], ['issues.issue_id'], name='fk_generated_tests_issue'),
        sa.ForeignKeyConstraint(['execution_id'], ['test_executions.execution_id'], name='fk_generated_tests_execution'),
        sa.ForeignKeyConstraint(['service_id'], ['services.service_id'], name='fk_generated_tests_service'),
    )
    
    op.create_index('idx_generated_tests_issue', 'generated_tests', ['issue_id'])
    
    # Create flaky_test_stats table
    op.create_table(
        'flaky_test_stats',
        sa.Column('id', sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column('test_file_path', sa.String(500), nullable=False),
        sa.Column('test_function', sa.String(200), nullable=False),
        sa.Column('service_id', postgresql.UUID(as_uuid=True)),
        sa.Column('total_runs', sa.Integer, nullable=False, server_default='0'),
        sa.Column('failed_runs', sa.Integer, nullable=False, server_default='0'),
        sa.Column('flake_rate', sa.Numeric(5, 4), nullable=False, server_default='0'),
        sa.Column('last_run_at', sa.DateTime(timezone=True)),
        sa.Column('last_failed_at', sa.DateTime(timezone=True)),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.ForeignKeyConstraint(['service_id'], ['services.service_id'], name='fk_flaky_test_stats_service'),
        sa.UniqueConstraint('test_file_path', 'test_function', 'service_id', name='uq_flaky_test_stats_unique'),
    )


def downgrade() -> None:
    op.drop_table('flaky_test_stats')
    op.drop_table('generated_tests')
    op.drop_table('test_executions')
    op.drop_table('environments')
    op.drop_table('dependencies')
    op.drop_table('services')
    op.drop_table('applications')
    op.drop_table('issue_lifecycle')
    op.drop_table('issues')