# Phase 3 — Application Registry and Knowledge Management

**Objective:** Build the structured application/service registry and knowledge retrieval foundation.

## Item 3.1 — Implement application registry

**Summary:** Store authoritative information about monitored applications.

**Implementation details:**
- Create application records with names, descriptions, owners, repositories, Slack channels, technology stack, documentation links, environments, and test suites.
- Support multiple applications.
- Provide CRUD APIs.
- Register the initial web application and distributed backend application.

**Acceptance criteria:**
- Both initial applications are registered.
- Application information can be retrieved by ID.
- Slack channels can be mapped to applications.

## Item 3.2 — Implement service and dependency registry

**Summary:** Represent services and their relationships to databases, messaging systems, caches, APIs, and external dependencies.

**Implementation details:**
- Create service records linked to parent applications.
- Store owners, repositories, endpoints, runtime, and dependencies.
- Represent dependency relationships as directed edges.
- Track environment applicability, criticality, version, and last verification.
- Support direct and transitive dependency queries.

**Acceptance criteria:**
- Services can be associated with applications.
- Dependency relationships can be queried.
- The system can identify direct and transitive dependencies.

## Item 3.3 — Implement Pinecone knowledge index

**Summary:** Provide semantic retrieval for architecture documents, historical defects, and troubleshooting procedures.

**Implementation details:**
- Configure Pinecone index and embedding model.
- Confirm embedding dimensions are compatible.
- Define document chunking and metadata conventions.
- Include application ID, service ID, document type, source ID, version, status, and validity dates.
- Implement upsert, search, filtering, and archival operations.

**Acceptance criteria:**
- Documents can be indexed and retrieved.
- Searches can be restricted to relevant applications and services.
- Metadata filters prevent unrelated knowledge from being returned.

## Item 3.4 — Implement knowledge ingestion

**Summary:** Ingest knowledge from initial sources.

**Implementation details:**
- Integrate Confluence, GitHub, and approved document sources.
- Preserve source identifiers and versions.
- Extract relevant text and metadata.
- Support incremental updates.
- Run ingestion workers in GKE.
- Avoid indexing duplicate content unnecessarily.

**Acceptance criteria:**
- Documents can be ingested from initial sources.
- Updates can be detected and reindexed.
- Source references are preserved.

## Item 3.5 — Implement knowledge lifecycle management

**Summary:** Keep knowledge current without losing valuable historical information.

**Implementation details:**
- Track created, updated, verified, and validity timestamps.
- Mark superseded architecture and configuration records.
- Preserve historical defects subject to retention policy.
- Implement event-driven invalidation when source systems change.
- Schedule weekly stale-knowledge validation.
- Retain detailed test artifacts for 90 days initially; retain summaries longer.

**Acceptance criteria:**
- Outdated records can be identified.
- Superseded knowledge remains distinguishable from current knowledge.
- Revalidation and invalidation events are recorded.

## Item 3.6 — Implement unified knowledge retrieval service

**Summary:** Give agents a consistent interface for retrieving structured metadata and semantic knowledge.

**Implementation details:**
- Provide APIs for application/service lookup.
- Provide dependency graph queries.
- Provide Pinecone semantic search.
- Apply application, service, environment, and version filters.
- Return source references and relevance information.

**Acceptance criteria:**
- Agents can retrieve application metadata and related knowledge through a common interface.
- Results include traceable sources.
- Retrieval respects scope and metadata filters.

**Phase completion:** Application metadata, service dependencies, and searchable knowledge are available to cloud-hosted agents.