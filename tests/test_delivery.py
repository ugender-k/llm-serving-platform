import subprocess
import unittest
from unittest.mock import patch
from scripts import deliver as cd

SHA = "a" * 40
DIGEST = "sha256:" + "b" * 64
IMAGE = cd.IMAGE + "@" + DIGEST


def run_record(workflow, conclusion="success", number=1):
    return dict(id=number, event="push", head_branch="main", head_sha=SHA,
                path=".github/workflows/" + workflow + ".yml", conclusion=conclusion)


class Delivery(unittest.TestCase):
    def test_gates(self):
        ready = run_record("platform")
        self.assertEqual(cd.eligible([ready], SHA), 1)
        for state in (None, "failure", "cancelled", "skipped"):
            self.assertIsNone(cd.eligible([ready, run_record("kind", state)], SHA))
            self.assertIsNone(cd.eligible([ready, run_record("platform", state, 2)], SHA))
        for change in (dict(event="pull_request"), dict(head_branch="other"), dict(head_sha="other")):
            self.assertIsNone(cd.eligible([dict(ready, **change)], SHA))

    def test_exact_manifest(self):
        line = f"pushing manifest for {cd.IMAGE}:{SHA}@{DIGEST} done"
        self.assertEqual(cd.pinned_image(SHA, line), IMAGE)
        for bad in (line.replace(SHA, "latest"), line.replace(cd.IMAGE, "other"),
                    line + "\n" + line.replace(DIGEST, "sha256:" + "c"*64)):
            with self.assertRaises(ValueError):
                cd.pinned_image(SHA, bad)

    @patch.object(cd, "published", return_value=IMAGE)
    @patch.object(cd, "promote")
    def test_no_mutation(self, promote, published):
        with patch.object(cd, "head", return_value=SHA), patch.object(
                cd, "status", return_value=(3, dict(offline=True, image=IMAGE, releaseId=SHA))):
            cd.reconcile()
            published.assert_not_called()
        with patch.object(cd, "head", side_effect=[SHA, "other"]), patch.object(
                cd, "status", return_value=(3, dict(offline=True))):
            with self.assertRaises(RuntimeError):
                cd.reconcile()
        promote.assert_not_called()

    @patch.object(cd, "status", return_value=(4, dict(releaseId=SHA)))
    @patch.object(cd, "smoke", side_effect=[subprocess.CalledProcessError(1, "smoke"), None])
    @patch.object(cd.subprocess, "run")
    @patch.object(cd, "output", return_value="v4.3.3")
    def test_smoke_failure_rolls_back_and_rechecks(self, version, execute, smoke, status):
        with self.assertRaises(subprocess.CalledProcessError):
            cd.promote(SHA, IMAGE, 3)
        self.assertEqual(execute.call_args.args[0], [*cd.HELM, "rollback", "lab", "3", *cd.WAIT])
        self.assertEqual(smoke.call_count, 2)
