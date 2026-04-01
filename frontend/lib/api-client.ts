// API client utilities for ARAP backend

import {
  JobCreateRequest,
  JobResponse,
  Plan,
  ApprovalRequest,
  RefineRequest,
} from "./types";

// Next.js inlines NEXT_PUBLIC_ env vars at build time
declare const process: { env: Record<string, string | undefined> };
const API_BASE_URL = process.env["NEXT_PUBLIC_API_URL"] ?? "http://localhost:8000";

class APIError extends Error {
  constructor(
    public status: number,
    public statusText: string,
    message: string
  ) {
    super(message);
    this.name = "APIError";
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let errorMessage = `HTTP ${response.status}: ${response.statusText}`;
    try {
      const errorData = await response.json();
      errorMessage = errorData.detail || errorData.message || errorMessage;
    } catch {
      // If JSON parsing fails, use default error message
    }
    throw new APIError(response.status, response.statusText, errorMessage);
  }

  return response.json();
}

export const apiClient = {
  /**
   * Create a new job
   */
  async createJob(data: JobCreateRequest): Promise<JobResponse> {
    const response = await fetch(`${API_BASE_URL}/api/jobs`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });

    return handleResponse<JobResponse>(response);
  },

  /**
   * Get job status and details
   */
  async getJob(jobId: string): Promise<JobResponse> {
    const response = await fetch(`${API_BASE_URL}/api/jobs/${jobId}`, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    });

    return handleResponse<JobResponse>(response);
  },

  /**
   * Get generated plan for a job
   */
  async getPlan(jobId: string): Promise<Plan> {
    const response = await fetch(`${API_BASE_URL}/api/jobs/${jobId}/plan`, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    });

    return handleResponse<Plan>(response);
  },

  /**
   * Approve or reject a plan
   */
  async approvePlan(
    jobId: string,
    approval: ApprovalRequest
  ): Promise<JobResponse> {
    const response = await fetch(`${API_BASE_URL}/api/jobs/${jobId}/approve`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(approval),
    });

    return handleResponse<JobResponse>(response);
  },

  /**
   * Request plan regeneration with additional instructions
   */
  async refineJob(jobId: string, body: RefineRequest): Promise<{ job_id: string; status: string }> {
    const response = await fetch(`${API_BASE_URL}/api/jobs/${jobId}/refine`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return handleResponse(response);
  },

  /**
   * Stop a running job
   */
  async stopJob(jobId: string): Promise<JobResponse> {
    const response = await fetch(`${API_BASE_URL}/api/jobs/${jobId}/stop`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
    });

    return handleResponse<JobResponse>(response);
  },

  /**
   * Get SSE endpoint URL for log streaming
   */
  getLogStreamUrl(jobId: string): string {
    return `${API_BASE_URL}/api/jobs/${jobId}/logs`;
  },

  /**
   * Health check
   */
  async healthCheck(): Promise<{ status: string }> {
    const response = await fetch(`${API_BASE_URL}/api/health`, {
      method: "GET",
    });

    return handleResponse<{ status: string }>(response);
  },
};

export { APIError };
