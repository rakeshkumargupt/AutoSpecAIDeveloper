# 05 — Landing Page UI Spec

> Route: `/` — The entry point where users configure and submit a new job.

---

## Layout

```
┌──────────────────────────────────────────────────────┐
│  🚀 AI Repo Automation Platform          [GitHub ↗]  │  ← Header
├──────────────────────────────────────────────────────┤
│                                                      │
│           ┌─────────────────────────┐                │
│           │    🤖 ARAP               │                │
│           │    Automate your repo    │                │
│           │    changes with AI       │                │
│           │                         │                │
│           │  ┌───────────────────┐  │                │
│           │  │ User Name         │  │                │
│           │  ├───────────────────┤  │                │
│           │  │ Email             │  │                │
│           │  ├───────────────────┤  │                │
│           │  │ Repository URL    │  │                │
│           │  ├───────────────────┤  │                │
│           │  │ Branch Name       │  │                │
│           │  ├───────────────────┤  │                │
│           │  │ Task Description  │  │  ← textarea   │
│           │  │                   │  │    (5 rows)    │
│           │  ├───────────────────┤  │                │
│           │  │ Test Mode [▼]     │  │  ← select     │
│           │  ├───────────────────┤  │                │
│           │  │ Commit Message    │  │                │
│           │  ├───────────────────┤  │                │
│           │  │ PAT Token  🔒    │  │  ← password   │
│           │  └───────────────────┘  │                │
│           │                         │                │
│           │  [🚀 Start Automation]  │  ← submit btn │
│           │                         │                │
│           └─────────────────────────┘                │
│                                                      │
└──────────────────────────────────────────────────────┘
```

## Component: `LandingForm`

### File: `frontend/components/landing-form.tsx`

### Form Fields

| Field             | Component        | Validation                                | Placeholder                        |
|-------------------|------------------|-------------------------------------------|------------------------------------|
| User Name         | `Input`          | Required, 1-100 chars                     | "Your name"                        |
| Email             | `Input[email]`   | Required, valid email                     | "you@company.com"                  |
| Repository URL    | `Input[url]`     | Required, valid URL, contains `dev.azure` | "https://dev.azure.com/org/..."    |
| Branch Name       | `Input`          | Required, 1-200 chars                     | "main"                             |
| Task Description  | `Textarea`       | Required, 10-5000 chars                   | "Describe what changes to make..." |
| Test Mode         | `Select`         | Required, enum                            | "Select test mode"                 |
| Commit Message    | `Input`          | Required, 1-500 chars                     | "feat: your commit message"        |
| PAT Token         | `Input[password]`| Required                                  | "Azure DevOps PAT"                 |

### Test Mode Options

| Value      | Label                          |
|------------|--------------------------------|
| `NEW`      | Generate new test cases        |
| `EXISTING` | Run existing tests only        |
| `SKIP`     | Skip testing                   |

### Submit Behavior

1. Client-side validation (React Hook Form + Zod)
2. Disable button, show spinner
3. `POST /api/jobs` with form data
4. On success: `router.push(/dashboard/${job_id})`
5. On error: Show toast with error message

### Validation Schema (Zod)

```typescript
const formSchema = z.object({
  user_name: z.string().min(1).max(100),
  email: z.string().email(),
  repo_url: z.string().url().refine(u => u.includes("dev.azure.com")),
  branch: z.string().min(1).max(200),
  task_description: z.string().min(10).max(5000),
  test_mode: z.enum(["NEW", "EXISTING", "SKIP"]),
  commit_message: z.string().min(1).max(500),
  pat_token: z.string().min(1),
});
```

## Styling

- **Container:** `max-w-2xl mx-auto` centered card
- **Card:** `shadow-lg rounded-xl border p-8`
- **Inputs:** shadcn/ui `Input`, `Textarea`, `Select` components
- **Button:** `w-full` primary blue, disabled state with spinner
- **Background:** Subtle gradient or grid pattern
- **Dark mode:** Support via Tailwind `dark:` classes

## Acceptance Criteria

- [ ] All 8 fields rendered with correct types
- [ ] Client-side validation shows inline errors
- [ ] Repo URL must contain `dev.azure.com`
- [ ] PAT field is masked (password type)
- [ ] Submit creates job and redirects to dashboard
- [ ] Loading state shown during API call
- [ ] Error toast on API failure
- [ ] Responsive: works on 1024px+ screens

