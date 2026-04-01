# Implementation Tasks: AI Repo Automation Platform

## Phase 1: Project Foundation & Setup

### 1.1 Initialize Project Structure
- [ ] Create root directory structure (backend/, frontend/, docker/)
- [ ] Initialize backend Python project with pyproject.toml
- [ ] Initialize frontend Next.js 14+ project with TypeScript
- [ ] Create docker-compose.yml for local development
- [ ] Set up .gitignore files for Python and Node.js
- [ ] Create README.md with setup instructions

### 1.2 Backend Foundation
- [ ] Set up FastAPI application with main.py
- [ ] Configure Pydantic v2 settings and validation
- [ ] Create config.py for environment variables
- [ ] Set up project structure (api/, models/, services/, workers/, utils/)
- [ ] Configure CORS middleware for frontend origin
- [ ] Add health check endpoint (/api/health)

### 1.3 Frontend Foundation
- [ ] Set up Next.js App Router structure
- [ ] Configure Tailwind CSS and shadcn/ui
- [ ] Create TypeScript types file (types.ts)
- [ ] Set up API client utilities
- [ ] Configure environment variables (.env.local)
- [ ] Create layout and basic routing structure

### 1.4 Development Environment
- [ ] Create Dockerfile for backend (Python 3.11-slim)
- [ ] Create Dockerfile for frontend (Node 20-alpine)
- [ ] Configure docker-compose with all services
- [ ] Set up hot-reload for development
- [ ] Create development scripts (start, stop, logs)
- [ ] Document local setup process

## Phase 2: Data Models & IBM MQ Integration

### 2.1 Backend Data Models
- [ ] Create JobCreate Pydantic model with validation
- [ ] Create JobStatus enum with all states
- [ ] Create StepInfo model for step tracking
- [ ] Create JobResponse model for API responses
- [ ] Create Plan and PlanStep models
- [ ] Create ApprovalRequest model
- [ ] Create RepoAnalysis model
- [ ] Create LogEntry model

### 2.2 Frontend TypeScript Types
- [ ] Define JobStatus type union
- [ ] Define TestMode type union
- [ ] Create JobCreateRequest interface
- [ ] Create StepInfo interface
- [ ] Create JobResponse interface
- [ ] Create PlanStep and Plan interfaces
- [ ] Create LogEntry interface
- [ ] Export all types from types.ts

### 2.3 IBM MQ Connection Setup
- [ ] Install pymqi library and dependencies
- [ ] Create IBM MQ connection manager class
- [ ] Implement connection pooling
- [ ] Add connection health check
- [ ] Configure queue manager (EKYCINDSIT.QM)
- [ ] Set up channel (EKYCINDSIT.SVRCONN)
- [ ] Test connection to 10.121.3.78:62005

### 2.4 IBM MQ Queue Operations
- [ ] Implement job queue producer (EKYCINDSIT.IN)
- [ ] Implement job queue consumer for worker
- [ ] Create message serialization utilities
- [ ] Add error handling and retry logic
- [ ] Implement message TTL (24 hours)
- [ ] Add queue depth monitoring
- [ ] Test end-to-end message flow

### 2.5 IBM MQ Topic Operations
- [ ] Implement log topic publisher (ARAP/LOGS/<job_id>)
- [ ] Implement log topic subscriber for SSE
- [ ] Create state topic publisher (ARAP/STATE/<job_id>)
- [ ] Implement approval queue (ARAP.APPROVAL.<job_id>)
- [ ] Add topic subscription management
- [ ] Test pub/sub with multiple subscribers

## Phase 3: Backend API Implementation

### 3.1 Job Creation Endpoint
- [ ] Implement POST /api/jobs endpoint
- [ ] Add request validation with Pydantic
- [ ] Generate UUID v4 for job_id
- [ ] Store job in in-memory/SQLite store
- [ ] Enqueue job message to IBM MQ
- [ ] Return 201 with job_id and status
- [ ] Add error handling (400, 422, 503)

### 3.2 Job Status Endpoint
- [ ] Implement GET /api/jobs/{job_id} endpoint
- [ ] Retrieve job from state store
- [ ] Return JobResponse with all step details
- [ ] Handle 404 for missing jobs
- [ ] Add caching headers
- [ ] Test with various job states

### 3.3 Log Streaming Endpoint (SSE)
- [ ] Implement GET /api/jobs/{job_id}/logs SSE endpoint
- [ ] Subscribe to IBM MQ log topic
- [ ] Stream log events to client
- [ ] Implement heartbeat (every 15s)
- [ ] Add step_change events
- [ ] Add job_complete events
- [ ] Handle client disconnection
- [ ] Test with multiple concurrent clients

