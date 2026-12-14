"""STAB-FU #233: per-deployment consume directory isolation.

Unit checks cover the preflight module (canonical duplicate /
symlink-alias / legacy-root refusal). Render checks use
`docker compose config` (placeholders from .env.example only; no
secret values are printed) and skip when docker is unavailable.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / "stacks" / "paperless"
PREFLIGHT = STACK / "check_consume_paths.py"

spec = importlib.util.spec_from_file_location("check_consume_paths", PREFLIGHT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class PreflightUnitTest(unittest.TestCase):
    def test_distinct_paths_pass(self):
        self.assertEqual(mod.validate(["/srv/a/consume", "/srv/b/consume"]), [])

    def test_duplicate_exact_rejected(self):
        errors = mod.validate(["/srv/a/consume", "/srv/a/consume"])
        self.assertTrue(any("duplicate" in e for e in errors))

    def test_symlink_alias_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            real = Path(td) / "real"
            real.mkdir()
            alias = Path(td) / "alias"
            alias.symlink_to(real, target_is_directory=True)
            errors = mod.validate([str(real), str(alias)])
            self.assertTrue(any("duplicate" in e for e in errors))

    def test_legacy_root_rejected(self):
        errors = mod.validate(["/srv/stack/consume"],
                               legacy_root="/srv/stack/consume")
        self.assertTrue(any("legacy" in e for e in errors))

    def test_empty_and_root_rejected(self):
        self.assertTrue(mod.validate([""]))
        self.assertTrue(mod.validate(["/"]))


class PreflightCliTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(PREFLIGHT), *args],
                              capture_output=True, text=True, timeout=60)

    def test_cli_distinct_rc0(self):
        with tempfile.TemporaryDirectory() as td:
            a, b = Path(td) / "a", Path(td) / "b"
            result = self.run_cli(str(a), str(b))
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_duplicate_rc2(self):
        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / "a"
            result = self.run_cli(str(a), str(a))
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate", result.stderr)


@unittest.skipUnless(shutil.which("docker"), "docker compose unavailable")
class ConsumeRenderTest(unittest.TestCase):
    def render_consume_source(self, project, files, extra_env=None):
        env = {k: v for k, v in os.environ.items()
               if k not in ("PAPERLESS_CONSUME_DIR", "COMPOSE_PROJECT_NAME")}
        env.update(extra_env or {})
        cmd = ["docker", "compose", "-p", project,
               "--env-file", str(STACK / ".env.example")]
        for name in files:
            cmd += ["-f", str(STACK / name)]
        cmd += ["config", "--format", "json"]
        result = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=180, env=env)
        self.assertEqual(result.returncode, 0, result.stderr[:500])
        config = json.loads(result.stdout)
        for volume in config["services"]["webserver"]["volumes"]:
            if volume.get("target") == "/usr/src/paperless/consume":
                return volume["source"]
        self.fail("webserver has no /usr/src/paperless/consume volume")

    def test_alpha_beta_disjoint_by_default(self):
        alpha = self.render_consume_source("alpha", ["compose.yaml"])
        beta = self.render_consume_source("beta", ["compose.yaml"])
        self.assertNotEqual(alpha, beta)
        self.assertTrue(alpha.endswith(os.path.join("consume", "alpha")))
        self.assertTrue(beta.endswith(os.path.join("consume", "beta")))
        self.assertNotEqual(Path(alpha), STACK.resolve() / "consume")

    def test_explicit_same_path_renders_equal_preflight_rejects(self):
        with tempfile.TemporaryDirectory() as td:
            shared = str(Path(td) / "shared")
            env = {"PAPERLESS_CONSUME_DIR": shared}
            alpha = self.render_consume_source("alpha", ["compose.yaml"], env)
            beta = self.render_consume_source("beta", ["compose.yaml"], env)
            self.assertEqual(alpha, beta)
            result = subprocess.run(
                [sys.executable, str(PREFLIGHT), alpha, beta],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 2)

    def test_override_combinations_render_project_scoped(self):
        combos = [
            ["compose.yaml"],
            ["compose.yaml", "compose.profile-a.yaml"],
            ["compose.yaml", "compose.email.yaml"],
            ["compose.yaml", "compose.offline.yaml"],
            ["compose.yaml", "compose.offline-usable.yaml"],
            ["compose.yaml", "compose.offline-usable.yaml",
             "compose.email.yaml", "compose.apt-pipeline.yaml",
             "compose.apt-full.yaml"],
        ]
        for files in combos:
            extra = ({"LOCAL_LLM_API_KEY": "render-dummy"}
                     if "compose.apt-pipeline.yaml" in files else None)
            source = self.render_consume_source("combo", files, extra)
            self.assertTrue(
                source.endswith(os.path.join("consume", "combo")),
                f"{files}: unexpected consume source {source}")


class OverlapUnitTest(unittest.TestCase):
    def test_nested_both_directions_rejected(self):
        for paths in (["/srv/consume/alpha", "/srv/consume/alpha/beta"],
                      ["/srv/consume/alpha/beta", "/srv/consume/alpha"]):
            errors = mod.validate(paths)
            self.assertTrue(any("nested" in e for e in errors), errors)

    def test_distinct_siblings_pass(self):
        self.assertEqual(mod.validate(
            ["/srv/consume/alpha", "/srv/consume/beta",
             "/srv/consume/alpha2"]), [])

    def test_symlink_parent_alias_nested_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            real = Path(td) / "real"
            (real / "child").mkdir(parents=True)
            alias = Path(td) / "alias"
            alias.symlink_to(real, target_is_directory=True)
            errors = mod.validate([str(alias / "child"), str(real)])
            self.assertTrue(any("nested" in e for e in errors), errors)

    def test_cli_nested_rc2(self):
        result = subprocess.run(
            [sys.executable, str(PREFLIGHT), "/srv/a", "/srv/a/b"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 2)
        self.assertIn("nested", result.stderr)


@unittest.skipUnless(shutil.which("docker"), "docker compose unavailable")
class RenderModeTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(PREFLIGHT), *args],
                              capture_output=True, text=True, timeout=180)

    def test_render_two_projects_disjoint_rc0(self):
        result = self.run_cli("--render-project", "alpha",
                              "--render-project", "beta")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_render_nested_explicit_rc2(self):
        with tempfile.TemporaryDirectory() as td:
            result = self.run_cli(
                "--render-project", "alpha",
                "--consume-dir-for", f"alpha={td}/a",
                "--render-project", "beta",
                "--consume-dir-for", f"beta={td}/a/b")
            self.assertEqual(result.returncode, 2)
            self.assertIn("nested", result.stderr)


class UpEntryPointTest(unittest.TestCase):
    UP = STACK / "up.py"

    def run_up(self, *args):
        return subprocess.run([sys.executable, str(self.UP), *args],
                              capture_output=True, text=True, timeout=180)

    def tearDown(self):
        (STACK / ".consume-preflight.lock").unlink(missing_ok=True)

    def test_missing_project_fails_closed(self):
        self.assertEqual(self.run_up().returncode, 2)

    def test_invalid_project_fails_closed(self):
        result = self.run_up("-p", "../escape")
        self.assertEqual(result.returncode, 2)

    @unittest.skipUnless(shutil.which("docker"), "docker compose unavailable")
    def test_duplicate_also_refused_before_compose(self):
        derived = mod.canonicalize(STACK / "consume" / "alpha")
        result = self.run_up("-p", "alpha", "--also", str(derived),
                             "--", "up", "-d")
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate", result.stderr)


FAKE_DOCKER = '''#!/usr/bin/env python3
import json, os, sys
log = os.environ.get("FAKE_DOCKER_LOG")
if log:
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"argv": sys.argv[1:],
            "consume_dir": os.environ.get("PAPERLESS_CONSUME_DIR")}) + "\\n")
if "config" in sys.argv:
    if os.environ.get("FAKE_DOCKER_EMPTY"):
        print("{}")
    else:
        project = sys.argv[sys.argv.index("-p") + 1]
        source = os.environ.get("PAPERLESS_CONSUME_DIR") or os.path.join(
            os.getcwd(), "consume", project)
        print(json.dumps({"services": {"webserver": {"volumes": [
            {"target": "/usr/src/paperless/consume", "source": source}]}}}))
'''


class FakeDockerUpTest(unittest.TestCase):
    """up.py must launch compose with the exact env it validated."""
    UP = STACK / "up.py"

    def run_fake(self, td, *args, extra_env=None):
        fake = Path(td) / "docker"
        fake.write_text(FAKE_DOCKER, encoding="utf-8")
        fake.chmod(0o755)
        log = Path(td) / "docker.log"
        env = dict(os.environ)
        env.pop("PAPERLESS_CONSUME_DIR", None)
        env.pop("FAKE_DOCKER_EMPTY", None)
        env["PATH"] = f"{td}:{env['PATH']}"
        env["FAKE_DOCKER_LOG"] = str(log)
        env.update(extra_env or {})
        result = subprocess.run(
            [sys.executable, str(self.UP), *args], capture_output=True,
            text=True, timeout=60, env=env, cwd=str(Path(td)))
        entries = [json.loads(line) for line in
                   log.read_text(encoding="utf-8").splitlines()] \
            if log.exists() else []
        return result, entries

    def tearDown(self):
        (STACK / ".consume-preflight.lock").unlink(missing_ok=True)

    def test_explicit_consume_dir_reaches_compose_up(self):
        with tempfile.TemporaryDirectory() as td:
            result, entries = self.run_fake(
                td, "-p", "alpha", "--consume-dir", "/srv/validated/consume",
                "--", "up", "-d")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(entries), 2, entries)
            self.assertEqual(entries[1]["consume_dir"],
                             "/srv/validated/consume")
            self.assertIn("up", entries[1]["argv"])

    def test_ambient_consume_dir_is_not_used(self):
        with tempfile.TemporaryDirectory() as td:
            result, entries = self.run_fake(
                td, "-p", "alpha", extra_env={
                    "PAPERLESS_CONSUME_DIR": "/srv/ambient/evil"})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(entries), 2, entries)
            self.assertIsNone(entries[0]["consume_dir"])
            self.assertIsNone(entries[1]["consume_dir"])

    def test_malformed_render_rc2_without_traceback(self):
        with tempfile.TemporaryDirectory() as td:
            result, entries = self.run_fake(
                td, "-p", "alpha", extra_env={"FAKE_DOCKER_EMPTY": "1"})
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(len(entries), 1, entries)

    def test_non_up_trailing_arg_refused(self):
        with tempfile.TemporaryDirectory() as td:
            result, entries = self.run_fake(
                td, "-p", "alpha", "--", "down")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(entries, [], entries)

    def test_relative_also_resolves_against_stack(self):
        with tempfile.TemporaryDirectory() as td:
            result, entries = self.run_fake(
                td, "-p", "alpha", "--also", "consume/alpha")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("duplicate", result.stderr)
            self.assertEqual(len(entries), 1, entries)


class LockTest(unittest.TestCase):
    def test_lock_timeout_fails_closed(self):
        import fcntl
        spec = importlib.util.spec_from_file_location(
            "paperless_up", STACK / "up.py")
        up_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(up_mod)
        up_mod.LOCK_TIMEOUT_S = 1
        with tempfile.TemporaryDirectory() as td:
            lock_path = Path(td) / "lock"
            holder = open(lock_path, "a+", encoding="utf-8")
            fcntl.flock(holder, fcntl.LOCK_EX)
            try:
                with self.assertRaises(RuntimeError):
                    up_mod.acquire_lock(lock_path)
            finally:
                holder.close()
            handle = up_mod.acquire_lock(lock_path)
            handle.close()


if __name__ == "__main__":
    unittest.main()
