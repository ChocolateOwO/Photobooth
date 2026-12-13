"""`photobooth admin-set-password`: stdin password, policy, head revision and instance lock."""

from __future__ import annotations

import io
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from photobooth.cli import main
from photobooth.core.instance_guard import InstanceLock
from tests.integration.test_cli import _init_env

PASSWORD = "a long enough admin password"


def _hash(root: Path) -> str:
    with sqlite3.connect(root / "data" / "db" / "photobooth.sqlite") as conn:
        return str(conn.execute("SELECT password_hash FROM admin_users").fetchone()[0])


def test_sets_and_changes_password_from_stdin(
    thai_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env = _init_env(thai_root)
    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    capsys.readouterr()
    monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
    args = ["admin-set-password", "--env-file", str(env), "--password-stdin"]
    assert main([*args, "--expect-root", str(thai_root), "--expect-profile", "test"]) == 0
    out = capsys.readouterr()
    assert json.loads(out.out) == {"username": "admin", "instance": "sandbox"}
    assert PASSWORD not in out.out + out.err
    first = _hash(thai_root)
    assert first.startswith("$argon2id$")

    monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + " changed\n"))
    assert main(args) == 0
    assert _hash(thai_root) != first


def test_powershell_bom_on_stdin_is_not_part_of_the_password(
    thai_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from argon2 import PasswordHasher

    env = _init_env(thai_root)
    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO("﻿" + PASSWORD + "\r\n"))
    assert main(["admin-set-password", "--env-file", str(env), "--password-stdin"]) == 0
    assert PasswordHasher().verify(_hash(thai_root), PASSWORD)


def test_local_password_file_is_generated_and_updates_only_on_change(
    thai_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from argon2 import PasswordHasher

    env = _init_env(thai_root)
    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    path = env.with_name("admin-password.txt")
    args = [
        "admin-set-password",
        "--env-file",
        str(env),
        "--use-or-create-password-file",
        str(path),
    ]
    assert main(args) == 0
    password = path.read_text(encoding="utf-8").strip()
    first = _hash(thai_root)
    assert len(password) >= 12
    assert PasswordHasher().verify(first, password)

    assert main(args) == 0
    assert path.read_text(encoding="utf-8").strip() == password
    assert _hash(thai_root) == first
    assert password not in capsys.readouterr().out

    path.write_text(PASSWORD + "\nsecond line\n", encoding="utf-8-sig")
    assert main(args) == 2
    assert _hash(thai_root) == first

    path.write_text(PASSWORD + "\n", encoding="utf-8-sig")
    assert main(args) == 0
    assert PasswordHasher().verify(_hash(thai_root), PASSWORD)


def test_a_non_ascii_password_piped_as_utf8_signs_in(thai_root: Path) -> None:
    # What install-main.ps1 -AdminPasswordStdin sends (Invoke-NativeWithLine): UTF-8 bytes behind
    # the BOM Windows PowerShell 5.1 always adds, CRLF, and PYTHONIOENCODING=utf-8 so the child
    # never decodes with the console code page.
    from argon2 import PasswordHasher

    password = "รหัสผ่านแอดมิน-ü-" + PASSWORD
    env = _init_env(thai_root)
    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    child_env = {k: v for k, v in os.environ.items() if not k.startswith("PHOTOBOOTH_")}
    child_env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-m", "photobooth", "admin-set-password", "--env-file", str(env),
         "--password-stdin"],
        input=("\ufeff" + password + "\r\n").encode("utf-8"), capture_output=True, env=child_env,
        check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert password.encode("utf-8") not in result.stdout + result.stderr
    assert PasswordHasher().verify(_hash(thai_root), password)


def test_refuses_weak_password_and_wrong_intent(
    thai_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = _init_env(thai_root)
    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO("short\n"))
    assert main(["admin-set-password", "--env-file", str(env), "--password-stdin"]) == 2
    monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
    wrong = ["--expect-profile", "prod"]
    assert main(["admin-set-password", "--env-file", str(env), "--password-stdin", *wrong]) == 2


def test_main_password_file_supports_four_characters_when_enabled(thai_root: Path) -> None:
    from argon2 import PasswordHasher

    env = _init_env(thai_root, "main")
    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    path = env.with_name("admin-password.txt")
    path.write_text("A7?e\n", encoding="utf-8")
    args = [
        "admin-set-password",
        "--env-file",
        str(env),
        "--use-or-create-password-file",
        str(path),
    ]
    assert main(args) == 2
    with env.open("a", encoding="utf-8") as file:
        file.write("\nPHOTOBOOTH_ALLOW_SHORT_ADMIN_PASSWORD=true\n")
    assert main(args) == 0
    saved = _hash(thai_root)
    assert PasswordHasher().verify(saved, "A7?e")

    path.write_text("A7?\n", encoding="utf-8")
    assert main(args) == 2
    assert _hash(thai_root) == saved


def test_refuses_unmigrated_database_and_running_instance(
    thai_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = _init_env(thai_root)
    args = ["admin-set-password", "--env-file", str(env), "--password-stdin"]
    assert main(["db-upgrade", "--env-file", str(env), "--revision", "0001_baseline"]) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
    assert main(args) == 2

    assert main(["db-upgrade", "--env-file", str(env)]) == 0
    with InstanceLock(thai_root / "data" / "instance.lock"):
        monkeypatch.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
        assert main(args) == 2
