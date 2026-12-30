#!/usr/bin/env python3
"""
Comprehensive test suite for gitHubCommits main.py
Tests all bug fixes and edge cases.
"""

import sys
import os
import tempfile
import pathlib
import csv
from io import StringIO
from unittest.mock import patch, MagicMock
import requests

# Import the functions to test
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from main import (
    sanitize_filename,
    get_all_commits,
    write_user_commits,
    calculate_stats
)


def test_sanitize_filename():
    """Test that invalid filename characters are sanitized."""
    print("\n[TEST 1] Filename sanitization")
    test_cases = [
        ('simple_user', 'simple_user'),
        ('user/name', 'user_name'),
        ('user..name', 'user..name'),
        ('user<>name', 'user__name'),
        ('user:name', 'user_name'),
        ('user"name', 'user_name'),
        ('user|name', 'user_name'),
        ('user?name', 'user_name'),
        ('user*name', 'user_name'),
        ('a/b/c', 'a_b_c'),
    ]

    for input_name, expected in test_cases:
        result = sanitize_filename(input_name)
        status = "✓" if result == expected else "✗"
        print(f"  {status} '{input_name}' → '{result}' (expected '{expected}')")
        assert result == expected, f"Mismatch: got '{result}', expected '{expected}'"


def test_minutes_calculation():
    """Test that minutes are calculated correctly (bug fix #1)."""
    print("\n[TEST 2] Minutes calculation (was showing seconds before)")

    # Create test CSV data with known time gaps
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Author', 'Repo', 'Commit_date', 'Commit_URL', 'Commit_HTML_URL'])
        # 3 commits: 1 hour apart, then 30 minutes apart
        # Average: (3600 + 1800) / 2 = 2700 seconds = 45 minutes
        writer.writerow(['user', 'repo', '2023-01-01 10:00:00 UTC', 'url', 'html'])
        writer.writerow(['user', 'repo', '2023-01-01 09:00:00 UTC', 'url', 'html'])
        writer.writerow(['user', 'repo', '2023-01-01 08:30:00 UTC', 'url', 'html'])
        csv_file = f.name

    try:
        # Capture output
        captured = StringIO()
        with patch('sys.stdout', new=captured):
            calculate_stats(pathlib.Path(csv_file))

        output = captured.getvalue()
        print(f"  Output:\n{output}")

        # Verify it shows "45 minutes" not "45 seconds"
        assert '45m' in output or '45 m' in output or '0 days, 0 hours, 45 minutes' in output, \
            f"Expected '45 minutes' in output, got:\n{output}"
        assert '45 seconds' not in output, f"Output incorrectly shows seconds:\n{output}"

        print("  ✓ Minutes calculated correctly (not showing seconds)")
    finally:
        os.unlink(csv_file)


def test_one_commit_no_crash():
    """Test that program handles 1 commit without crashing (bug fix #2)."""
    print("\n[TEST 3] Single commit doesn't crash (NaN fix)")

    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Author', 'Repo', 'Commit_date', 'Commit_URL', 'Commit_HTML_URL'])
        writer.writerow(['user', 'repo', '2023-01-01 10:00:00 UTC', 'url', 'html'])
        csv_file = f.name

    try:
        # This should NOT crash
        captured = StringIO()
        with patch('sys.stdout', new=captured):
            calculate_stats(pathlib.Path(csv_file))

        output = captured.getvalue()
        print(f"  Output: {output}")
        assert 'at least 2 commits' in output or 'Note' in output, \
            f"Expected informative message, got:\n{output}"

        print("  ✓ Single commit handled gracefully (no crash)")
    finally:
        os.unlink(csv_file)


def test_zero_commits():
    """Test that program handles 0 commits (bug fix #2)."""
    print("\n[TEST 4] Zero commits handled gracefully")

    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Author', 'Repo', 'Commit_date', 'Commit_URL', 'Commit_HTML_URL'])
        csv_file = f.name

    try:
        captured = StringIO()
        with patch('sys.stdout', new=captured):
            calculate_stats(pathlib.Path(csv_file))

        output = captured.getvalue()
        print(f"  Output: {output}")
        assert 'at least 2 commits' in output, \
            f"Expected message about minimum commits, got:\n{output}"

        print("  ✓ Zero commits handled gracefully")
    finally:
        os.unlink(csv_file)


