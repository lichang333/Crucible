"""Offline installation tests; every invocation gets its own temporary HOME."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
HOOK_KEY = "claude-auto-worker-guard"


def expected_skills(platform):
    swarm = "swarms" if platform == "gemini" else "swarm"
    common = ("moa", "auto", swarm, "orchestrator")
    return common + ("pr-delivery",) if platform == "codex" else common


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="moa-install-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        # Spaces exercise hook-command quoting and shell argument handling.
        self.repo = self.root / "project with spaces"
        self.repo.mkdir()
        self.user_home = self.root / "user home"
        self.user_home.mkdir()
        shutil.copy2(REPO / "install.sh", self.repo / "install.sh")
        self.write("hooks/agy-hooks.json", json.dumps({HOOK_KEY: {
            "PreToolUse": [{"matcher": "*", "hooks": [
                {"type": "command", "command": "~/.claude/skills/auto/agy_guard.py",
                 "timeout": 15}]}]}}))
        self.write("skills/moa/.env.example", "EXAMPLE_API_KEY=\n")
        self.write("skills/auto/agy_guard.py", "#!/usr/bin/env python3\n")
        for platform in ("codex", "claude", "gemini", "opencode", "cursor"):
            for skill in expected_skills(platform):
                self.write(f"platforms/{platform}/skills/{skill}/SKILL.md",
                           f"{platform}: {skill}\n")
        self.write("platforms/gemini/rules/swarm-coordinator.md",
                   "---\ntrigger: always_on\ndescription: swarm\n---\nswarm\n")
        self.write("platforms/opencode/agents/swarm.md",
                   "---\ndescription: swarm\nmode: primary\n---\nswarm\n")
        self.write("platforms/opencode/agents/orchestrator.md",
                   "---\ndescription: orchestrator\nmode: primary\n---\norchestrator\n")
        self.write("platforms/cursor/agents/swarm-coordinator.md",
                   "---\nname: swarm-coordinator\ndescription: swarm\n---\nswarm\n")
        self.write("platforms/cursor/agents/orchestrator.md",
                   "---\nname: orchestrator\ndescription: orchestrator\n---\norchestrator\n")
        self.write("platforms/cursor/rules/swarm-coordinator.mdc",
                   "---\ndescription: swarm\nalwaysApply: true\n---\nswarm\n")

    def write(self, relative, content, home=False):
        path = (self.user_home if home else self.repo) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def invoke(self, *args, success=True):
        env = dict(os.environ, HOME=str(self.user_home))
        result = subprocess.run(["bash", str(self.repo / "install.sh"), *args],
                                env=env, capture_output=True, text=True, timeout=10)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def link(self, relative, target):
        path = self.user_home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target, target_is_directory=True)
        return path

    def old_install(self, name="old checkout", platform="codex", fifo=False):
        shared = self.root / name / "skills/moa"
        shared.mkdir(parents=True)
        (shared / "moa_runner.py").write_text("# Previous shared runner\n")
        if fifo:
            os.mkfifo(shared / ".env")
        else:
            (shared / ".env").write_text(f"TEST_API_KEY={name}\n")
            (shared / ".env").chmod(0o600)
        (shared / "runs").mkdir()
        (shared / "runs/history.json").write_text('{"old": true}\n')
        directory = (".codex" if platform == "codex"
                     else ".claude" if platform == "claude"
                     else ".config/opencode" if platform == "opencode"
                     else ".cursor" if platform == "cursor"
                     else ".gemini/config")
        self.link(f"{directory}/skills/moa", shared)
        return shared

    def assert_installed(self, platform):
        directory = (".codex" if platform == "codex"
                     else ".claude" if platform == "claude"
                     else ".config/opencode" if platform == "opencode"
                     else ".cursor" if platform == "cursor"
                     else ".gemini/config")
        if platform != "codex":
            self.assertFalse(os.path.lexists(self.user_home / directory / "skills/pr-delivery"))
        for skill in expected_skills(platform):
            path = self.user_home / directory / "skills" / skill
            self.assertTrue(path.is_symlink())
            self.assertEqual(os.readlink(path), str(self.repo / "platforms" / platform /
                                                   "skills" / skill))
        if platform == "gemini":
            rule_path = self.user_home / ".gemini/config/rules/swarm-coordinator.md"
            self.assertTrue(rule_path.is_symlink())
            self.assertEqual(os.readlink(rule_path),
                             str(self.repo / "platforms/gemini/rules/swarm-coordinator.md"))
        if platform == "opencode":
            for agent_file in ("swarm.md", "orchestrator.md"):
                agent_path = self.user_home / ".config/opencode/agents" / agent_file
                self.assertTrue(agent_path.is_symlink())
                self.assertEqual(os.readlink(agent_path),
                                 str(self.repo / "platforms/opencode/agents" / agent_file))
        if platform == "cursor":
            for agent_file in ("swarm-coordinator.md", "orchestrator.md"):
                agent_path = self.user_home / ".cursor/agents" / agent_file
                self.assertTrue(agent_path.is_symlink())
                self.assertEqual(os.readlink(agent_path),
                                 str(self.repo / "platforms/cursor/agents" / agent_file))
            rule_path = self.user_home / ".cursor/rules/swarm-coordinator.mdc"
            self.assertTrue(rule_path.is_symlink())
            self.assertEqual(os.readlink(rule_path),
                             str(self.repo / "platforms/cursor/rules/swarm-coordinator.mdc"))

    def hooks(self):
        return json.loads((self.user_home / ".gemini/config/hooks.json").read_text())

    def backups(self):
        return list((self.user_home / ".local/share/moa-install-backups").glob("*/*"))

    def snapshot(self):
        result = {}
        for path in self.root.rglob("*"):
            key = str(path.relative_to(self.root))
            if path.is_symlink():
                result[key] = ("symlink", os.readlink(path), path.lstat().st_mtime_ns)
            elif path.is_file():
                result[key] = ("file", path.read_bytes(), path.stat().st_mtime_ns)
            else:
                result[key] = ("other", path.stat().st_mode, path.stat().st_mtime_ns)
        return result

    def test_default_installs_independent_platforms_and_shared_guard(self):
        self.invoke()
        self.assert_installed("codex")
        self.assert_installed("claude")
        self.assert_installed("gemini")
        self.assert_installed("opencode")
        self.assert_installed("cursor")
        hook = self.hooks()[HOOK_KEY]["PreToolUse"][0]["hooks"][0]
        self.assertEqual(shlex.split(hook["command"]),
                         [str(self.repo / "skills/auto/agy_guard.py")])
        self.assertEqual(hook["timeout"], 15)
        self.assertEqual((self.repo / "skills/moa/.env").read_text(), "EXAMPLE_API_KEY=\n")

    def test_platform_selection_is_independent(self):
        self.invoke("--platform", "codex")
        self.assert_installed("codex")
        self.assertFalse((self.user_home / ".claude").exists())
        self.assertFalse((self.user_home / ".gemini/config/skills").exists())
        self.assertFalse((self.user_home / ".gemini/config/rules").exists())
        self.assertFalse((self.user_home / ".config/opencode/skills").exists())
        self.assertFalse((self.user_home / ".config/opencode/agents").exists())
        self.assertFalse((self.user_home / ".cursor").exists())
        self.assertIn(HOOK_KEY, self.hooks())

    def test_pr_delivery_preview_preserves_custom_links_and_install_backs_up_conflict(self):
        custom = self.write("custom/pr-delivery/SKILL.md", "custom delivery", home=True)
        legacy = self.link(".agents/skills/pr-delivery", custom.parent)
        current = self.link(".codex/skills/pr-delivery", custom.parent)
        target = self.repo / "platforms/codex/skills/pr-delivery"
        before = self.snapshot()
        result = self.invoke("--platform", "codex", "--dry-run")
        self.assertIn(f"would link {current} -> {target}", result.stdout)
        self.assertEqual(before, self.snapshot())

        self.invoke("--platform", "codex")
        self.assertEqual(current.readlink(), target)
        self.assertEqual(legacy.readlink(), custom.parent)
        saved = {path.name: path for path in self.backups()}
        self.assertEqual(saved[".codex_skills_pr-delivery"].readlink(), custom.parent)
        self.assertEqual(custom.read_text(), "custom delivery")

    def test_missing_pr_delivery_fails_codex_preflight_only(self):
        missing = self.repo / "platforms/codex/skills/pr-delivery/SKILL.md"
        missing.unlink()
        before = self.snapshot()
        result = self.invoke("--platform", "codex", success=False)
        self.assertIn(str(missing), result.stderr)
        self.assertEqual(before, self.snapshot())
        self.invoke("--platform", "claude")
        self.assert_installed("claude")

    def test_claude_only_does_not_install_others(self):
        self.invoke("--platform", "claude")
        self.assert_installed("claude")
        self.assertFalse((self.user_home / ".codex").exists())
        self.assertFalse((self.user_home / ".agents").exists())
        self.assertFalse((self.user_home / ".gemini/config/skills").exists())
        self.assertFalse((self.user_home / ".gemini/config/rules").exists())
        self.assertFalse((self.user_home / ".config/opencode/skills").exists())
        self.assertFalse((self.user_home / ".config/opencode/agents").exists())
        self.assertFalse((self.user_home / ".cursor").exists())
        self.assertIn(HOOK_KEY, self.hooks())

    def test_gemini_only_does_not_install_others(self):
        self.invoke("--platform", "gemini")
        self.assert_installed("gemini")
        self.assertFalse((self.user_home / ".codex").exists())
        self.assertFalse((self.user_home / ".agents").exists())
        self.assertFalse((self.user_home / ".claude").exists())
        self.assertFalse((self.user_home / ".config/opencode/skills").exists())
        self.assertFalse((self.user_home / ".config/opencode/agents").exists())
        self.assertFalse((self.user_home / ".cursor").exists())
        self.assertIn(HOOK_KEY, self.hooks())

    def test_agy_alias_installs_gemini(self):
        self.invoke("--platform", "agy")
        self.assert_installed("gemini")
        self.assertFalse((self.user_home / ".codex").exists())
        self.assertFalse((self.user_home / ".agents").exists())
        self.assertFalse((self.user_home / ".claude").exists())
        self.assertFalse((self.user_home / ".config/opencode/skills").exists())
        self.assertFalse((self.user_home / ".config/opencode/agents").exists())
        self.assertFalse((self.user_home / ".cursor").exists())
        self.assertIn(HOOK_KEY, self.hooks())

    def test_opencode_only_installs_moa_auto_and_swarm(self):
        self.invoke("--platform", "opencode")
        self.assert_installed("opencode")
        self.assertFalse((self.user_home / ".codex").exists())
        self.assertFalse((self.user_home / ".agents").exists())
        self.assertFalse((self.user_home / ".claude").exists())
        self.assertFalse((self.user_home / ".gemini/config/skills").exists())
        self.assertFalse((self.user_home / ".gemini/config/rules").exists())
        self.assertFalse((self.user_home / ".cursor").exists())
        self.assertIn(HOOK_KEY, self.hooks())

    def test_cursor_only_installs_moa_auto_swarm_agent_and_rule(self):
        self.invoke("--platform", "cursor")
        self.assert_installed("cursor")
        self.assertFalse((self.user_home / ".codex").exists())
        self.assertFalse((self.user_home / ".agents").exists())
        self.assertFalse((self.user_home / ".claude").exists())
        self.assertFalse((self.user_home / ".gemini/config/skills").exists())
        self.assertFalse((self.user_home / ".gemini/config/rules").exists())
        self.assertFalse((self.user_home / ".config/opencode").exists())
        self.assertIn(HOOK_KEY, self.hooks())

    def test_legacy_shared_install_is_migrated_with_backups(self):
        legacy = self.link(".agents/skills/moa", self.repo / "skills/moa")
        self.link(".claude/skills/auto", self.repo / "skills/auto")
        self.link(".claude/skills/moa", "../../.agents/skills/moa")
        self.invoke()
        self.assert_installed("codex")
        self.assert_installed("claude")
        self.assert_installed("gemini")
        self.assertFalse(os.path.lexists(legacy))
        self.assertEqual(len(self.backups()), 3)
        self.assertTrue(all(path.is_symlink() for path in self.backups()))

    def test_codex_only_detaches_recognized_legacy_claude_chain(self):
        legacy = self.link(".agents/skills/moa", self.repo / "skills/moa")
        path = self.link(".claude/skills/moa", "../../.agents/skills/moa")
        result = self.invoke("--platform", "codex")
        self.assert_installed("codex")
        self.assertFalse(os.path.lexists(legacy))
        self.assertEqual(path.resolve(), self.repo / "platforms/claude/skills/moa")
        self.assertFalse((self.user_home / ".claude/skills/auto").exists())
        self.assertIn("migration:", result.stdout)

    def test_repeated_install_is_no_op_and_preserves_api_keys(self):
        self.write("skills/moa/.env", "PRIVATE_TEST_KEY=do-not-overwrite\n")
        self.invoke()
        before = self.snapshot()
        result = self.invoke()
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("PRIVATE_TEST_KEY", result.stdout + result.stderr)

    def test_cross_repo_migration_copies_existing_config_and_preserves_old_runs(self):
        previous = self.old_install()
        result = self.invoke()
        migrated = self.repo / "skills/moa/.env"
        self.assertEqual(migrated.read_bytes(), (previous / ".env").read_bytes())
        self.assertEqual(migrated.stat().st_mode & 0o777, 0o600)
        self.assertEqual((previous / "runs/history.json").read_text(), '{"old": true}\n')
        self.assertFalse((self.repo / "skills/moa/runs").exists())
        self.assertIn(str(previous / ".env"), result.stdout)
        self.assertNotIn("TEST_API_KEY", result.stdout + result.stderr)
        self.assert_installed("codex")
        self.assert_installed("claude")

    def test_current_config_takes_priority_over_old_checkout(self):
        self.old_install()
        current = self.write("skills/moa/.env", "KEEP_CURRENT_TEST_KEY=true\n")
        current.chmod(0o640)
        before = current.read_bytes(), current.stat().st_mtime_ns, current.stat().st_mode
        result = self.invoke()
        self.assertEqual(before, (current.read_bytes(), current.stat().st_mtime_ns,
                                  current.stat().st_mode))
        self.assertNotIn("copied existing API configuration", result.stdout)

    def test_old_config_selection_uses_platform_order(self):
        first = self.old_install("codex checkout")
        self.old_install("claude checkout", "claude")
        self.invoke()
        self.assertEqual((self.repo / "skills/moa/.env").read_bytes(),
                         (first / ".env").read_bytes())

    def test_old_config_selection_is_limited_to_selected_platform(self):
        self.old_install("codex checkout")
        selected = self.old_install("claude checkout", "claude")
        self.invoke("--platform", "claude")
        self.assertEqual((self.repo / "skills/moa/.env").read_bytes(),
                         (selected / ".env").read_bytes())

    def test_old_config_migration_follows_runner_symlink(self):
        previous = self.old_install()
        entry = self.root / "old entry"
        entry.mkdir()
        (entry / "moa_runner.py").symlink_to(previous / "moa_runner.py")
        installed = self.user_home / ".codex/skills/moa"
        installed.unlink()
        installed.symlink_to(entry, target_is_directory=True)
        self.invoke("--platform", "codex")
        self.assertEqual((self.repo / "skills/moa/.env").read_bytes(),
                         (previous / ".env").read_bytes())

    def test_dry_run_previews_existing_config_migration_without_changes(self):
        previous = self.old_install()
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(before, self.snapshot())
        self.assertIn(f"would copy existing API configuration from {previous / '.env'}",
                      result.stdout)
        self.assertNotIn("TEST_API_KEY", result.stdout + result.stderr)

    def test_dry_run_never_reads_or_copies_old_fifo_config(self):
        self.old_install(fifo=True)
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.repo / "skills/moa/.env").exists())
        self.assertNotIn("would copy existing API configuration", result.stdout)

    def test_conflicts_and_dangling_links_are_preserved(self):
        self.write(".codex/skills/moa/custom.txt", "existing skill", home=True)
        self.link(".codex/skills/auto", self.root / "missing")
        self.write(".claude/skills/moa", "existing file", home=True)
        self.invoke()
        saved = {path.name: path for path in self.backups()}
        self.assertEqual((saved[".codex_skills_moa"] / "custom.txt").read_text(),
                         "existing skill")
        self.assertTrue(saved[".codex_skills_auto"].is_symlink())
        self.assertEqual(os.readlink(saved[".codex_skills_auto"]), str(self.root / "missing"))
        self.assertEqual(saved[".claude_skills_moa"].read_text(), "existing file")
        self.assert_installed("codex")
        self.assert_installed("claude")

    def test_hook_merge_changes_only_owned_key(self):
        original = {"other-guard": {"PreToolUse": [{"matcher": "custom"}]},
                    "settings": ["unrelated", 7], HOOK_KEY: {"old": True}}
        self.write(".gemini/config/hooks.json", json.dumps(original), home=True)
        self.invoke()
        updated = self.hooks()
        self.assertEqual(updated["other-guard"], original["other-guard"])
        self.assertEqual(updated["settings"], original["settings"])
        self.assertNotEqual(updated[HOOK_KEY], original[HOOK_KEY])
        saved = next(path for path in self.backups() if path.name == ".gemini_config_hooks.json")
        self.assertEqual(json.loads(saved.read_text()), original)

    def test_malformed_hooks_fail_before_any_mutation(self):
        self.write(".gemini/config/hooks.json", "{invalid JSON", home=True)
        before = self.snapshot()
        self.invoke(success=False)
        self.assertEqual(before, self.snapshot())

    def test_nonobject_hooks_fail_before_any_mutation(self):
        self.write(".gemini/config/hooks.json", "[]", home=True)
        before = self.snapshot()
        self.invoke(success=False)
        self.assertEqual(before, self.snapshot())

    def test_dry_run_has_no_mutations_on_fresh_install(self):
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(before, self.snapshot())
        self.assertIn("would link", result.stdout)
        self.assertIn("would create skills/moa/.env", result.stdout)

    def test_dry_run_preserves_conflicts_and_never_opens_existing_env(self):
        self.write(".codex/skills/moa/custom.txt", "keep me", home=True)
        self.write(".gemini/config/hooks.json", "{}", home=True)
        # A FIFO hangs any accidental read; the installer must only check existence.
        env_path = self.repo / "skills/moa/.env"
        os.mkfifo(env_path)
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(before, self.snapshot())
        self.assertIn("would back up", result.stdout)
        self.assertTrue(env_path.exists())

    def test_invalid_platform_is_rejected_without_mutation(self):
        before = self.snapshot()
        self.invoke("--platform", "unknown", success=False)
        self.assertEqual(before, self.snapshot())

    def test_opencode_agent_conflict_is_backed_up(self):
        self.write(".config/opencode/agents/swarm.md", "existing swarm agent", home=True)
        self.write(".config/opencode/agents/orchestrator.md", "existing orchestrator agent", home=True)
        self.invoke("--platform", "opencode")
        self.assert_installed("opencode")
        saved = {path.name: path for path in self.backups()}
        self.assertEqual(saved[".config_opencode_agents_swarm.md"].read_text(),
                         "existing swarm agent")
        self.assertEqual(saved[".config_opencode_agents_orchestrator.md"].read_text(),
                         "existing orchestrator agent")

    def test_missing_opencode_agent_fails_preflight(self):
        (self.repo / "platforms/opencode/agents/swarm.md").unlink()
        before = self.snapshot()
        result = self.invoke("--platform", "opencode", success=False)
        self.assertEqual(before, self.snapshot())
        self.assertIn("missing agent entry point", result.stderr)

    def test_missing_opencode_orchestrator_agent_fails_preflight(self):
        (self.repo / "platforms/opencode/agents/orchestrator.md").unlink()
        before = self.snapshot()
        result = self.invoke("--platform", "opencode", success=False)
        self.assertEqual(before, self.snapshot())
        self.assertIn("missing agent entry point", result.stderr)

    def test_cursor_agent_and_rule_conflicts_are_backed_up(self):
        self.write(".cursor/agents/swarm-coordinator.md", "existing cursor agent", home=True)
        self.write(".cursor/agents/orchestrator.md", "existing cursor orchestrator", home=True)
        self.write(".cursor/rules/swarm-coordinator.mdc", "existing cursor rule", home=True)
        self.invoke("--platform", "cursor")
        self.assert_installed("cursor")
        saved = {path.name: path for path in self.backups()}
        self.assertEqual(saved[".cursor_agents_swarm-coordinator.md"].read_text(),
                         "existing cursor agent")
        self.assertEqual(saved[".cursor_agents_orchestrator.md"].read_text(),
                         "existing cursor orchestrator")
        self.assertEqual(saved[".cursor_rules_swarm-coordinator.mdc"].read_text(),
                         "existing cursor rule")

    def test_missing_cursor_agent_fails_preflight(self):
        (self.repo / "platforms/cursor/agents/swarm-coordinator.md").unlink()
        before = self.snapshot()
        result = self.invoke("--platform", "cursor", success=False)
        self.assertEqual(before, self.snapshot())
        self.assertIn("missing agent entry point", result.stderr)

    def test_missing_cursor_orchestrator_agent_fails_preflight(self):
        (self.repo / "platforms/cursor/agents/orchestrator.md").unlink()
        before = self.snapshot()
        result = self.invoke("--platform", "cursor", success=False)
        self.assertEqual(before, self.snapshot())
        self.assertIn("missing agent entry point", result.stderr)

    def test_gemini_rule_conflict_is_backed_up(self):
        self.write(".gemini/config/rules/swarm-coordinator.md", "existing gemini rule", home=True)
        self.invoke("--platform", "gemini")
        self.assert_installed("gemini")
        saved = {path.name: path for path in self.backups()}
        self.assertEqual(saved[".gemini_config_rules_swarm-coordinator.md"].read_text(),
                         "existing gemini rule")

    def test_missing_gemini_rule_fails_preflight(self):
        (self.repo / "platforms/gemini/rules/swarm-coordinator.md").unlink()
        before = self.snapshot()
        result = self.invoke("--platform", "gemini", success=False)
        self.assertEqual(before, self.snapshot())
        self.assertIn("missing agent entry point", result.stderr)

    def test_gemini_legacy_swarm_link_is_migrated_to_swarms(self):
        legacy = self.link(".gemini/config/skills/swarm", self.repo / "platforms/gemini/skills/swarm")
        before = self.snapshot()
        result = self.invoke("--platform", "gemini", "--dry-run")
        self.assertIn("would remove legacy skill link", result.stdout)
        self.assertEqual(before, self.snapshot())

        self.invoke("--platform", "gemini")
        self.assert_installed("gemini")
        self.assertFalse(legacy.is_symlink())
        saved = {path.name: path for path in self.backups()}
        self.assertEqual(saved[".gemini_config_skills_swarm"].readlink(),
                         self.repo / "platforms/gemini/skills/swarm")

    def test_gemini_migration_preserves_unrelated_swarm_link(self):
        custom = self.write("custom/swarm/SKILL.md", "custom swarm", home=True)
        legacy = self.link(".gemini/config/skills/swarm", custom.parent)

        self.invoke("--platform", "gemini")

        self.assert_installed("gemini")
        self.assertEqual(legacy.readlink(), custom.parent)

    def test_codex_legacy_agents_links_are_migrated_to_codex_home(self):
        legacy_links = [
            self.link(f".agents/skills/{skill}", self.repo / "platforms/codex/skills" / skill)
            for skill in ("moa", "auto", "swarm", "orchestrator")
        ]
        before = self.snapshot()
        result = self.invoke("--platform", "codex", "--dry-run")
        self.assertIn("would remove legacy skill link", result.stdout)
        self.assertEqual(before, self.snapshot())

        self.invoke("--platform", "codex")
        self.assert_installed("codex")
        for legacy in legacy_links:
            self.assertFalse(os.path.lexists(legacy))
        saved = {path.name: path for path in self.backups()}
        for skill in ("moa", "auto", "swarm", "orchestrator"):
            self.assertEqual(saved[f".agents_skills_{skill}"].readlink(),
                             self.repo / "platforms/codex/skills" / skill)

    def test_codex_migration_preserves_unrelated_agents_skills(self):
        custom = self.write("custom/swarm/SKILL.md", "custom swarm", home=True)
        unrelated = self.link(".agents/skills/swarm", custom.parent)

        self.invoke("--platform", "codex")

        self.assert_installed("codex")
        self.assertEqual(unrelated.readlink(), custom.parent)

    def test_old_config_migration_falls_back_to_legacy_agents_skills(self):
        previous = self.root / "old checkout/skills/moa"
        previous.mkdir(parents=True)
        (previous / "moa_runner.py").write_text("# Previous shared runner\n")
        (previous / ".env").write_text("TEST_API_KEY=legacy-agents\n")
        self.link(".agents/skills/moa", previous)

        self.invoke("--platform", "codex")

        self.assert_installed("codex")
        self.assertEqual((self.repo / "skills/moa/.env").read_bytes(),
                         (previous / ".env").read_bytes())


if __name__ == "__main__":
    unittest.main()
