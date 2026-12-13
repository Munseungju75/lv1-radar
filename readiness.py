"""Read-only source readiness report. No publication, secrets or article bodies."""
import json
import sys
import collect as c
import probe


def assess(report):
    groups = {(x['kind'], x['scope']): x for x in report['by_scope']}
    def state(rows, expected, queries_per_scope):
        if len(rows) != expected or any(not r for r in rows):
            return 'not_configured_or_missing'
        if any(r['attempted'] != queries_per_scope for r in rows):
            return 'incomplete_probe'
        if not any(r['responded'] or r['partial'] for r in rows):
            return 'failed'
        if any(r['complete'] != r['attempted'] for r in rows):
            return 'partial'
        if not any(r['attempted'] > r['empty'] for r in rows):
            return 'empty_response'
        return 'responding'
    papers = {name: state([groups.get(('rss', name))], 1, len(c.TOPICS)) for name in c.MEDIA.values()}
    providers = {}
    for kind in ('news', 'cafe'):
        rows = [groups.get((kind, ds[0])) for ds in c.DISTRICTS.values()]
        providers[kind] = state(rows, len(c.DISTRICTS), 1)
        if report.get('naver_connection', {}).get(kind, {}).get('status') == 'authenticated' and all(r and r['attempted']==1 and r['responded']==1 for r in rows):
            providers[kind] = 'connection_only' 
    ready = all(x == 'responding' for x in [*papers.values(), *providers.values()]) and not report['configuration_errors']
    if 'naver_connection' in report:
        ready = ready and all(report['naver_connection'].get(k, {}).get('status') == 'authenticated' for k in ('news','cafe'))
    # A responding search is not necessarily a usable newsletter result.
    # Count per-query eligible rows separately; overlapping queries are not additive recall.
    evidence = {}
    for row in report.get('results', []):
        key = (row['kind'], row['scope'])
        entry = evidence.setdefault(key, {'queries': 0, 'queries_with_eligible': 0, 'eligible_occurrences': 0})
        entry['queries'] += 1
        count = row.get('dated', 0)
        entry['queries_with_eligible'] += int(count > 0)
        entry['eligible_occurrences'] += count
    evidence_rows = [dict(kind=k[0], scope=k[1], **v) for k,v in sorted(evidence.items())]
    return {'newspapers': papers, 'naver': providers,
            'eligible_evidence': evidence_rows,
            'naver_connection': report.get('naver_connection', {}),
            'configuration_errors': report['configuration_errors'],
            'source_probe_pass': ready,
            'naver_publication_enabled': False,
            'connection_diagnostic_pass': all(v=='responding' for v in papers.values()) and not report['configuration_errors'] and all(v in ('responding','connection_only') for v in providers.values()) and all(report.get('naver_connection', {}).get(k, {}).get('status')=='authenticated' for k in ('news','cafe')), 
            'recall_measured': False, 'deployment_verified': False}


def main():
    report = probe.run_report()
    result = assess(report)
    print(json.dumps({'readiness': result, 'diagnostics': report}, ensure_ascii=False, indent=2))
    if '--strict' in sys.argv and not result['connection_diagnostic_pass']:
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
