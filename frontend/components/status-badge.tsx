import type { JobStatus } from "@/lib/types";

interface StatusBadgeProps {
  status: JobStatus;
}

function getStatusStyle(status: JobStatus): string {
  switch (status) {
    case "RUNNING":
    case "CREATED":
    case "CLONING":
    case "BRANCH_SETUP":
    case "REPO_ANALYSIS":
    case "PLAN_GENERATED":
    case "APPROVED":
    case "CODE_MODIFICATION":
    case "TEST_EXECUTION":
    case "COMMIT_PUSH":
    case "PR_CREATED":
      return "bg-blue-600 text-blue-100";
    case "COMPLETED":
      return "bg-green-600 text-green-100";
    case "FAILED":
    case "TEST_FAILED":
      return "bg-red-600 text-red-100";
    case "CANCELLED":
    case "REJECTED":
      return "bg-gray-600 text-gray-100";
    case "WAITING_APPROVAL":
      return "bg-yellow-600 text-yellow-100";
    case "TIMED_OUT":
      return "bg-orange-600 text-orange-100";
    default:
      return "bg-gray-600 text-gray-100";
  }
}

export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${getStatusStyle(status)}`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}
