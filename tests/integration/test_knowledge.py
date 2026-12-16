"""Integration tests for knowledge management (Pinecone)."""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime

from qa_agent.knowledge.pinecone_client import (
    KnowledgeRecord,
    PineconeClient,
    SearchResult,
    get_pinecone_client,
)
from qa_agent.knowledge.service import (
    IndexingResult,
    KnowledgeService,
    get_knowledge_service,
)
from qa_agent.shared.schemas import TestType


class TestKnowledgeRecord:
    """Tests for KnowledgeRecord."""

    def test_record_creation(self):
        """Test creating a knowledge record."""
        record = KnowledgeRecord(
            id="test-123",
            source_type="jira",
            source_id="JIRA-123",
            title="Test Issue",
            content="Test content",
            summary="Test summary",
            application_ids=["app-1"],
            service_ids=["svc-1"],
            tags=["bug", "api"],
        )
        
        assert record.id == "test-123"
        assert record.source_type == "jira"
        assert record.title == "Test Issue"


class TestPineconeClient:
    """Tests for PineconeClient."""

    @pytest.fixture
    def mock_pinecone(self):
        """Mock Pinecone client."""
        with patch("qa_agent.knowledge.pinecone_client.Pinecone") as mock:
            client = MagicMock()
            index = MagicMock()
            client.Index.return_value = index
            client.list_indexes.return_value = []
            mock.return_value = client
            yield client, index

    @pytest.mark.asyncio
    async def test_client_initialization(self, mock_pinecone):
        """Test Pinecone client initialization."""
        client, index = mock_pinecone
        
        pc = PineconeClient()
        pc.settings.pinecone.api_key = "test-key"
        pc.settings.pinecone.index_name = "test-index"
        pc.settings.pinecone.environment = "us-east-1-aws"
        pc.settings.pinecone.namespace = "test"
        
        # Mock index creation
        client.create_index = MagicMock()
        client.describe_index.return_value.status.ready = True
        
        await pc.initialize_index()
        
        client.create_index.assert_called_once()

    @pytest.mark.asyncio
    async def test_upsert_record(self, mock_pinecone):
        """Test upserting a record."""
        client, index = mock_pinecone
        
        pc = PineconeClient()
        pc.settings.pinecone.api_key = "test-key"
        pc.settings.pinecone.index_name = "test-index"
        pc.settings.pinecone.namespace = "test"
        
        # Mock embedding generation
        pc._generate_embedding = AsyncMock(return_value=[0.1] * 768)
        
        record = KnowledgeRecord(
            id="test-123",
            source_type="jira",
            source_id="JIRA-123",
            title="Test Issue",
            content="Test content",
        )
        
        result = await pc.upsert_record(record)
        
        assert result is True
        index.upsert.assert_called_once()

    @pytest.mark.asyncio
    async def test_search(self, mock_pinecone):
        """Test semantic search."""
        client, index = mock_pinecone
        
        pc = PineconeClient()
        pc.settings.pinecone.api_key = "test-key"
        pc.settings.pinecone.index_name = "test-index"
        pc.settings.pinecone.namespace = "test"
        
        # Mock embedding generation
        pc._generate_embedding = AsyncMock(return_value=[0.1] * 768)
        
        # Mock search results
        match = MagicMock()
        match.id = "test-123"
        match.score = 0.95
        match.metadata = {
            "source_type": "jira",
            "source_id": "JIRA-123",
            "title": "Test Issue",
            "summary": "Test summary",
            "application_ids": ["app-1"],
            "service_ids": ["svc-1"],
            "tags": ["bug"],
            "created_at": "2024-01-15T10:30:00",
            "updated_at": "2024-01-15T10:30:00",
            "content_hash": "abc123",
        }
        
        index.query.return_value.matches = [match]
        
        results = await pc.search("test query", top_k=5)
        
        assert len(results) == 1
        assert results[0].record.id == "test-123"
        assert results[0].score == 0.95


class TestKnowledgeService:
    """Tests for KnowledgeService."""

    @pytest.fixture
    def mock_pinecone_client(self):
        """Mock Pinecone client for service tests."""
        with patch("qa_agent.knowledge.service.get_pinecone_client") as mock:
            client = MagicMock()
            mock.return_value = client
            yield client

    @pytest.mark.asyncio
    async def test_index_jira_ticket(self, mock_pinecone_client):
        """Test indexing a Jira ticket."""
        mock_pinecone_client.upsert_record = AsyncMock(return_value=True)
        
        service = KnowledgeService()
        service.client = mock_pinecone_client
        
        result = await service.index_jira_ticket(
            ticket_id="JIRA-123",
            title="Test Issue",
            description="Test description",
            status="Open",
            project_key="TEST",
            issue_type="Bug",
        )
        
        assert isinstance(result, IndexingResult)
        assert result.success is True
        assert result.source_type == "jira"
        mock_pinecone_client.upsert_record.assert_called_once()

    @pytest.mark.asyncio
    async def test_index_confluence_page(self, mock_pinecone_client):
        """Test indexing a Confluence page."""
        mock_pinecone_client.upsert_record = AsyncMock(return_value=True)
        
        service = KnowledgeService()
        service.client = mock_pinecone_client
        
        result = await service.index_confluence_page(
            page_id="12345",
            title="Architecture Doc",
            content="System architecture...",
            space_key="ARCH",
        )
        
        assert result.success is True
        assert result.source_type == "confluence"

    @pytest.mark.asyncio
    async def test_index_github_commit(self, mock_pinecone_client):
        """Test indexing a GitHub commit."""
        mock_pinecone_client.upsert_record = AsyncMock(return_value=True)
        
        service = KnowledgeService()
        service.client = mock_pinecone_client
        
        result = await service.index_github_commit(
            commit_sha="abc123",
            message="Fix bug in user API",
            repo="org/user-service",
            author="developer",
            files_changed=["src/api/users.py"],
        )
        
        assert result.success is True
        assert result.source_type == "github"

    @pytest.mark.asyncio
    async def test_search_for_issue(self, mock_pinecone_client):
        """Test searching for issue-related knowledge."""
        mock_pinecone_client.search = AsyncMock(return_value=[])
        
        service = KnowledgeService()
        service.client = mock_pinecone_client
        
        results = await service.search_for_issue(
            issue_title="API 500 error",
            issue_description="Users getting 500 on /users endpoint",
            error_message="Internal Server Error",
        )
        
        assert isinstance(results, dict)
        assert len(results) > 0  # Multiple queries executed


class TestSearchResult:
    """Tests for SearchResult."""

    def test_search_result_creation(self):
        """Test creating a search result."""
        record = KnowledgeRecord(
            id="test-123",
            source_type="jira",
            source_id="JIRA-123",
            title="Test Issue",
            content="Test content",
        )
        
        result = SearchResult(record=record, score=0.95)
        
        assert result.record.id == "test-123"
        assert result.score == 0.95