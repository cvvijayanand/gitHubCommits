# GitHub Commits Analyzer
# Fetches last 60 commits for a GitHub user and calculates statistics

import pathlib
import sys
import csv
import getpass
import requests
from datetime import datetime, timezone
from urllib.parse import quote

GITHUB_API_URL = 'https://api.github.com/search/commits'
REQUEST_TIMEOUT = 10  # seconds
MAX_COMMITS_PER_REQUEST = 60


def sanitize_filename(name):
    """Remove/replace characters that are invalid in filenames."""
    invalid_chars = '<>:"|?*/'
    for char in invalid_chars:
        name = name.replace(char, '_')
    return name.replace('\\', '_')


def get_user_input():
    """Receive GitHub username, token, and optional repo to search."""
    git_user_name = input('Enter a valid GitHub user name: ').strip()
    if not git_user_name:
        print('Error: GitHub username cannot be empty')
        sys.exit(1)

    git_pers_token = getpass.getpass("Enter your personal access GitHub token: ").strip()
    if not git_pers_token:
        print('Error: GitHub token cannot be empty')
        sys.exit(1)

    search_specific = input("Search a specific repo? (Y/N): ").strip().upper()
    git_user_repo = None

    if search_specific == 'Y':
        git_user_repo = input("Enter the repo (format: USERNAME/REPO or ORG/REPO): ").strip()
        if not git_user_repo:
            print('Error: Repository name cannot be empty')
            sys.exit(1)
        if '/' not in git_user_repo:
            print('Error: Repository must be in format USERNAME/REPO')
            sys.exit(1)
    elif search_specific != 'N':
        print('Error: Please enter Y or N')
        sys.exit(1)

    return git_user_name, git_user_repo, git_pers_token


def get_all_commits(user, repo, token):
    """Fetch last MAX_COMMITS_PER_REQUEST commits from GitHub API."""
    # Build query parameters
    if repo:
        query = f'author:{user} repo:{repo}'
    else:
        query = f'author:{user}'

    params = {
        'q': query,
        'per_page': MAX_COMMITS_PER_REQUEST,
        'sort': 'committer-date',
        'order': 'desc'
    }

    headers = {
        'Accept': 'application/vnd.github+json',
        'Authorization': f'token {token}',
        'User-Agent': 'gitHubCommits'
    }

    response = None
    try:
        response = requests.get(
            GITHUB_API_URL,
            params=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        json_response = response.json()
        return json_response.get('items', [])
    except requests.exceptions.Timeout:
        print('Error: Request timed out. Please check your connection.')
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        if response is not None:
            if response.status_code == 401:
                print('Error: Authentication failed. Check your GitHub token.')
            elif response.status_code == 403:
                print('Error: Access forbidden. Check token permissions and rate limits.')
            elif response.status_code == 422:
                print('Error: Invalid request. Check username and repository name.')
            else:
                print(f'Error: HTTP {response.status_code} - {e}')
        else:
            print(f'Error: HTTP request failed - {e}')
        sys.exit(1)
    except ValueError:
        print('Error: Invalid JSON response from GitHub API')
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f'Error: Request failed - {e}')
        sys.exit(1)


def write_user_commits(git_output_data, output_path):
    """Write commit data to CSV file."""
    if not git_output_data:
        print('No commits found.')
        return False

    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as data_file:
            csv_writer = csv.writer(data_file)
            header = ['Author', 'Repo', 'Commit_date', 'Commit_URL', 'Commit_HTML_URL']
            csv_writer.writerow(header)

            for item in git_output_data:
                try:
                    committer_date = item['commit']['committer']['date']
                    repo_name = item['repository']['full_name']
                    author = item['author']['login']
                    commit_api_url = item['commit']['url']
                    commit_html_url = item['html_url']

                    # Parse and convert timezone to UTC for consistency
                    dt = datetime.fromisoformat(committer_date.replace('Z', '+00:00'))
                    dt_utc = dt.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')

                    csv_writer.writerow([author, repo_name, dt_utc, commit_api_url, commit_html_url])
                except (KeyError, ValueError) as e:
                    print(f'Warning: Skipping malformed commit entry: {e}')
                    continue

        print(f'✓ Commits written to: {output_path.resolve()}')
        return True
    except IOError as e:
        print(f'Error: Could not write to file - {e}')
        sys.exit(1)


def calculate_stats(file_path):
    """Calculate mean commit time from CSV file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            rows = list(reader)
    except IOError as e:
        print(f'Error: Could not read file - {e}')
        sys.exit(1)

    if len(rows) <= 2:  # Header + 1 commit minimum needed for stats
        print('Note: Need at least 2 commits to calculate average time between commits.')
        return

    try:
        dates = []
        for row in rows[1:]:  # Skip header
            try:
                date_str = row[2]  # Commit_date column
                # Parse the UTC datetime
                dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S UTC')
                dates.append(dt)
            except (IndexError, ValueError) as e:
                print(f'Warning: Skipping malformed date: {e}')
                continue

        if len(dates) < 2:
            print('Note: Need at least 2 commits with valid dates to calculate average.')
            return

        # Calculate time differences between consecutive commits
        time_diffs = []
        for i in range(len(dates) - 1):
            time_diff = (dates[i] - dates[i + 1]).total_seconds()
            time_diffs.append(time_diff)

        # Calculate statistics
        avg_seconds = sum(time_diffs) / len(time_diffs)
        total_span = (dates[0] - dates[-1]).total_seconds()

        # Convert to days, hours, minutes
        days = int(avg_seconds // 86400)
        hours = int((avg_seconds % 86400) // 3600)
        minutes = int(((avg_seconds % 86400) % 3600) / 60)
        seconds = int(avg_seconds % 60)

        print(f'\n=== Commit Statistics ===')
        print(f'Total commits analyzed: {len(dates)}')
        print(f'Time span: {int(total_span // 86400)} days')
        print(f'Average time between commits: {days}d {hours}h {minutes}m {seconds}s')
        print(f'Average (seconds): {avg_seconds:.1f}s')

    except Exception as e:
        print(f'Error: Could not calculate statistics - {e}')
        sys.exit(1)


def main():
    """Main program flow."""
    print('=' * 60)
    print('GitHub Commits Analyzer')
    print('=' * 60)
    print()

    # Get user input
    username, repo, token = get_user_input()

    # Sanitize username for filename
    safe_username = sanitize_filename(username)
    output_file = pathlib.Path.cwd() / f'{safe_username}_commits.csv'

    # Warn if file will be overwritten
    if output_file.exists():
        print(f'Note: {output_file.name} will be overwritten.')

    print(f'\nFetching commits for: {username}', end='')
    if repo:
        print(f' (repo: {repo})', end='')
    print('...')

    # Fetch commits
    commits = get_all_commits(username, repo, token)

    if not commits:
        print('No commits found for the given criteria.')
        return

    # Write to CSV
    if write_user_commits(commits, output_file):
        print(f'({len(commits)} commits)')
        # Calculate and display statistics
        calculate_stats(output_file)

    print()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\n\nInterrupted by user.')
        sys.exit(0)
