import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class LauncherTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bash"), "launcher requires Bash")
    def test_prefers_active_then_checkout_environment(self):
        with tempfile.TemporaryDirectory(prefix="eprs checkout ") as folder:
            root = Path(folder).resolve()
            launcher = root / "scripts" / "eprs"
            launcher.parent.mkdir()
            shutil.copy2(Path(__file__).resolve().parents[1] / "scripts" / "eprs", launcher)
            package = root / "src" / "eprs"
            package.mkdir(parents=True)
            (package / "__init__.py").touch()
            (package / "cli.py").write_text("import sys\nprint(sys.executable)\n")

            checkout = root / ".venv"
            active = root / "active"
            for environment in (checkout, active):
                (environment / "bin").mkdir(parents=True)
                (environment / "bin" / "python").symlink_to(sys.executable)

            env = os.environ.copy()
            env.pop("VIRTUAL_ENV", None)
            for selected in (checkout, active):
                with self.subTest(environment=selected.name):
                    if selected == active:
                        env["VIRTUAL_ENV"] = str(active)
                    result = subprocess.run(
                        [launcher], cwd=root, env=env, check=True, capture_output=True, text=True
                    )
                    self.assertEqual(result.stdout.strip(), str(selected / "bin" / "python"))
