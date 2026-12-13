import unittest
import collect as c
from readiness import assess


def group(kind, scope, n=1, complete=1, responded=1, empty=0, partial=0):
    return dict(kind=kind, scope=scope, attempted=n, complete=complete,
                responded=responded, empty=empty, partial=partial)

class ReadinessTests(unittest.TestCase):
    def report(self):
        rows = [group('rss', m, 6, 6, 6) for m in c.MEDIA.values()]
        rows += [group(k, ds[0]) for k in ('news','cafe') for ds in c.DISTRICTS.values()]
        return dict(by_scope=rows, configuration_errors=0)

    def test_all_respond(self):
        result = assess(self.report())
        self.assertTrue(result['source_probe_pass'])
        self.assertFalse(result['recall_measured'])
        self.assertFalse(result['deployment_verified'])

    def test_missing_cafe(self):
        r = self.report(); r['by_scope'] = [x for x in r['by_scope'] if x['kind'] != 'cafe']
        result = assess(r)
        self.assertEqual(result['naver']['cafe'], 'not_configured_or_missing')
        self.assertFalse(result['source_probe_pass'])

    def test_empty_and_failed(self):
        r = self.report(); a,b = r['by_scope'][:2]
        a['empty'] = 6; b['responded'] = b['complete'] = 0
        result = assess(r)
        self.assertEqual(result['newspapers'][a['scope']], 'empty_response')
        self.assertEqual(result['newspapers'][b['scope']], 'failed')
        self.assertFalse(result['source_probe_pass'])

    def test_partial_and_invalid_configuration(self):
        r = self.report(); a = r['by_scope'][0]; a['complete']=5; a['responded']=5; a['partial']=1
        self.assertEqual(assess(r)['newspapers'][a['scope']], 'partial')
        r = self.report(); r['configuration_errors']=1
        self.assertFalse(assess(r)['source_probe_pass'])

    def test_partial_only_not_total_failure(self):
        r=self.report(); a=r['by_scope'][0]; a['complete']=0; a['responded']=0; a['partial']=6
        self.assertEqual(assess(r)['newspapers'][a['scope']], 'partial')

    def test_missing_newspaper_topics_not_ready(self):
        r = self.report(); a = r['by_scope'][0]
        a.update(attempted=1, complete=1, responded=1)
        result = assess(r)
        self.assertEqual(result['newspapers'][a['scope']], 'incomplete_probe')
        self.assertFalse(result['source_probe_pass'])

    def test_zero_attempts_not_ready(self):
        r = self.report(); a = r['by_scope'][-1]
        a.update(attempted=0, complete=0, responded=0)
        self.assertEqual(assess(r)['naver']['cafe'], 'incomplete_probe')

    def test_response_without_eligible_articles_is_visible(self):
        r = self.report()
        r['results'] = [dict(kind='rss', scope='부산일보', dated=0, returned_candidates=5)]
        result = assess(r)
        self.assertTrue(result['source_probe_pass'])
        self.assertEqual(result['eligible_evidence'][0]['queries_with_eligible'], 0)
        self.assertEqual(result['eligible_evidence'][0]['eligible_occurrences'], 0)

    def test_eligible_occurrences_are_not_unique_recall(self):
        r = self.report()
        r['results'] = [dict(kind='rss', scope='부산일보', dated=2), dict(kind='rss', scope='부산일보', dated=3)]
        result = assess(r)
        self.assertEqual(result['eligible_evidence'][0], dict(kind='rss', scope='부산일보', queries=2, queries_with_eligible=2, eligible_occurrences=5))
        self.assertFalse(result['recall_measured'])

class NaverConnectionTests(unittest.TestCase):
    def test_no_credentials(self):
        from unittest.mock import patch
        import probe
        with patch.dict('os.environ', {}, clear=True), patch.object(c,'get') as get:
            self.assertEqual(probe.naver_connection('news')['status'],'not_configured')
            get.assert_not_called()

    def test_single_page_empty_still_authenticated(self):
        from unittest.mock import patch
        import probe
        with patch.dict('os.environ', {'NAVER_CLIENT_ID':'fake','NAVER_CLIENT_SECRET':'fake'}, clear=True), patch.object(c,'get',return_value=b'{"items":[]}') as get:
            self.assertEqual(probe.naver_connection('cafe')['status'],'authenticated')
            self.assertIn('cafearticle?',get.call_args.args[0])
            self.assertIn('display=1',get.call_args.args[0])
            get.assert_called_once()

    def test_http_error_does_not_expose_secret(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        import probe
        with patch.dict('os.environ', {'NAVER_CLIENT_ID':'fake','NAVER_CLIENT_SECRET':'fake'}, clear=True), patch.object(c,'get',side_effect=HTTPError('https://example.com',401,'secret',{},None)):
            result=probe.naver_connection('news')
            self.assertEqual(result['error'],'HTTP 401')
            self.assertNotIn('secret',str(result))

    def test_invalid_response(self):
        from unittest.mock import patch
        import probe
        with patch.dict('os.environ', {'NAVER_CLIENT_ID':'fake','NAVER_CLIENT_SECRET':'fake'}, clear=True), patch.object(c,'get',return_value=b'{"error":"secret"}'):
            self.assertEqual(probe.naver_connection('news'),{'status':'invalid_response'})

    def test_strict_keeps_failure(self):
        r=ReadinessTests().report()
        r['naver_connection']={'news':{'status':'authenticated'},'cafe':{'status':'failed'}}
        self.assertFalse(assess(r)['source_probe_pass'])

    def test_connection_only_not_full_coverage(self):
        r=ReadinessTests().report()
        r['naver_connection']={k:{'status':'authenticated'} for k in ('news','cafe')}
        for row in r['by_scope']:
            if row['kind'] in ('news','cafe'):row['complete']=0
        result=assess(r)
        self.assertTrue(result['connection_diagnostic_pass'])
        self.assertFalse(result['source_probe_pass'])
        self.assertFalse(result['naver_publication_enabled'])
