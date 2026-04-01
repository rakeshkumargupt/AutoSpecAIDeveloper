"use client";

import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "@/lib/api-client";
import { useState } from "react";

const schema = z.object({
  user_name: z.string().min(1, "Name is required").max(100),
  email: z.string().email("Invalid email address"),
  repo_url: z
    .string()
    .url("Must be a valid URL")
    .refine((u: string) => u.includes("dev.azure.com"), {
      message: "Must be an Azure DevOps URL",
    }),
  branch: z.string().min(1, "Branch is required").max(200),
  task_description: z
    .string()
    .min(10, "Description must be at least 10 characters")
    .max(5000),
  test_mode: z.enum(["NEW", "EXISTING", "SKIP"]),
  commit_message: z.string().min(1, "Commit message is required").max(500),
  pat_token: z.string().min(1, "PAT token is required"),
});

type FormData = z.infer<typeof schema>;

export default function HomePage() {
  const router = useRouter();
  const [apiError, setApiError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: {
      test_mode: "EXISTING",
      branch: "main",
    },
  });

  const onSubmit = async (data: FormData) => {
    setApiError(null);
    try {
      const job = await apiClient.createJob(data);
      router.push(`/dashboard/${job.job_id}`);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Failed to create job");
    }
  };

  return (
    <main className="min-h-screen bg-gray-950 flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-2xl">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-white mb-2">
            🚀 AI Repo Automation Platform
          </h1>
          <p className="text-gray-400 text-sm">
            Automate code changes in your Azure DevOps repository with AI
          </p>
        </div>

        {/* Card */}
        <div className="bg-gray-900 border border-gray-700 rounded-xl p-8">
          {apiError && (
            <div className="mb-6 px-4 py-3 bg-red-950 border border-red-700 rounded-lg text-red-300 text-sm">
              {apiError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
            {/* Name + Email */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">
                  Your Name
                </label>
                <input
                  {...register("user_name")}
                  placeholder="Jane Smith"
                  className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500"
                />
                {errors.user_name && (
                  <p className="text-red-400 text-sm mt-1">{errors.user_name.message}</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">
                  Email
                </label>
                <input
                  {...register("email")}
                  type="email"
                  placeholder="jane@example.com"
                  className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500"
                />
                {errors.email && (
                  <p className="text-red-400 text-sm mt-1">{errors.email.message}</p>
                )}
              </div>
            </div>

            {/* Repo URL */}
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Repository URL
              </label>
              <input
                {...register("repo_url")}
                placeholder="https://dev.azure.com/org/project/_git/repo"
                className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500"
              />
              {errors.repo_url && (
                <p className="text-red-400 text-sm mt-1">{errors.repo_url.message}</p>
              )}
            </div>

            {/* Branch + Test Mode */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">
                  Branch
                </label>
                <input
                  {...register("branch")}
                  placeholder="main"
                  className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500"
                />
                {errors.branch && (
                  <p className="text-red-400 text-sm mt-1">{errors.branch.message}</p>
                )}
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">
                  Test Mode
                </label>
                <select
                  {...register("test_mode")}
                  className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full focus:outline-none focus:border-blue-500"
                >
                  <option value="EXISTING">Run Existing Tests</option>
                  <option value="NEW">Generate New Tests</option>
                  <option value="SKIP">Skip Tests</option>
                </select>
                {errors.test_mode && (
                  <p className="text-red-400 text-sm mt-1">{errors.test_mode.message}</p>
                )}
              </div>
            </div>

            {/* Task Description */}
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Task Description
              </label>
              <textarea
                {...register("task_description")}
                rows={4}
                placeholder="Describe what changes you want the AI to make to the repository..."
                className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500 resize-none"
              />
              {errors.task_description && (
                <p className="text-red-400 text-sm mt-1">{errors.task_description.message}</p>
              )}
            </div>

            {/* Commit Message */}
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Commit Message
              </label>
              <input
                {...register("commit_message")}
                placeholder="feat: AI-generated changes"
                className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500"
              />
              {errors.commit_message && (
                <p className="text-red-400 text-sm mt-1">{errors.commit_message.message}</p>
              )}
            </div>

            {/* PAT Token */}
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Azure DevOps PAT Token
              </label>
              <input
                {...register("pat_token")}
                type="password"
                placeholder="Personal Access Token"
                className="bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white w-full placeholder-gray-500 focus:outline-none focus:border-blue-500"
              />
              {errors.pat_token && (
                <p className="text-red-400 text-sm mt-1">{errors.pat_token.message}</p>
              )}
            </div>

            {/* Submit */}
            <button
              type="submit"
              disabled={isSubmitting}
              className="bg-blue-600 hover:bg-blue-700 disabled:opacity-60 disabled:cursor-not-allowed text-white font-semibold py-3 px-6 rounded-lg w-full transition-colors flex items-center justify-center gap-2"
            >
              {isSubmitting ? (
                <>
                  <span className="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  Creating Job...
                </>
              ) : (
                "🚀 Start Automation"
              )}
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
