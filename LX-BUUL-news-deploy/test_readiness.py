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
