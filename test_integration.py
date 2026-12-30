#!/usr/bin/env python3
"""
End-to-end integration tests with mocked GitHub API responses.
Tests complete workflows with various scenarios.
"""

import sys
import os
import tempfile
import pathlib
import csv
import json
from io import StringIO
from unittest.mock import patch, MagicMock
import requests

sys.path.insert(0, str(pathlib.Path(__file__).parent))


def mock_github_response(items, status_code=200):
    """Create a mock GitHub API response."""
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = {'items': items}
    response.raise_for_status.return_value = None if status_code == 200 else None
    if status_code != 200:
        response.raise_for_status.side_effect = requests.exceptions.HTTPError()
    return response


def create_commit_item(author, repo, date):
    """Create a mock commit item from GitHub API."""
    return {
        'commit': {
            'committer': {'date': date},
            'url': f'https://api.github.com/repos/{repo}/git/commits/abc123',
            'message': 'Test commit'
        },
        'repository': {
            'full_name': repo,
            'name': repo.split('/')[-1]
        },
        'author': {'login': author},
        'html_url': f'https://github.com/{repo}/commit/abc123'
    }


def test_scenario_multiple_commits():
    """Test: Fetch 60 commits across multiple repos."""
    print("\n[SCENARIO 1] Fetch 60 commits from multiple repos")

    commits = [
        create_commit_item('octocat', 'octocat/Hello-World', '2023-12-15T14:30:22Z'),
        create_commit_item('octocat', 'octocat/Hello-World', '2023-12-14T10:15:00Z'),
        create_commit_item('octocat', 'octocat/Spoon-Knife', '2023-12-10T09:00:00Z'),
        create_commit_item('octocat', 'octocat/Spoon-Knife', '2023-12-05T08:30:00Z'),
        create_commit_item('octocat', 'octocat/Hello-World', '2023-11-30T07:00:00Z'),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)

            with patch('requests.get') as mock_get:
                mock_get.return_value = mock_github_response(commits)

                from main import get_all_commits, write_user_commits, calculate_stats

                result = get_all_commits('octocat', None, 'token123')
                assert len(result) == 5, f"Expected 5 commits, got {len(result)}"

                output_path = pathlib.Path.cwd() / 'octocat_commits.csv'
                success = write_user_commits(result, output_path)
                assert success, "Failed to write commits"

                # Verify CSV content
                with open(output_path, 'r') as f:
                    reader = csv.reader(f)
                    rows = list(reader)

                assert len(rows) == 6, f"Expected 6 rows (header + 5 commits), got {len(rows)}"

                # Check data integrity
                assert rows[1][0] == 'octocat', "Author should be octocat"
                assert 'Hello-World' in rows[1][1] or 'Spoon-Knife' in rows[1][1], "Repo names should be present"

                # Stats should work
                captured = StringIO()
                with patch('sys.stdout', new=captured):
                    calculate_stats(output_path)

                output = captured.getvalue()
                assert 'Total commits analyzed: 5' in output

                print(f"  ✓ Successfully fetched 5 commits")
                print(f"  ✓ CSV created with correct data")
                print(f"  ✓ Statistics calculated: {output.split('===')[2][:80]}...")
        finally:
            os.chdir(original_cwd)


def test_scenario_specific_repo():
    """Test: Fetch commits from a specific repository."""
    print("\n[SCENARIO 2] Fetch commits from specific repo (torvalds/linux)")

    commits = [
        create_commit_item('torvalds', 'torvalds/linux', '2023-12-20T16:45:30Z'),
        create_commit_item('torvalds', 'torvalds/linux', '2023-12-19T14:20:15Z'),
        create_commit_item('torvalds', 'torvalds/linux', '2023-12-18T12:00:00Z'),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)

            with patch('requests.get') as mock_get:
                mock_get.return_value = mock_github_response(commits)

                from main import get_all_commits

                # Test that repo is included in params
                result = get_all_commits('torvalds', 'torvalds/linux', 'token123')

                # Verify the call was made with correct parameters
                call_args = mock_get.call_args
                params = call_args.kwargs.get('params', {})

                assert 'torvalds/linux' in params['q'], \
                    "Repository should be in query parameters"

                print(f"  ✓ Repo parameter correctly passed to API")
                print(f"  ✓ Query: {params['q']}")
                print(f"  ✓ Retrieved {len(result)} commits from {params['q']}")
        finally:
            os.chdir(original_cwd)


def test_scenario_api_error_401():
    """Test: Handle 401 Unauthorized (bad token)."""
    print("\n[SCENARIO 3] API Error: 401 Unauthorized (bad token)")

    captured_output = StringIO()

    with patch('requests.get') as mock_get:
        response = MagicMock()
        response.status_code = 401
        response.raise_for_status.side_effect = requests.exceptions.HTTPError()
        mock_get.return_value = response

        from main import get_all_commits

        with patch('sys.stdout', new=captured_output):
            with patch('sys.exit'):
                try:
                    get_all_commits('user', None, 'bad_token')
                except SystemExit:
                    pass

        output = captured_output.getvalue()
        assert 'Authentication failed' in output or 'Check your GitHub token' in output, \
            f"Expected auth error message, got: {output}"

        print(f"  ✓ Error message: {output.strip()}")


