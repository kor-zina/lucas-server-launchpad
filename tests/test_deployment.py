import json
import os
import re
import subprocess
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPOSITORIES = (ROOT, ROOT / "lucas-backend", ROOT / "lucas-web", ROOT / "lucas-arael-olin")
GATEWAY = os.environ.get("TEST_GATEWAY_URL")
LOGIN = {"username": "synthetic_rate_limit_reader", "password": "fixture-password-for-rate-limit"}
# Check literals assigned to credential fields in source and config. Do not print their values.
PASSWORD_LITERAL = re.compile(
    r'''(?ix)(?<![\w-]) ["']? (?:auth_)? password(?:_hash)? ["']?
    \s*[:=]\s* (?:"([^"\n]*)"|'([^'\n]*)')'''
)
CONFIG_PASSWORD = re.compile(r"(?im)^\s*(?:auth_)?password(?:_hash)?\s*[:=]\s*([^#\n]+)")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def git_paths(repo, *options):
    return {os.fsdecode(path) for path in git(repo, "ls-files", "-z", *options).split(b"\0") if path}


def contains_plaintext_credentials(filename, source):
    literals = [first or second for first, second in PASSWORD_LITERAL.findall(source)]
    if filename.suffix in {".yaml", ".yml", ".ini", ".toml"} or filename.name.startswith(".env"):
        literals += [value.strip().strip("\"'") for value in CONFIG_PASSWORD.findall(source)]
    for value in literals:
        if value in {"", "...", "<хеш Argon2id, сгенерированный утилитой>"}:
            continue
        if filename.parts[0] == "tests" and value.startswith(("fixture-", "wrong-fixture-", "$argon2id$fixture-")):
            continue
        return True
    return False


class DeploymentTests(unittest.TestCase):
    def test_local_credentials_stay_out_of_git(self):
        git(ROOT, "check-ignore", ".auth/users.yaml", "users.yaml")
        for repository in REPOSITORIES:
            tracked = git_paths(repository, "--cached")
            untracked = git_paths(repository, "--others", "--exclude-standard")
            for name in sorted(tracked | untracked):
                path = Path(name)
                self.assertFalse(path.name == "users.yaml" or path.parts[0] == ".auth", name)
                if (path.suffix not in {".yaml", ".yml", ".json", ".ini", ".toml", ".py", ".md", ".ts", ".tsx"}
                        and not path.name.startswith(".env")):
                    continue
                if name in tracked:
                    indexed = git(repository, "show", f":{name}").decode("utf-8-sig", errors="replace")
                    self.assertFalse(contains_plaintext_credentials(path, indexed), f"Индекс Git: {name}")
                file = repository / path
                if file.is_file():
                    source = file.read_text(encoding="utf-8-sig", errors="replace")
                    self.assertFalse(contains_plaintext_credentials(path, source), f"Рабочая копия: {name}")

    def test_credential_check_detects_plaintext(self):
        fixture_secret = "an-example-secret"
        self.assertTrue(contains_plaintext_credentials(Path("settings.yaml"), f"password: {fixture_secret}"))
        self.assertTrue(contains_plaintext_credentials(Path("login.ts"), f'{"password"}: "{fixture_secret}"'))

    @unittest.skipUnless(GATEWAY, "Для проверки nginx задайте TEST_GATEWAY_URL")
    def test_gateway_limits_login_even_with_varying_forwarded_addresses(self):
        statuses = []
        for attempt in range(10):
            forwarded = f"192.0.2.{attempt + 1}"
            request = Request(f"{GATEWAY}/api/auth/login", data=json.dumps(LOGIN).encode(), headers={
                "Content-Type": "application/json",
                "Origin": os.environ.get("TEST_GATEWAY_ORIGIN", GATEWAY),
                "X-Forwarded-For": forwarded,
                "X-Real-IP": forwarded,
                "Forwarded": f"for={forwarded}",
            })
            try:
                with urlopen(request, timeout=5) as response:
                    self.fail(f"Ответ на вымышленные учётные данные: HTTP {response.status}")
            except HTTPError as error:
                statuses.append(error.code)
                self.assertEqual(error.headers["Cache-Control"], "no-store")
                if error.code == 429:
                    self.assertEqual(json.load(error)["error"]["code"], "rate_limited")

        self.assertIn(401, statuses)
        self.assertIn(429, statuses)
        self.assertLessEqual(set(statuses), {401, 429})
        with urlopen(f"{GATEWAY}/api/health", timeout=5) as response:
            self.assertEqual(response.status, 200)


if __name__ == "__main__":
    unittest.main()
