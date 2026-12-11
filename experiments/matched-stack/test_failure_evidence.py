"""An interrupted execution must survive consolidation and offline rendering."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import run

class FailureEvidenceTests(unittest.TestCase):
    def test_failed_trial_is_retained(self):
        self.check_retention(False)
    def test_failed_trial_after_directory_created(self):
        self.check_retention(True)
    def check_retention(self,created):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'results'
            args=SimpleNamespace(output=str(output),profiles=['normal'],sessions=[20],
                repetitions=1,seed=42,warmup=1,seconds=3,recovery=0,exception_rate=.1,
                browsers=1,poll_ms=100,monitor=False,raw_samples=True,parity_report=None,
                opening_burst_orders=10000,opening_burst_ms=1000,rate_profile=[5000,3000,1000,2000,4000,2000,5000])
            async def fail(*positional):
                if created:positional[6].mkdir()
                raise RuntimeError('synthetic failure')
            with patch.object(run,'trial',side_effect=fail), \
                 patch.object(run,'async_playwright') as playwright, \
                 patch.object(run.http.server,'ThreadingHTTPServer'), \
                 patch.object(run.subprocess,'check_output',return_value='test-version'), \
                 patch.object(run.threading,'Thread'):
                playwright.return_value.__aenter__=AsyncMock(return_value=MagicMock())
                playwright.return_value.__aexit__=AsyncMock(return_value=False)
                with self.assertRaisesRegex(RuntimeError,'synthetic failure'):
                    asyncio.run(run.main(args))
            summary=json.loads((output/'summary.json').read_text())
            self.assertEqual(len(summary['results']),1)
            result=summary['results'][0]
            self.assertFalse(result['correct'])
            self.assertEqual(result['status'],'incomplete')
            self.assertEqual(result['error_type'],'RuntimeError')
            self.assertEqual(len(result['fixture_sha256']),64)
            self.assertTrue((output/'normal-20-r1/python-ws/incomplete.json').exists())
            self.assertIn('incomplete',(output/'report.html').read_text())

if __name__=='__main__': unittest.main()
