# Phase 2 — Slack Intake and Issue Queue

**Objective:** Monitor configured Slack channels, identify potential defects, normalize issue reports, and enqueue issues for investigation.

## Item 2.1 — Implement Slack integration

**Summary:** Connect the platform to Slack and monitor configured channels.

**Implementation details:**
- Use Slack Events API or Socket Mode.
- Support multiple configured channels.
- Capture messages, edits, replies, and relevant thread context.
- Store channel-to-application mappings.
- Deploy the listener as a cloud-hosted Python service.

**Acceptance criteria:**
- Messages from configured channels are received.
- Thread context can be retrieved.
- Each message is associated with its source channel and application where configured.

## Item 2.2 — Implement inexpensive message filtering

**Summary:** Monitor every message but avoid unnecessary Gemini calls.

**Implementation details:**
- Apply inexpensive rules-based filtering before invoking Gemini.
- Look for terms and patterns such as error, failure, broken, timeout, regression, unexpected behavior, HTTP error codes, stack traces, and incident references.
- Consider message structure, attachments, links, and thread context.
- Avoid rejecting messages solely because they lack obvious keywords.
- Make filtering rules configurable.
- Route ambiguous messages to classification when appropriate.

**Acceptance criteria:**
- All messages are captured.
- Obvious non-issue messages are filtered without Gemini.
- Potential issues proceed to classification.
- Filtering decisions and reasons are logged.

## Item 2.3 — Implement Gemini issue classification

**Summary:** Determine whether a message represents a potential QA issue.

**Implementation details:**
- Extract application, environment, issue description, expected behavior, actual behavior, affected endpoint, errors, and reporter where available.
- Classify issue category and confidence.
- Identify missing information.
- Do not invent facts.
- Route low-confidence cases for human review.

**Acceptance criteria:**
- Classification returns structured output.
- Confidence and missing information are recorded.
- Invalid model responses are handled safely.

## Item 2.4 — Implement issue normalization and persistence

**Summary:** Convert Slack reports into consistent issue records.

**Implementation details:**
- Create normalized issue records in Cloud SQL.
- Preserve source Slack channel, message ID, thread ID, and timestamps.
- Assign unique issue IDs.
- Track intake and classification status.

**Acceptance criteria:**
- Issues are persisted consistently.
- Source messages can be traced back to normalized issues.
- Reprocessing does not create duplicate records.

## Item 2.5 — Implement duplicate detection

**Summary:** Prevent the same defect from triggering multiple investigations.

**Implementation details:**
- Use deterministic fingerprints based on application, error, endpoint, and issue details.
- Check Jira issue references when available.
- Use semantic similarity for likely duplicates when useful.
- Retain links to related Slack messages.
- Allow uncertain matches to be reviewed.

**Acceptance criteria:**
- Exact duplicates are detected.
- Likely duplicates can be associated with existing issues.
- Incorrect duplicate decisions can be corrected.

## Item 2.6 — Implement issue queue processing

**Summary:** Publish normalized issues to Pub/Sub for asynchronous investigation.

**Implementation details:**
- Publish eligible issues to the configured topic.
- Implement idempotent processing.
- Track queued, processing, failed, and completed intake states.
- Configure retries and dead-letter handling.

**Acceptance criteria:**
- Eligible issues enter the queue.
- Duplicate delivery does not start duplicate workflows.
- Failed messages can be inspected and reprocessed.

**Phase completion:** Slack messages are monitored, filtered, classified, normalized, deduplicated, and queued reliably.