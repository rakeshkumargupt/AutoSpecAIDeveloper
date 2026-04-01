"""
Azure DevOps PR creation module for ARAP worker.
"""
import asyncio
import base64
import re
from datetime import datetime

import httpx


def parse_azure_devops_url(repo_url: str) -> dict:
    """
    Parse org, project, repo from Azure DevOps URL formats:
    - https://dev.azure.com/{org}/{project}/_git/{repo}
    - https://dev.azure.com/{org}/_git/{repo}  (project defaults to repo name)
    - https://{org}.visualstudio.com/{project}/_git/{repo}
    """
    # Strip trailing whitespace/newlines that Pydantic HttpUrl may append
    repo_url = repo_url.strip()

    # dev.azure.com format with explicit project
    m = re.match(
        r"https://dev\.azure\.com/([^/?#]+)/([^/?#]+)/_git/([^/?#]+?)(?:\.git)?/?$",
        repo_url,
        re.IGNORECASE,
    )
    if m:
        return {"org": m.group(1), "project": m.group(2), "repo": m.group(3)}

    # dev.azure.com format without project segment — Azure default: project name == repo name
    m = re.match(
        r"https://dev\.azure\.com/([^/?#]+)/_git/([^/?#]+?)(?:\.git)?/?$",
        repo_url,
        re.IGNORECASE,
    )
    if m:
        org = m.group(1)
        repo = m.group(2)
        return {"org": org, "project": repo, "repo": repo}

    # visualstudio.com format
    m = re.match(
        r"https://([^.]+)\.visualstudio\.com/([^/?#]+)/_git/([^/?#]+?)(?:\.git)?/?$",
        repo_url,
        re.IGNORECASE,
    )
    if m:
        return {"org": m.group(1), "project": m.group(2), "repo": m.group(3)}

    raise ValueError(f"Cannot parse Azure DevOps URL: {repo_url}")


def generate_pr_description(plan_dict: dict) -> str:
    """Generate markdown PR description from plan."""
    summary = plan_dict.get("summary", "Automated code changes by ARAP")
    risk = plan_dict.get("risk_level", "unknown")
    steps = plan_dict.get("steps", [])
    generated_at = plan_dict.get("generated_at", datetime.utcnow().isoformat())

    lines = [
        "## ARAP Automated Pull Request",
        "",
        f"**Summary:** {summary}",
        f"**Risk Level:** {risk}",
        f"**Generated At:** {generated_at}",
        "",
        "## Changes",
        "",
    ]

    for step in steps:
        action = step.get("action", "")
        file_path = step.get("file_path", "")
        description = step.get("description", "")
        reasoning = step.get("reasoning", "")
        lines.append(f"- **{action}** `{file_path}` — {description}")
        if reasoning:
            lines.append(f"  > {reasoning}")

    lines += [
        "",
        "---",
        "*This PR was created automatically by the AI Repo Automation Platform (ARAP) as a **draft**. Review the changes and mark as ready when satisfied.*",
    ]
    return "\n".join(lines)


async def create_pull_request(
    repo_url: str,
    pat: str,
    source_branch: str,
    target_branch: str,
    title: str,
    plan_dict: dict,
    publish_log,
) -> str:
    """
    POST to Azure DevOps REST API to create PR.
    Handles 409 (already exists) by returning existing PR URL.
    Retries 3x on 429/5xx.
    Returns PR URL string.
    """
    parsed = parse_azure_devops_url(repo_url)
    org = parsed["org"]
    project = parsed["project"]
    repo = parsed["repo"]

    api_url = (
        f"https://dev.azure.com/{org}/{project}/_apis/git/repositories/{repo}"
        f"/pullrequests?api-version=7.1-preview.1"
    )

    token = base64.b64encode(f":{pat}".encode()).decode()
    headers = {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
    }

    description = generate_pr_description(plan_dict)
    payload = {
        "title": title,
        "description": description,
        "sourceRefName": f"refs/heads/{source_branch}",
        "targetRefName": f"refs/heads/{target_branch}",
        "isDraft": True,
    }

    last_error = None
    async with httpx.AsyncClient(timeout=30) as client:
        for attempt in range(1, 4):
            try:
                publish_log("INFO", f"Creating PR (attempt {attempt}/3)...")
                response = await client.post(api_url, json=payload, headers=headers)

                if response.status_code == 201:
                    pr_data = response.json()
                    pr_id = pr_data.get("pullRequestId")
                    pr_url = (
                        f"https://dev.azure.com/{org}/{project}/_git/{repo}/pullrequest/{pr_id}"
                    )
                    publish_log("INFO", f"PR created: {pr_url}")
                    return pr_url

                if response.status_code == 409:
                    # PR already exists — find it
                    publish_log("WARN", "PR already exists, fetching existing PR URL...")
                    existing_url = await _get_existing_pr(
                        client, org, project, repo, source_branch, target_branch, headers
                    )
                    return existing_url

                if response.status_code in (429, 500, 502, 503, 504):
                    last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                    publish_log("WARN", f"Retryable error: {last_error}")
                    await asyncio.sleep(2 ** attempt)
                    continue

                # Non-retryable error
                raise RuntimeError(
                    f"PR creation failed with HTTP {response.status_code}: {response.text[:500]}"
                )

            except httpx.RequestError as e:
                last_error = str(e)
                publish_log("WARN", f"Request error on attempt {attempt}: {e}")
                await asyncio.sleep(2 ** attempt)

    raise RuntimeError(f"PR creation failed after 3 attempts: {last_error}")


async def _get_existing_pr(
    client: httpx.AsyncClient,
    org: str,
    project: str,
    repo: str,
    source_branch: str,
    target_branch: str,
    headers: dict,
) -> str:
    """Fetch the URL of an existing PR for the given branches."""
    list_url = (
        f"https://dev.azure.com/{org}/{project}/_apis/git/repositories/{repo}"
        f"/pullrequests?searchCriteria.sourceRefName=refs/heads/{source_branch}"
        f"&searchCriteria.targetRefName=refs/heads/{target_branch}"
        f"&api-version=7.1-preview.1"
    )
    response = await client.get(list_url, headers=headers)
    if response.status_code == 200:
        prs = response.json().get("value", [])
        if prs:
            pr_id = prs[0]["pullRequestId"]
            return f"https://dev.azure.com/{org}/{project}/_git/{repo}/pullrequest/{pr_id}"
    return f"https://dev.azure.com/{org}/{project}/_git/{repo}/pullrequests"
