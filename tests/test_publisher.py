import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import publisher


class PublisherTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.exe = self.root/'VertexViewer.exe'
        self.exe.write_bytes(b'MZ isolated publisher fixture')
        self.manifest = self.root/'policy'/'manifest.json'
        self.key = Ed25519PrivateKey.generate()
        for target, value in (('MANIFEST', self.manifest), ('load_key', lambda: self.key)):
            mock = patch.object(publisher, target, value)
            mock.start()
            self.addCleanup(mock.stop)
        clock = patch.object(publisher.time, 'time', return_value=1800000000)
        clock.start()
        self.addCleanup(clock.stop)
        self.release('older')

    def run_publisher(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            publisher.main(list(args))

    def release(self, build, *extra):
        self.run_publisher('release', '--build', build, '--exe', str(self.exe), *extra)

    def test_new_release_preserves_old_build_without_explicit_revocation(self):
        previous = publisher.read_policy(self.key)
        self.release('latest')
        policy = publisher.read_policy(self.key)  # Also verifies the signature.
        self.assertEqual(policy['serial'], previous['serial']+1)
        self.assertEqual(policy['builds']['older']['state'], 'active')
        self.assertEqual(policy['builds']['latest']['state'], 'active')
        self.assertEqual({b for b,e in policy['builds'].items() if e['state']=='active'}, {'older', 'latest'})

    def test_releasing_latest_again_preserves_previous_authorization(self):
        self.release('latest')
        self.release('latest', '--days', '10')
        policy = publisher.read_policy(self.key)
        self.assertEqual(policy['builds']['latest']['not_after'], 1800000000+10*86400)
        self.assertEqual(policy['builds']['older']['state'], 'active')

    def test_failed_release_does_not_revoke_existing_build(self):
        original = self.manifest.read_bytes()
        self.exe.unlink()
        with self.assertRaises(SystemExit):
            self.release('latest')
        self.assertEqual(self.manifest.read_bytes(), original)
        self.assertEqual(publisher.read_policy(self.key)['builds']['older']['state'], 'active')

    def test_revoked_build_cannot_be_reactivated(self):
        self.release('latest', '--retire-others')
        original = self.manifest.read_bytes()
        with self.assertRaises(SystemExit):
            self.release('older')
        self.assertEqual(self.manifest.read_bytes(), original)

    def test_replacing_bytes_under_same_build_id_is_rejected(self):
        original = self.manifest.read_bytes()
        self.exe.write_bytes(b'MZ altered fixture')
        with self.assertRaises(SystemExit):
            self.release('older')
        self.assertEqual(self.manifest.read_bytes(), original)

    def test_legacy_retire_flag_remains_compatible(self):
        self.release('latest', '--retire-others')
        self.assertEqual(publisher.read_policy(self.key)['builds']['older']['state'], 'revoked')


if __name__ == '__main__':
    unittest.main()
