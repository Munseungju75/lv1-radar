import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import verify_deployment as v

class Deployment(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/'index.html').write_bytes(b'html')
        (self.root/'data.json').write_bytes(b'json')

    def test_matches_both(self):
        with patch.object(v, 'urlopen', side_effect=[io.BytesIO(b'html'), io.BytesIO(b'json')]) as get:
            self.assertTrue(v.verify_once('https://example.org/radar/', self.root))
            self.assertIn('/radar/data.json?verify=', get.call_args.args[0].full_url)

    def test_stale_json(self):
        with patch.object(v, 'urlopen', side_effect=[io.BytesIO(b'html'), io.BytesIO(b'old')]):
            self.assertFalse(v.verify_once('https://example.org', self.root))

    def test_invalid_url(self):
        with patch.object(v, 'urlopen') as get:
            with self.assertRaises(ValueError):
                v.verify_once('http://example.org', self.root)
            get.assert_not_called()

    def test_bounded_retry(self):
        with patch.object(v, 'verify_once', side_effect=[OSError(), False, True]) as check, patch.object(v.time, 'sleep') as sleep:
            self.assertTrue(v.verify('https://example.org', self.root, attempts=3))
            self.assertEqual(check.call_count, 3)
            self.assertEqual(sleep.call_count, 2)

    def test_failure(self):
        with patch.object(v, 'verify_once', return_value=False) as check, patch.object(v.time, 'sleep'):
            self.assertFalse(v.verify('https://example.org', self.root, attempts=2))
            self.assertEqual(check.call_count, 2)

    def test_oversized_local_file_not_requested(self):
        with patch.object(v, 'MAX_BYTES', 3), patch.object(v, 'urlopen') as get:
            with self.assertRaises(ValueError):
                v.verify_once('https://example.org', self.root)
            get.assert_not_called()
