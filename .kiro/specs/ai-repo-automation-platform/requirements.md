# Requirements Document: AI Repo Automation Platform

## Business Requirements

### BR-1: Automated Code Changes
The system shall enable users to automate repository code changes through AI-powered planning and deterministic execution, reducing manual development time for repetitive tasks.

### BR-2: Human-in-the-Loop Control
The system shall require explicit user approval before applying any code changes, ensuring users maintain full control over AI-generated modifications.

### BR-3: Transparency and Visibility
The system shall provide real-time visibility into all operations through live terminal streaming, enabling users to monitor and understand every action taken.

### BR-4: Azure DevOps Integration
The system shall integrate with Azure DevOps repositories and Pull Request workflows, supporting existing enterprise development processes.

## Functional Requirements

### FR-1: Job Submission
The system shall provide a web form accepting:
- User name and email
- Azure DevOps repository URL
- Source branch name
- Task description (10-5000 characters)
- Test mode selection (NEW/EXISTING/SKIP)
- Commit message
- Personal Access Token (PAT)

### FR-2: Repository Analysis
The system shall automatically detect:
- Primary programming language
- Build tool (Maven, Gradle, npm, etc.)
- Test framework
- Project structure and key files

### FR-3: AI Plan Generation
The system shall generate a structured execution plan containing:
- High-level summary
- File-level operations (CREATE/MODIFY/DELETE)
- Reasoning for each change
- Risk assessment (low/medium/high)
- Estimated files changed count

### FR-4: Approval Gate
The system shall:
- Display the generated plan to users
- Block execution until approval/rejection
- Accept optional feedback on rejection
- Timeout after 30 minutes of inactivity

### FR-5: Code Modification
The system shall execute approved plans by:
- Creating new files with specified content
- Modifying existing files using provided diffs
- Deleting specified files
- Preserving file permissions and structure

### FR-6: Test Execution
The system shall support three test modes:
- **NEW**: AI generates tests and executes them
- **EXISTING**: Auto-detect and run existing tests
- **SKIP**: Skip testing entirely

### FR-7: Git Operations
The system shall:
- Clone repositories with shallow clone (--depth 1)
- Create feature branches: `feature/arap-<job_id>`
- Commit changes with user-provided message
- Push to remote repository
- Handle authentication via PAT

### FR-8: Pull Request Creation
The system shall create Azure DevOps Pull Requests with:
- Source: feature branch
- Target: user-specified branch
- Title derived from commit message
- Description including job summary

### FR-9: Real-Time Logging
The system shall stream logs to users showing:
- Command outputs (stdout/stderr)
- Step transitions
- Error messages
- Timestamps and log levels

### FR-10: Job Control
The system shall allow users to:
- Stop running jobs at any time
- View job status and progress
- Access historical logs
- See PR links upon completion

## Non-Functional Requirements

### NFR-1: Performance
- Job creation response: < 500ms
- Log streaming latency: < 100ms
- Approval gate response: < 1 second
- Container stop time: < 10 seconds

### NFR-2: Scalability
- Support concurrent job execution (multiple workers)
- Handle repositories up to 1GB in size
- Process up to 100 concurrent jobs

### NFR-3: Security
- Encrypt PAT tokens at rest
- Never log sensitive credentials
- Isolate job execution in Docker containers
- Validate all user inputs
- Sanitize file paths to prevent directory traversal

### NFR-4: Reliability
- Automatic retry for transient failures (3 attempts)
- Exponential backoff for API rate limits
- Graceful degradation on test failures
- Automatic workspace cleanup
- Container cleanup on any failure

### NFR-5: Maintainability
- Comprehensive logging at all levels
- Clear error messages with actionable guidance
- Modular architecture for easy updates
- Type-safe data models (Pydantic/TypeScript)

### NFR-6: Usability
- Intuitive web interface
- Clear progress indicators
- Responsive design for desktop/tablet
- Accessible terminal output
- Helpful error messages

## User Stories

### US-1: Submit Job
**As a** developer  
**I want to** submit my repository URL and task description  
**So that** the system can analyze and plan changes

**Acceptance Criteria:**
- Form validates all required fields
- PAT token is masked in UI
- Job ID is generated and displayed
- User is redirected to dashboard

### US-2: Review Plan
**As a** developer  
**I want to** see a detailed execution plan before changes are made  
**So that** I can verify the AI's approach is correct

**Acceptance Criteria:**
- Plan shows all file operations
- Each operation includes reasoning
- Risk level is clearly indicated
- Approve/Reject buttons are prominent

### US-3: Monitor Progress
**As a** developer  
**I want to** watch live terminal output during execution  
**So that** I know exactly what's happening

**Acceptance Criteria:**
- Logs appear within 100ms of generation
- Terminal is scrollable and searchable
- Log levels are color-coded
- Timestamps are displayed

### US-4: Stop Execution
**As a** developer  
**I want to** stop a running job at any time  
**So that** I can prevent unwanted changes

**Acceptance Criteria:**
- Stop button is always visible
- Container stops within 10 seconds
- Job status updates to CANCELLED
- Workspace is cleaned up

### US-5: Access Pull Request
**As a** developer  
**I want to** get a direct link to the created PR  
**So that** I can review and merge changes

**Acceptance Criteria:**
- PR link appears on completion
- Link opens Azure DevOps in new tab
- PR contains correct metadata
- Feature branch is properly named

## System Constraints

### SC-1: IBM MQ Dependency
The system requires access to IBM MQ at `10.121.3.78:62005` with queue manager `EKYCINDSIT.QM`.

### SC-2: Docker Requirement
The system requires Docker daemon access for container-based execution.

### SC-3: Azure DevOps Only
MVP supports only Azure DevOps repositories (not GitHub/GitLab/Bitbucket).

### SC-4: Language Support
Initial support limited to: Python, Java (Maven/Gradle), Node.js, Go.

### SC-5: Single User
MVP is single-user (no authentication, authorization, or multi-tenancy).

## Out of Scope (MVP)

- Multi-repository orchestration
- GitHub/GitLab/Bitbucket support
- Team collaboration features
- Job history and analytics
- Webhook-triggered jobs
- Custom Docker images per language
- Advanced git operations (rebase, squash)
- Code review automation
- Notification system (email/Slack)

## Success Metrics

- Job completion rate: > 85%
- Average job duration: < 5 minutes
- User approval rate: > 70%
- Test pass rate: > 80%
- PR creation success: > 95%
- System uptime: > 99%

## Compliance and Standards

- Follow Azure DevOps API best practices
- Adhere to Docker security guidelines
- Implement OWASP input validation
- Use semantic versioning for releases
- Maintain OpenAPI specification for API
