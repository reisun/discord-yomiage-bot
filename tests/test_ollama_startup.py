"""Exercise startup, download failure, cached models and signal cleanup."""
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'docker/ollama/start.sh'


class OllamaStartupTests(unittest.TestCase):
    def run_startup(self, cached=False, pull_failure=False):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        if cached:
            (root / 'model').touch()
        fake = root / 'ollama'
        fake.write_text('''#!/bin/sh
case "$1" in
serve) echo $$ > "$TEST_ROOT/server.pid"; exec sleep 120 ;;
list) exit 0 ;;
show) test -f "$TEST_ROOT/model" ;;
pull)
    echo "$2" > "$TEST_ROOT/pulled"
    [ "$TEST_FAIL" = 0 ] || exit 7
    touch "$TEST_ROOT/model" ;;
esac
''')
        fake.chmod(0o755)
        env = dict(os.environ, PATH=str(root) + ':' + os.environ['PATH'],
                   TEST_ROOT=str(root), TEST_FAIL='1' if pull_failure else '0',
                   OLLAMA_MODEL='tev1:0.8b')
        log = root / 'output'
        output = log.open('w')
        self.addCleanup(output.close)
        proc = subprocess.Popen(['sh', str(SCRIPT)], env=env, stdout=output, stderr=output)
        def stop():
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=5)
        self.addCleanup(stop)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if 'Ollama model ready:' in log.read_text() or proc.poll() is not None:
                break
            time.sleep(0.02)
        return root, proc, log

    def assert_server_stopped(self, root):
        pid = int((root / 'server.pid').read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_missing_model_is_downloaded_and_shutdown_stops_server(self):
        root, proc, log = self.run_startup()
        self.assertIn('Ollama model ready:', log.read_text())
        self.assertEqual((root / 'pulled').read_text().strip(), 'tev1:0.8b')
        proc.terminate()
        self.assertEqual(proc.wait(timeout=5), 143)
        self.assert_server_stopped(root)

    def test_cached_model_skips_download(self):
        root, proc, log = self.run_startup(cached=True)
        self.assertIn('Ollama model already available:', log.read_text())
        self.assertFalse((root / 'pulled').exists())

    def test_failed_download_exits_and_stops_server(self):
        root, proc, log = self.run_startup(pull_failure=True)
        self.assertEqual(proc.wait(timeout=5), 7)
        self.assertNotIn('Ollama model ready:', log.read_text())
        self.assert_server_stopped(root)