### 3.4 Plan Retrieval Endpoint
- [ ] Implement GET /api/jobs/{job_id}/plan endpoint
- [ ] Retrieve plan from state store
- [ ] Validate job is in WAITING_APPROVAL state
- [ ] Return Plan with all steps
- [ ] Handle 404 and 409 errors
- [ ] Test with generated plans

### 3.5 Approval Endpoint
- [ ] Implement POST /api/jobs/{job_id}/approve endpoint
- [ ] Validate ApprovalRequest body
- [ ] Check job is in WAITING_APPROVAL state
- [ ] Put approval message to IBM MQ queue
- [ ] Update job status to APPROVED/REJECTED
- [ ] Return updated status
- [ ] Handle 404 and 409 errors
- [ ] Test approval and rejection flows

### 3.6 Stop Endpoint
- [ ] Implement POST /api/jobs/{job_id}/stop endpoint
- [ ] Validate job is not already completed
- [ ] Send stop signal to worker via IBM MQ
- [ ] Update job status to CANCELLED
- [ ] Trigger container cleanup
- [ ] Return updated status
- [ ] Handle 404 and 409 errors

### 3.7 Job State Management
- [ ] Create in-memory job store with dict
- [ ] Implement SQLite fallback for persistence
- [ ] Add job state update methods
- [ ] Implement step status tracking
- [ ] Add TTL cleanup (24 hours)
- [ ] Create state synchronization with IBM MQ
- [ ] Test concurrent state updates

## Phase 4: Worker Implementation

### 4.1 Worker Foundation
- [ ] Create worker.py main entry point
- [ ] Implement IBM MQ consumer loop
- [ ] Add graceful shutdown handling
- [ ] Create job processing orchestrator
- [ ] Implement logging to IBM MQ topics
- [ ] Add error recovery mechanisms
- [ ] Test worker startup and shutdown

### 4.2 Docker Sandbox Manager
- [ ] Install Docker SDK for Python
- [ ] Create container manager class
- [ ] Implement container creation with limits
- [ ] Add volume mounting for workspace
- [ ] Configure network isolation
- [ ] Implement container cleanup
- [ ] Add timeout handling
- [ ] Test container lifecycle

### 4.3 Step 1: Clone Repository
- [ ] Implement git clone with subprocess
- [ ] Use shallow clone (--depth 1 --single-branch)
- [ ] Add authentication with PAT
- [ ] Validate clone success
- [ ] Log file count and size
- [ ] Handle clone failures
- [ ] Test with various repo sizes

### 4.4 Step 2: Branch Setup
- [ ] Implement git checkout base branch
- [ ] Create feature branch (feature/arap-<job_id>)
- [ ] Configure git user from job input
- [ ] Validate branch creation
- [ ] Log branch information
- [ ] Handle branch conflicts
- [ ] Test branch operations

### 4.5 Step 3: Repository Analysis
- [ ] Implement directory tree walker
- [ ] Create language detection logic
- [ ] Detect build tools (pom.xml, package.json, etc.)
- [ ] Detect test frameworks
- [ ] Extract key files for AI context
- [ ] Generate RepoAnalysis model
- [ ] Log analysis results
- [ ] Test with multiple languages

### 4.6 Step 4: AI Plan Generation
- [ ] Set up Azure OpenAI client
- [ ] Create prompt template for plan generation
- [ ] Include repo structure and task in prompt
- [ ] Request structured JSON output
- [ ] Parse response into Plan model
- [ ] Validate plan structure
- [ ] Store plan in state
- [ ] Handle AI API failures
- [ ] Test with various task descriptions

### 4.7 Step 5: Approval Gate
- [ ] Update job status to WAITING_APPROVAL
- [ ] Publish plan to state store
- [ ] Block on approval queue (ARAP.APPROVAL.<job_id>)
- [ ] Implement 30-minute timeout
- [ ] Handle approval/rejection
- [ ] Log approval decision
- [ ] Continue or abort based on decision
- [ ] Test timeout and both outcomes

### 4.8 Step 6: Code Modification
- [ ] Implement CREATE file operation
- [ ] Implement MODIFY file operation with diff
- [ ] Implement DELETE file operation
- [ ] Validate file paths (prevent traversal)
- [ ] Preserve file permissions
- [ ] Log each operation
- [ ] Handle file operation errors
- [ ] Test all operation types

### 4.9 Step 7: Test Execution
- [ ] Implement NEW test mode (AI generates tests)
- [ ] Implement EXISTING test mode (auto-detect runner)
- [ ] Implement SKIP test mode
- [ ] Detect test command from repo analysis
- [ ] Execute tests in container
- [ ] Capture test output
- [ ] Parse test results
- [ ] Handle test failures
- [ ] Test all three modes