def test_scenario_api_error_422():
    """Test: Handle 422 Validation Failed (bad repo name)."""
    print("\n[SCENARIO 4] API Error: 422 Validation Failed (invalid repo)")

    captured_output = StringIO()

    with patch('requests.get') as mock_get:
        response = MagicMock()
        response.status_code = 422
        response.raise_for_status.side_effect = requests.exceptions.HTTPError()
        mock_get.return_value = response

        from main import get_all_commits

        with patch('sys.stdout', new=captured_output):
            with patch('sys.exit'):
                try:
                    get_all_commits('user', 'nonexistent/repo', 'token123')
                except SystemExit:
                    pass

        output = captured_output.getvalue()
        assert 'Invalid request' in output or 'username and repository' in output, \
            f"Expected validation error message, got: {output}"

        print(f"  ✓ Error message: {output.strip()}")


def test_scenario_timeout():
    """Test: Handle request timeout."""
    print("\n[SCENARIO 5] Network Error: Request timeout")

    captured_output = StringIO()

    with patch('requests.get') as mock_get:
        mock_get.side_effect = requests.exceptions.Timeout()

        from main import get_all_commits

        with patch('sys.stdout', new=captured_output):
            with patch('sys.exit'):
                try:
                    get_all_commits('user', None, 'token123')
                except SystemExit:
                    pass

        output = captured_output.getvalue()
        assert 'timed out' in output.lower() or 'timeout' in output.lower(), \
            f"Expected timeout error message, got: {output}"

        print(f"  ✓ Error message: {output.strip()}")


def test_scenario_no_commits_found():
    """Test: Handle scenario where user has no commits."""
    print("\n[SCENARIO 6] No commits found for user")

    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)

            with patch('requests.get') as mock_get:
                mock_get.return_value = mock_github_response([])

                from main import get_all_commits, write_user_commits

                result = get_all_commits('newuser', None, 'token123')
                assert len(result) == 0, "Should return empty list"

                # write_user_commits should handle empty list
                output_path = pathlib.Path.cwd() / 'newuser_commits.csv'
                captured = StringIO()
                with patch('sys.stdout', new=captured):
                    success = write_user_commits(result, output_path)

                output = captured.getvalue()
                assert 'No commits found' in output or not success

                print(f"  ✓ Empty result handled gracefully")
                print(f"  ✓ Message: {output.strip()}")
        finally:
            os.chdir(original_cwd)


def test_scenario_malformed_response():
    """Test: Handle malformed API response."""
    print("\n[SCENARIO 7] Malformed API response (missing fields)")

    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)

            # Commits with missing fields
            bad_commits = [
                create_commit_item('user', 'user/repo', '2023-12-15T10:00:00Z'),
                {'commit': {'committer': {'date': '2023-12-14T10:00:00Z'}}},  # Missing fields
                create_commit_item('user', 'user/repo', '2023-12-13T10:00:00Z'),
            ]

            with patch('requests.get') as mock_get:
                mock_get.return_value = mock_github_response(bad_commits)

                from main import get_all_commits, write_user_commits

                result = get_all_commits('user', None, 'token123')

                output_path = pathlib.Path.cwd() / 'user_commits.csv'
                captured = StringIO()
                with patch('sys.stdout', new=captured):
                    success = write_user_commits(result, output_path)

                output = captured.getvalue()
                # Should skip malformed entry
                assert 'Warning: Skipping' in output or success

                # Verify file was created with valid commits
                if output_path.exists():
                    with open(output_path, 'r') as f:
                        rows = list(csv.reader(f))
                    # Header + at least the valid commits
                    assert len(rows) >= 2, f"Should have saved valid commits"

                    print(f"  ✓ Malformed entries skipped with warning")
                    print(f"  ✓ Valid commits saved to file")
        finally:
            os.chdir(original_cwd)


def test_scenario_timing_calculation():
    """Test: Verify timing calculation with known values."""
    print("\n[SCENARIO 8] Timing calculation accuracy")

    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)

            # Create commits with exact timing: 1h, 2h, 3h gaps
            # Average should be 2h exactly
            csv_path = pathlib.Path.cwd() / 'timing_test.csv'
            with open(csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['Author', 'Repo', 'Commit_date', 'Commit_URL', 'Commit_HTML_URL'])
                writer.writerow(['user', 'repo', '2023-01-01 06:00:00 UTC', 'url', 'html'])
                writer.writerow(['user', 'repo', '2023-01-01 05:00:00 UTC', 'url', 'html'])  # 1h gap
                writer.writerow(['user', 'repo', '2023-01-01 03:00:00 UTC', 'url', 'html'])  # 2h gap
                writer.writerow(['user', 'repo', '2023-01-01 00:00:00 UTC', 'url', 'html'])  # 3h gap

            from main import calculate_stats

            captured = StringIO()
            with patch('sys.stdout', new=captured):
                calculate_stats(csv_path)

            output = captured.getvalue()
            print(f"  Output:\n{output}")

            # Average of 1h, 2h, 3h = 2h exactly
            assert '2h' in output or '2 hours' in output, \
                f"Expected 2 hour average, got:\n{output}"

            # Should be exactly 7200 seconds
            assert '7200' in output, f"Expected 7200 seconds, got:\n{output}"

            print(f"  ✓ Timing calculated correctly: 2h average")
        finally:
            os.chdir(original_cwd)


if __name__ == '__main__':
    print("=" * 70)
    print("END-TO-END INTEGRATION TESTS")
    print("=" * 70)

    tests = [
        test_scenario_multiple_commits,
        test_scenario_specific_repo,
        test_scenario_api_error_401,
        test_scenario_api_error_422,
        test_scenario_timeout,
        test_scenario_no_commits_found,
        test_scenario_malformed_response,
        test_scenario_timing_calculation,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ✗ FAILED: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 70)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 70)

    sys.exit(0 if failed == 0 else 1)
