"""Post-run independent audit; run only after the timed matrix exits."""
import gzip,hashlib,json,math,statistics
from pathlib import Path
root=Path.cwd(); source=root/'benchmark-results/local-primary'
out=root/'docs/performance/results/matched-stack-local'
s=json.loads((source/'summary.json').read_text()); results=s['results']
checks=[]; rows=[]; populations=[]; paired=[]; clocks=[]; eligible=set()
for case in sorted(source.glob('*-r*')):
    if not case.is_dir(): continue
    raw=(case/'fixture.json').read_bytes(); fixture=json.loads(raw); digest=hashlib.sha256(raw).hexdigest()
    reports=[]
    for stack in ('python-ws','dotnet-ws','dotnet-signalr'):
        trial=case/stack
        if not (trial/'report.json').exists(): continue
        r=json.loads((trial/'report.json').read_text()); reports.append(r)
        for probe in r['browser_clock_offset_probes']:
            clocks.append(dict(case=case.name,stack=stack,before=probe['before'],after=probe['after'],
                offset_change_ms=probe['after']['offset_ms']-probe['before']['offset_ms'],
                endpoint_offset_intervals_disjoint=probe['before']['upper_ms']<probe['after']['lower_ms'] or probe['after']['upper_ms']<probe['before']['lower_ms']))
        assert r['fixture_sha256']==digest,(case,stack,'hash')
        assert r['seed']==fixture['seed']
        samples=json.loads(gzip.decompress((trial/'client-samples.json.gz').read_bytes()))
        assert len(samples)==len(r['client_results'])==r['sessions']
        for raw_client,c in zip(samples,r['client_results']):
            assert raw_client['browser']==c['browser']
            for metric,values in raw_client.items():
                if metric=='browser': continue
                ordered=sorted(values); d=c[metric]
                assert d['n']==len(values)
                assert d['negative']==sum(v<0 for v in values)
                for percentile,fraction in [('p50',.5),('p95',.95),('p99',.99),('max',1)]:
                    expected=round(ordered[math.ceil(len(ordered)*fraction)-1],3) if ordered else None
                    assert d[percentile]==expected,(case,stack,metric,percentile)
                populations.append(dict(case=case.name,stack=stack,browser=c['browser'],metric=metric,n=d['n'],negative=d['negative']))
        backend=json.loads((trial/'backend.json').read_text())
        measured=[x for x in backend['samples'] if r['measurement_start_epoch_ms']<=x['startedAt']<r['measurement_end_epoch_ms']]
        assert len(measured)==r['measured_poll_count']
        for key,field in [('source_query_mapping_ms','query'),('cache_rules_projection_ms','apply')]:
            ordered=sorted(x[field] for x in measured)
            for percentile,fraction in [('p50',.5),('p95',.95),('p99',.99),('max',1)]:
                assert r[key][percentile]==round(ordered[math.ceil(len(ordered)*fraction)-1],3)
        checks.append(dict(case=case.name,stack=stack,fixture_sha256=digest,client_count=len(samples),raw_percentiles_verified=True,backend_percentiles_verified=True,correct=r['correct']))
    if len(reports)==3:
        if all(r['correct'] for r in reports): eligible.add((reports[0]['profile'],reports[0]['sessions'],reports[0]['seed']))
        by={r['stack']:r for r in reports}
        p=by['python-ws']
        paired.append(dict(case=case.name,all_stacks_passed=all(r['correct'] for r in reports),python_peak_rss=p['peak_sampled_rss_mib'],
            python_lower_than_both=all(p['peak_sampled_rss_mib']<r['peak_sampled_rss_mib'] for r in reports if r['stack']!='python-ws'),
            dotnet_ws_minus_python_mib=by['dotnet-ws']['peak_sampled_rss_mib']-p['peak_sampled_rss_mib'],
            signalr_minus_python_mib=by['dotnet-signalr']['peak_sampled_rss_mib']-p['peak_sampled_rss_mib']))
metrics=['startup_preclient_rss_mib','warmup_end_rss_mib','peak_sampled_rss_mib','cpu_percent_one_core','worst_t1_p95','worst_t3_p95','worst_t4_p95','worst_e2e_p95','worst_alert_receipt_p95','worst_alert_visible_p95','median_lightweight_payload_bytes','min_browser_render_correlation_pct']
for profile in ('normal','high','peak','burst'):
    for sessions in (20,30):
        for stack in ('python-ws','dotnet-ws','dotnet-signalr'):
            group=[r for r in results if r['profile']==profile and r['sessions']==sessions and r['stack']==stack and (r['profile'],r['sessions'],r['seed']) in eligible]
            if not group: continue
            stats={}
            for key in metrics:
                vals=[r[key] for r in group if r.get(key) is not None]
                stats[key]=dict(n=len(vals),median=statistics.median(vals) if vals else None,min=min(vals) if vals else None,max=max(vals) if vals else None)
            for key in ['cache_rules_projection_ms','source_query_mapping_ms','writer_lag_ms']:
                for q in ['p50','p95','p99','max']:
                    vals=[r[key][q] for r in group]
                    stats[key+'_'+q]=dict(n=len(vals),median=statistics.median(vals),min=min(vals),max=max(vals))
            rows.append(dict(profile=profile,sessions=sessions,stack=stack,trials=len(group),metrics=stats))
audit=dict(trials_expected=72,trials_attempted=len(results),trials_completed=sum(r.get('status')!='incomplete' for r in results),
    trials_passed=sum(r['correct'] for r in results),trials_failed=sum(not r['correct'] and r.get('status')!='incomplete' for r in results),
    trials_incomplete=sum(r.get('status')=='incomplete' for r in results),eligible_matched_groups=len(eligible),checks=checks,browser_clock_audit=clocks,paired_memory=paired,scenario_statistics=rows,populations=populations)
(out/'analysis.json').write_text(json.dumps(audit,indent=2)+'\n')
lines=['# Measured findings','',f"Primary matrix: {audit['trials_completed']}/72 completed; {audit['trials_passed']} passed; {audit['trials_failed']} failed; {audit['trials_incomplete']} incomplete.",'',
    'The tables show median [minimum–maximum] across eligible complete passing three-stack groups (up to three seeds). Failed groups remain in the evidence and paired-memory audit; they are excluded from comparison summaries. These are trial-level summaries, not confidence intervals. Consult analysis.json for all stage quantiles, counts and paired memory differences.','',
    '| Workload | Sessions | Stack | Peak RSS MiB | CPU % of one core | T2 P95 ms | T3 P95 ms | E2E P95 ms |',
    '|---|---:|---|---:|---:|---:|---:|---:|']
for row in rows:
    def cell(key):
        d=row['metrics'][key]
        return '—' if d['median'] is None else f"{d['median']:.3f} [{d['min']:.3f}–{d['max']:.3f}]"
    lines.append('| '+ ' | '.join([row['profile'],str(row['sessions']),row['stack'],*[cell(k) for k in ['peak_sampled_rss_mib','cpu_percent_one_core','cache_rules_projection_ms_p95','worst_t3_p95','worst_e2e_p95']]])+' |')
lines+=['',f"Python peak sampled RSS was below both .NET configurations in {sum(p['python_lower_than_both'] for p in paired)}/{len(paired)} matched workload/session/seed groups.",'',
    'The independent post-processing audit recalculated client and backend percentiles from retained raw samples and verified saved fixture fingerprints, client counts and poll cohorts. See analysis.json for the machine-readable audit.']
(out/'FINDINGS.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({k:v for k,v in audit.items() if k.startswith('trials_')}))
