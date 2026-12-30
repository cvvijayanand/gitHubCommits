# GitHub Commits Analyzer

Fetches the last 60 commits for a GitHub user and calculates statistics about commit frequency.

## Table of Contents

- [About](#about)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Output](#output)
- [How it Works](#how-it-works)
- [Error Handling](#error-handling)
- [Improvements](#improvements)

## About

This tool queries the GitHub API to retrieve a user's last 60 commits (sorted by most recent first) and:
- Exports commit data to a CSV file (including author, repository, date, and links)
- Calculates the average time between commits
- Provides statistics in both human-readable and raw seconds format

**Uses:** GitHub Search Commits API ([documentation](https://docs.github.com/en/rest/reference/search#search-commits))

## Requirements

- Python 3.7 or later
- A GitHub Personal Access Token (required for API authentication)

## Installation

### Step 1: Clone or Download

```bash
git clone https://github.com/cvvijayanand/gitHubCommits.git
cd gitHubCommits
```

### Step 2: Create a Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

This installs only `requests`, which is the only external library required.

### Step 4: Create a GitHub Personal Access Token

1. Go to [GitHub Settings → Tokens (classic)](https://github.com/settings/tokens)
2. Click "Generate new token (classic)"
3. Give it a descriptive name (e.g., "gitHubCommits")
4. Select scopes: `public_repo` (minimum required for public repos; add `repo` if you need private access)
5. Set expiration (optional but recommended)
6. Generate and copy the token (you'll need it in the next step)

**Security note:** Never commit your token to git. Never share it publicly.

## Usage

Run the program from the command line:

```bash
python main.py
```

### Interactive Prompts

The program will ask for:

1. **GitHub username** (required)
   - Example: `octocat`, `torvalds`, `gvanrossum`

2. **GitHub Personal Access Token** (required)
   - Entered securely (characters are not displayed)
   - Can be provided via environment variable `GITHUB_TOKEN` instead

3. **Search scope** (Y/N)
   - `Y`: Search within a specific repository only
   - `N`: Search all public repos (and private repos you have access to)

4. **Repository name** (if scope is Y)
   - Format: `USERNAME/REPO` or `ORG/REPO`
   - Example: `torvalds/linux`, `python/cpython`

### Example Run

```
============================================================
GitHub Commits Analyzer
============================================================

Enter a valid GitHub user name: torvalds
Enter your personal access GitHub token: 
Search a specific repo? (Y/N): Y
Enter the repo (format: USERNAME/REPO or ORG/REPO): torvalds/linux

Fetching commits for: torvalds (repo: torvalds/linux)...
✓ Commits written to: /path/to/torvalds_commits.csv
(60 commits)

=== Commit Statistics ===
Total commits analyzed: 60
Time span: 365 days
Average time between commits: 6d 1h 23m 15s
Average (seconds): 524595.0s
```

## Output

### CSV File

The program creates a file named `{username}_commits.csv` in your current working directory:

| Column | Description |
|--------|-------------|
| Author | GitHub username of the commit author |
| Repo | Repository full name (owner/repo) |
| Commit_date | Commit timestamp in UTC (YYYY-MM-DD HH:MM:SS UTC) |
| Commit_URL | GitHub API URL for the commit |
| Commit_HTML_URL | Clickable GitHub web link to the commit |

**Example:**
```
Author,Repo,Commit_date,Commit_URL,Commit_HTML_URL
octocat,octocat/Hello-World,2023-12-15 14:30:22 UTC,https://api.github.com/repos/octocat/Hello-World/git/commits/abc123,https://github.com/octocat/Hello-World/commit/abc123
```

### Console Output

After fetching data, the program displays:
- Number of commits retrieved
- Average time between commits (formatted as days, hours, minutes, seconds)
- Average time in raw seconds
- Total time span covered by the commits

## How it Works

1. **Authentication**: Uses your GitHub token to authenticate API requests
2. **API Query**: Builds a query using GitHub's search API with parameters:
   - `author:USERNAME` - commits by the specified user
   - `repo:OWNER/REPO` (optional) - filtered to a specific repository
   - `per_page=60` - retrieves up to 60 most recent commits
   - `sort=committer-date&order=desc` - sorted by most recent first

3. **Data Extraction**: Parses the JSON response and extracts:
   - Commit metadata (author, timestamp, URLs)
   - Repository information
   
4. **CSV Export**: Writes data to a file in your working directory

5. **Statistics**: Calculates average commit frequency by:
   - Converting all timestamps to UTC for consistency
   - Computing time differences between consecutive commits
   - Averaging those differences
   - Converting to human-readable format

## Error Handling

The program provides specific error messages for:

| Error | Cause | Solution |
|-------|-------|----------|
| Empty username/token/repo | Required input field left blank | Provide non-empty values |
| `Authentication failed` | Invalid or expired token | Generate a new token at GitHub Settings |
| `Access forbidden` | Token lacks required scopes or rate limited | Add `public_repo` scope; wait for rate limit to reset (usually 1 hour) |
| `Invalid request` | Bad username or repo name format | Check GitHub username exists; use `USERNAME/REPO` format for repos |
| `Request timed out` | Network/connection issue | Check internet connection; try again |
| Malformed commit entry | Unexpected API response format | Skipped automatically; partial data processed |

## Improvements

Recent improvements in this version:

✓ Fixed minutes calculation bug (was showing seconds)
✓ Handles edge cases: 0, 1, or fewer than 60 commits
✓ Secure token input using `getpass` (not echoed to screen)
✓ Proper error messages for each failure scenario
✓ Works from any directory (not just script directory)
✓ Sanitized filenames (handles usernames with special characters)
✓ Uses parameterized API requests (prevents injection issues)
✓ Timestamps in UTC for consistency (not timezone-dependent)
✓ Includes repository full name and browser URLs
✓ Removed unnecessary dependencies (pandas, numpy)
✓ 10-second request timeout
✓ CSV opened with proper encoding and newline handling
✓ Comprehensive README with examples and troubleshooting
 