### 4.10 Step 8: Commit and Push
- [ ] Implement git add all changes
- [ ] Create commit with user message
- [ ] Configure commit author from job input
- [ ] Push to remote with PAT auth
- [ ] Handle push failures
- [ ] Log commit SHA
- [ ] Test commit and push flow

### 4.11 Step 9: PR Creation
- [ ] Set up Azure DevOps REST API client
- [ ] Implement PR creation endpoint call
- [ ] Set source and target branches
- [ ] Generate PR title from commit message
- [ ] Create PR description with job summary
- [ ] Handle API rate limits
- [ ] Store PR URL in job state
- [ ] Log PR creation
- [ ] Test PR creation

### 4.12 Step 10: Completion
- [ ] Update job status to COMPLETED
- [ ] Publish completion event
- [ ] Clean up workspace files
- [ ] Stop and remove container
- [ ] Log final summary
- [ ] Handle cleanup errors
- [ ] Test completion flow

### 4.13 Error Handling
- [ ] Implement retry logic (3 attempts)
- [ ] Add exponential backoff
- [ ] Create error taxonomy
- [ ] Update job status on failures
- [ ] Log detailed error information
- [ ] Clean up on any failure
- [ ] Test various failure scenarios

## Phase 5: Frontend - Landing Page

### 5.1 Landing Page Layout
- [ ] Create app/page.tsx for landing page
- [ ] Design form layout with Tailwind
- [ ] Add ARAP branding and title
- [ ] Create responsive grid for form fields
- [ ] Add submit button with loading state
- [ ] Style with shadcn/ui components

### 5.2 Form Fields
- [ ] Create user name input with validation
- [ ] Create email input with validation
- [ ] Create repository URL input
- [ ] Create branch name input
- [ ] Create task description textarea
- [ ] Create test mode select dropdown
- [ ] Create commit message input
- [ ] Create PAT token password input

### 5.3 Form Validation
- [ ] Set up React Hook Form
- [ ] Configure Zod validation schema
- [ ] Add field-level validation
- [ ] Display validation errors
- [ ] Prevent submission with invalid data
- [ ] Test all validation rules

### 5.4 Form Submission
- [ ] Implement form submit handler
- [ ] Call POST /api/jobs endpoint
- [ ] Show loading spinner during submission
- [ ] Handle success response
- [ ] Redirect to dashboard with job_id
- [ ] Handle error responses
- [ ] Display error messages
- [ ] Test submission flow

## Phase 6: Frontend - Dashboard

### 6.1 Dashboard Layout
- [ ] Create app/dashboard/[jobId]/page.tsx
- [ ] Implement split-screen layout (50/50)
- [ ] Add responsive breakpoints
- [ ] Create header with job ID and status
- [ ] Add stop button in header
- [ ] Style with Tailwind

### 6.2 Left Panel - Timeline
- [ ] Create StepTimeline component
- [ ] Display 10 steps vertically
- [ ] Show step status icons (pending/running/success/failed)
- [ ] Display step labels
- [ ] Show duration for completed steps
- [ ] Highlight current step
- [ ] Add expandable details per step
- [ ] Implement auto-scroll to current step

### 6.3 Right Panel - Terminal
- [ ] Install and configure xterm.js
- [ ] Create Terminal component
- [ ] Initialize xterm instance
- [ ] Configure terminal theme
- [ ] Add scrollback buffer
- [ ] Implement search functionality
- [ ] Add copy-to-clipboard
- [ ] Style terminal container

### 6.4 SSE Log Streaming
- [ ] Create SSE client hook (useLogStream)
- [ ] Connect to /api/jobs/{id}/logs
- [ ] Handle log events
- [ ] Handle step_change events
- [ ] Handle job_complete events
- [ ] Handle heartbeat events
- [ ] Reconnect on disconnect
- [ ] Write logs to xterm terminal
- [ ] Test with long-running jobs

### 6.5 Job Status Polling
- [ ] Create useJobStatus hook
- [ ] Poll GET /api/jobs/{id} every 2s
- [ ] Update timeline with step info
- [ ] Handle status changes
- [ ] Stop polling on completion
- [ ] Handle errors
- [ ] Test polling behavior

### 6.6 Plan Viewer
- [ ] Create PlanViewer component
- [ ] Fetch plan from /api/jobs/{id}/plan
- [ ] Display plan summary
- [ ] Show risk level badge
- [ ] List all plan steps
- [ ] Show file paths and actions
- [ ] Display diffs for MODIFY operations
- [ ] Add syntax highlighting for code
- [ ] Create approve/reject buttons
- [ ] Test plan display