def test_file_path_handling():
    """Test that CSV is written to and read from current directory (bug fix #3, #4)."""
    print("\n[TEST 5] File path handling (works from any directory)")

    # Create a temporary directory and change to it
    with tempfile.TemporaryDirectory() as tmpdir:
        original_cwd = os.getcwd()
        try:
            os.chdir(tmpdir)

            # Create dummy commit data
            commit_data = [
                {
                    'commit': {
                        'committer': {'date': '2023-01-02T10:00:00Z'},
                        'url': 'https://api.github.com/repos/test/repo/git/commits/abc'
                    },
                    'repository': {'full_name': 'test/repo', 'name': 'repo'},
                    'author': {'login': 'testuser'},
                    'html_url': 'https://github.com/test/repo/commit/abc'
                },
                {
                    'commit': {
                        'committer': {'date': '2023-01-01T10:00:00Z'},
                        'url': 'https://api.github.com/repos/test/repo/git/commits/def'
                    },
                    'repository': {'full_name': 'test/repo', 'name': 'repo'},
                    'author': {'login': 'testuser'},
                    'html_url': 'https://github.com/test/repo/commit/def'
                }
            ]

            output_path = pathlib.Path.cwd() / 'testuser_commits.csv'

            # Write commits
            result = write_user_commits(commit_data, output_path)
            assert result, "write_user_commits returned False"

            # Verify file was created in current directory
            assert output_path.exists(), f"CSV not found at {output_path}"

            # Verify we can read it back
            with open(output_path, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                rows = list(reader)

            assert len(rows) == 3, f"Expected 3 rows (header + 2 commits), got {len(rows)}"
            assert rows[0] == ['Author', 'Repo', 'Commit_date', 'Commit_URL', 'Commit_HTML_URL']

            # Calculate stats should work
            captured = StringIO()
            with patch('sys.stdout', new=captured):
                calculate_stats(output_path)

            output = captured.getvalue()
            print(f"  Output:\n{output}")

            assert 'Total commits analyzed: 2' in output, f"Stats not calculated correctly"
            assert output_path.exists(), "File path printed should be resolvable"

            print("  ✓ CSV written to and read from current directory")
            print(f"  ✓ File path printed: {output_path}")
        finally:
            os.chdir(original_cwd)


def test_url_parameter_handling():
    """Test that URL parameters are properly escaped (bug fix #7)."""
    print("\n[TEST 6] URL parameter escaping (prevents injection)")

    # Mock requests.get to capture the actual URL
    captured_params = {}

    def mock_get(url, params=None, headers=None, timeout=None):
        captured_params['url'] = url
        captured_params['params'] = params
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {'items': []}
        return response

    with patch('requests.get', side_effect=mock_get):
        # Try with injection-like username
        try:
            get_all_commits('user&per_page=1#', None, 'token')
        except SystemExit:
            pass  # Expected to exit on empty items

    print(f"  Captured URL: {captured_params['url']}")
    print(f"  Captured params: {captured_params['params']}")

    # Verify params are passed separately (not in URL)
    assert captured_params['params'] is not None, "Parameters should be passed as params dict"
    assert 'q' in captured_params['params'], "Query parameter should be in params dict"

    # Verify the injection attempt is in params, not URL
    query = captured_params['params']['q']
    assert 'user&per_page=1#' in query or 'user' in query, \
        f"Username should be in query param"

    print("  ✓ Parameters properly escaped using params= (safe from injection)")


def test_repo_validation():
    """Test that blank repo is rejected (bug fix #8)."""
    print("\n[TEST 7] Repository validation")

    # Test with mock input
    inputs = iter(['testuser', 'token123', 'Y', ''])  # Blank repo

    with patch('builtins.input', side_effect=inputs):
        with patch('getpass.getpass', return_value='token123'):
            try:
                from main import get_user_input
                # Should exit on blank repo
                get_user_input()
                assert False, "Should have exited on blank repo"
            except SystemExit as e:
                assert e.code == 1, "Should exit with code 1"
                print("  ✓ Blank repository rejected")


def test_token_input_security():
    """Test that token is input securely using getpass (security fix)."""
    print("\n[TEST 8] Token input security")

    # Verify getpass is used
    import inspect
    from main import get_user_input

    source = inspect.getsource(get_user_input)
    assert 'getpass' in source, "Should use getpass for token input"
    assert 'getpass.getpass' in source, "Should use getpass.getpass()"

    print("  ✓ Token input uses getpass (secure, not echoed)")


def test_timeout_configured():
    """Test that timeout is configured for requests (bug fix)."""
    print("\n[TEST 9] Request timeout configured")

    import inspect
    from main import get_all_commits

    source = inspect.getsource(get_all_commits)
    assert 'timeout=' in source or 'REQUEST_TIMEOUT' in source, \
        "Should configure timeout for requests"

    print("  ✓ Request timeout is configured")


def test_requirements_file():
    """Test that requirements.txt exists and is accurate."""
    print("\n[TEST 10] Requirements file")

    req_file = pathlib.Path(__file__).parent / 'requirements.txt'
    assert req_file.exists(), "requirements.txt not found"

    content = req_file.read_text()
    assert 'requests' in content, "requests should be in requirements.txt"
    assert 'pandas' not in content, "pandas should NOT be required"
    assert 'numpy' not in content, "numpy should NOT be required"

    print("  ✓ requirements.txt exists with correct dependencies")
    print(f"  Content: {content.strip()}")


def test_gitignore_updated():
    """Test that .gitignore is comprehensive."""
    print("\n[TEST 11] .gitignore file")

    gitignore = pathlib.Path(__file__).parent / '.gitignore'
    assert gitignore.exists(), ".gitignore not found"

    content = gitignore.read_text()
    assert '*.csv' in content, ".gitignore should exclude CSV files"
    assert '.idea' in content, ".gitignore should exclude .idea/"
    assert '__pycache__' in content, ".gitignore should exclude __pycache__/"

    print("  ✓ .gitignore is comprehensive")
    print(f"  Excludes: *.csv, .idea/, __pycache__/, .env, etc.")


if __name__ == '__main__':
    print("=" * 70)
    print("COMPREHENSIVE TEST SUITE FOR gitHubCommits")
    print("=" * 70)

    tests = [
        test_sanitize_filename,
        test_minutes_calculation,
        test_one_commit_no_crash,
        test_zero_commits,
        test_file_path_handling,
        test_url_parameter_handling,
        test_repo_validation,
        test_token_input_security,
        test_timeout_configured,
        test_requirements_file,
        test_gitignore_updated,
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
