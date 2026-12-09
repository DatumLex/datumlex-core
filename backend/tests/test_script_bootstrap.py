"""Standalone script bootstraps must work outside the checkout without network I/O."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

PROJECT = Path(__file__).resolve().parents[2]
SCRIPTS = (
    "backend/scripts/check_etl_setup.py",
    "backend/scripts/scheduled_datajud_sync.py",
    "tools/doctrine/collect_doctrine.py",
    "tools/nlp_validation/collect_djen_acordaos.py",
    "tools/nlp_validation/collect_ementas.py",
    "tools/nlp_validation/collect_tjdft_texts.py",
    "tools/nlp_validation/collection_coverage.py",
    "tools/nlp_validation/nlp_validation.py",
    "tools/nlp_validation/report_coverage.py",
    "tools/nlp_validation/run_nlp_local.py",
)
PROBE = """
import runpy, socket, sys, urllib.request
from pathlib import Path
script, project = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(script.parent))
def forbidden(*args, **kwargs):
    raise AssertionError('Script bootstrap attempted network access')
socket.socket.connect = forbidden
urllib.request.urlopen = forbidden
namespace = runpy.run_path(str(script), run_name='bootstrap_probe')
for key, expected in [('PROJECT', project), ('PROJECT_ROOT', project), ('BACKEND', project / 'backend')]:
    if key in namespace:
        assert namespace[key] == expected, (key, namespace[key], expected)
for key in ('ROOT', 'BASE'):
    if key in namespace:
        assert namespace[key].is_relative_to(project / 'backend/data/operations'), key
"""


class ScriptBootstrapTests(SimpleTestCase):
    def test_standalone_imports_preserve_paths_without_network_access(self):
        env = {**os.environ, "PYTHON_DOTENV_DISABLED": "1", "DJANGO_SETTINGS_MODULE": "config.test_settings"}
        for key in list(env):
            if any(word in key for word in ("API_KEY", "SUPPORT_PASSWORD", "OPENAI_", "GEMINI_", "DATABASE_URL")):
                env.pop(key)
        with tempfile.TemporaryDirectory() as temporary:
            for name in SCRIPTS:
                with self.subTest(script=name):
                    result = subprocess.run(
                        [sys.executable, "-I", "-c", PROBE, str(PROJECT / name), str(PROJECT)],
                        cwd=temporary, env=env, capture_output=True, text=True, check=False, timeout=30,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