### 6.7 Approval Flow
- [ ] Implement approve button handler
- [ ] Implement reject button handler
- [ ] Show confirmation dialog
- [ ] Call POST /api/jobs/{id}/approve
- [ ] Update UI on approval
- [ ] Handle rejection with feedback
- [ ] Disable buttons after decision
- [ ] Test both flows

### 6.8 Stop Functionality
- [ ] Implement stop button handler
- [ ] Show confirmation dialog
- [ ] Call POST /api/jobs/{id}/stop
- [ ] Update UI to show cancellation
- [ ] Disable stop button after use
- [ ] Test stop during various steps

### 6.9 Completion State
- [ ] Detect job completion
- [ ] Display success message
- [ ] Show PR link if available
- [ ] Add "Start New Job" button
- [ ] Handle failure states
- [ ] Show error details
- [ ] Test all completion scenarios

## Phase 7: Integration & Testing

### 7.1 End-to-End Integration
- [ ] Test full job flow from submission to PR
- [ ] Verify all 10 steps execute correctly
- [ ] Test approval and rejection paths
- [ ] Test stop functionality
- [ ] Verify log streaming works
- [ ] Test with multiple concurrent jobs
- [ ] Validate PR creation in Azure DevOps

### 7.2 Error Scenario Testing
- [ ] Test invalid repository URL
- [ ] Test invalid PAT token
- [ ] Test network failures
- [ ] Test IBM MQ disconnection
- [ ] Test Docker daemon unavailable
- [ ] Test Azure DevOps API failures
- [ ] Test timeout scenarios
- [ ] Verify error messages are clear

### 7.3 Performance Testing
- [ ] Measure job creation latency
- [ ] Measure log streaming latency
- [ ] Test with large repositories
- [ ] Test with many file changes
- [ ] Measure container startup time
- [ ] Test concurrent job execution
- [ ] Verify performance targets met

### 7.4 Security Testing
- [ ] Verify PAT tokens are encrypted
- [ ] Test input validation on all endpoints
- [ ] Test file path sanitization
- [ ] Verify credentials not logged
- [ ] Test container isolation
- [ ] Verify CORS configuration
- [ ] Test for injection vulnerabilities

### 7.5 Unit Tests
- [ ] Write tests for Pydantic models
- [ ] Write tests for API endpoints
- [ ] Write tests for IBM MQ operations
- [ ] Write tests for worker steps
- [ ] Write tests for Docker operations
- [ ] Write tests for git operations
- [ ] Achieve >80% code coverage

### 7.6 Frontend Tests
- [ ] Write tests for form validation
- [ ] Write tests for API client
- [ ] Write tests for SSE hook
- [ ] Write tests for components
- [ ] Test responsive layouts
- [ ] Test accessibility
- [ ] Achieve >70% coverage

## Phase 8: Deployment & Documentation

### 8.1 Docker Compose Production
- [ ] Create production docker-compose.yml
- [ ] Configure environment variables
- [ ] Set resource limits
- [ ] Add health checks
- [ ] Configure restart policies
- [ ] Set up logging drivers
- [ ] Test production deployment

### 8.2 Configuration Management
- [ ] Document all environment variables
- [ ] Create .env.example files
- [ ] Add configuration validation
- [ ] Document IBM MQ setup
- [ ] Document Azure DevOps setup
- [ ] Create configuration guide

### 8.3 Documentation
- [ ] Write comprehensive README
- [ ] Document API endpoints (OpenAPI)
- [ ] Create user guide
- [ ] Write deployment guide
- [ ] Document troubleshooting steps
- [ ] Add architecture diagrams
- [ ] Create video walkthrough

### 8.4 Monitoring & Observability
- [ ] Add structured logging
- [ ] Implement metrics collection
- [ ] Create health check dashboard
- [ ] Add job statistics tracking
- [ ] Set up error alerting
- [ ] Document monitoring setup

### 8.5 Final Polish
- [ ] Review and fix UI/UX issues
- [ ] Optimize performance bottlenecks
- [ ] Clean up code and comments
- [ ] Update all dependencies
- [ ] Run security audit
- [ ] Perform final testing
- [ ] Tag v1.0.0 release

## Estimated Effort

- Phase 1: 8 hours
- Phase 2: 12 hours
- Phase 3: 16 hours
- Phase 4: 40 hours
- Phase 5: 12 hours
- Phase 6: 24 hours
- Phase 7: 24 hours
- Phase 8: 16 hours

**Total: ~152 hours**
