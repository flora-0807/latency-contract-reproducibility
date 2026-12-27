"""Reconstruct estimates from complete per-run records, with run-level uncertainty."""
import argparse
from collections import defaultdict
from math import ceil, log, sqrt
from pathlib import Path
import statistics
import numpy as np
from _tables import ROOT, DATA, config, records, export, split_runs, contrasts, check_pair

S = config('statistics')
NOM = config('nominal')
ALPHA = S['alpha']
TARGET = NOM['risk_target']


def indices(design, n, rng=None):
    settings = S[design]
    if rng is None:
        rng = np.random.default_rng(settings['seed'])
    return rng.integers(0, n, size=(settings['replicates'], n))


def upper_bound(x):
    """Invert the bounded-mean product test in log space."""
    lo, hi = 0., 1.
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.log1p(mid - x).sum() < -log(ALPHA):
            lo = mid
        else:
            hi = mid
    return hi


def ci(x, ix):
    b = np.mean(x[ix], axis=1)
    return np.quantile(b, [ALPHA / 2, 1 - ALPHA / 2])


def add(output, key, metric, x, unit, ix=None, ref=None, counts=None, upper=None,
        target=False):
    lo, hi = ('', '') if ix is None else ci(x, ix)
    pooled = ''
    num, den = ('', '') if counts is None else counts
    if counts is not None and den:
        pooled = 100. * num / den
    row = dict(study=key[0], scenario=key[1], condition=key[2], method=key[3],
               reference_condition=ref[2] if ref else '', reference_method=ref[3] if ref else '',
               metric=metric, unit=unit, n=len(x), estimate=float(np.mean(x)), low95=lo, high95=hi,
               upper95='' if upper is None else upper, numerator=num, denominator=den,
               pooled_pct=pooled, under_target=int(sum(x < 100*TARGET)) if target else '',
               positive=int(sum(x > 0)) if ref else '', tied=int(sum(x == 0)) if ref else '',
               negative=int(sum(x < 0)) if ref else '')
    output.append(row)


def column(rows, field):
    return np.array([float(r[field]) for r in rows])


def packet_analysis(output):
    groups = split_runs()
    design = {'fig3': 'fig3', 'resources': 'reservation', 'timing': 'timing',
              'acknowledgment': 'timing', 'feedback': 'feedback', 'sensitivity': 'sensitivity'}
    endpoints = dict(startup=('startup_failed', 'startup_offered'),
                     full=('hard_failed', 'hard_offered'), existing=('base_failed', 'base_offered'),
                     additional=('added_failed', 'added_offered'), blocking=('blocked_count', 'added_offered'),
                     premature=('pre_effective_count', 'added_offered'),
                     elastic_delivery=('elastic_delivered_bytes', 'elastic_offered_bytes'))
    # Preserve the original order of random draws for individual arms.
    schedule = sorted((v[0]['block'], k) for k, v in groups.items() if design[k[0]] == 'timing')
    stream = np.random.default_rng(S['timing']['seed'])
    timing_ix = {k: indices('timing', len(groups[k]), stream) for _, k in schedule}
    stream = np.random.default_rng(S['feedback']['seed'])
    fb_ix = {m: indices('feedback', 400, stream)
             for m in config('feedback')['actions'] + ['paired']}
    values = {}
    for k, rows in groups.items():
        name, sc, cond, method = k
        design_name = design[name]
        if design_name == 'timing':
            ix = timing_ix.pop(k)
        elif name == 'feedback':
            ix = fb_ix[method]
        else:
            ix = indices(design_name, len(rows))
        values[k] = {}
        for metric, (field, denominator) in endpoints.items():
            x, y = column(rows, field), column(rows, denominator)
            if np.any(x < 0) or np.any(x > y) or np.any(y <= 0):
                raise ValueError((k, metric))
            rates = x / y
            values[k][metric] = rates
            primary = metric in ('startup', 'full')
            u = None
            if primary and name == 'fig3' and method == 'compiler':
                u = 100 * upper_bound(rates)
            add(output, k, metric, 100 * rates, 'percent', ix,
                counts=(int(x.sum()), int(y.sum())), upper=u, target=primary)
        add(output, k, 'switches', column(rows, 'profile_switches'), 'count')
        if name == 'sensitivity':
            add(output, k, 'success_latency', column(rows, 'mean_success_latency_ms'), 'ms', ix)
            s, e = config('channel_sensitivity')['episode_ms']
            add(output, k, 'low_occupancy', 100 * column(rows, 'low_ms') / (e-s), 'percent', ix)
            for f in ['queue_loss', 'deadline_expired']:
                add(output, k, f, column(rows, f), 'count')
        if name == 'feedback':
            change = config('feedback')['environment_change_ms']
            pre = [bool(r['feedback_trigger_ms']) and float(r['feedback_trigger_ms']) < change for r in rows]
            add(output, k, 'upgrade_before_change', 100 * np.array(pre), 'percent',
                counts=(sum(pre), len(rows)))
            for f in ('feedback_requests', 'renegotiation_needed'):
                add(output, k, f, column(rows, f), 'count')
        if name == 'acknowledgment':
            add(output, k, 'timeouts', column(rows, 'ack_timeout_count'), 'count')
            conditional = [float(r['activated_deadline_failure_rate']) for r in rows
                           if r['activated_deadline_failure_rate']]
            if conditional:
                add(output, k, 'conditional_after_gate', 100 * np.array(conditional), 'percent')
        if name == 'fig3' and cond == 'b' and method == 'ack_gated_activation':
            for delay in sorted({int(r['delay_ms']) for r in rows}):
                part = [r for r in rows if int(r['delay_ms']) == delay]
                add(output, k, 'blocks_at_{}ms'.format(delay), column(part, 'blocked_count'), 'count')

    for k, ref in contrasts(groups):
        check_pair(k, ref, groups[k], groups[ref])
        ds = design[k[0]]
        if ds == 'timing':
            ds = 'timing_contrasts'
        ix = fb_ix['paired'] if ds == 'feedback' else indices(ds, len(groups[k]))
        for metric in ('startup', 'full', 'blocking', 'premature'):
            diff = 100 * (values[k][metric] - values[ref][metric])
            add(output, k, metric, diff, 'pp', ix, ref)
            if metric == 'startup' and k[0] == 'acknowledgment':
                add(output, k, 'on_time_startup', -diff, 'pp', ix, ref)
    episodes(output, groups)


def episodes(output, groups):
    windows = defaultdict(list)
    for table in ['fig3', 'timing', 'resources', 'feedback']:
        for row in records(table + '/episodes'):
            windows[row['run_id']].append(row)
    for k, group in groups.items():
        if k[0] == 'sensitivity':
            continue  # One episode per run. See startup under_target.
        all_windows = []
        for run in group:
            ep = windows[run['run_id']]
            for field in ['startup_failed', 'startup_offered']:
                if sum(int(r[field]) for r in ep) != int(run[field]):
                    raise ValueError('Episode mismatch in ' + run['run_id'])
            all_windows.extend(ep)
        x = column(all_windows, 'startup_failed') / column(all_windows, 'startup_offered')
        add(output, k, 'episode_failure', 100*x, 'percent', target=True)
        if k[0] == 'fig3' and k[1] == 'periodic_control' and k[3] == 'compiler':
            d = NOM['scenarios'][k[1]]['critical_deadline_ms']
            subset = x[column(all_windows, 'longest_low_ms') >= d]
            add(output, k, 'episodes_with_miss_given_low_spell', 100 * (subset > 0), 'percent',
                counts=(int(sum(subset > 0)), len(subset)))
        if k[0] == 'timing' and k[2] == 'uniform30to90_random':
            for early in [True, False]:
                first = [e for e in all_windows if int(e['episode']) == 0 and
                         (int(e['start_ms']) < int(e['effect_ms'])) == early]
                metric = 'first_before_ready' if early else 'first_at_or_after_ready'
                add(output, k, metric, 100 * column(first, 'startup_failed') /
                    column(first, 'startup_offered'), 'percent')

def validate(x):
    mean = statistics.fmean(x)
    half = S['validation_t'] * statistics.stdev(x) / sqrt(len(x))
    lower, upper = max(0, mean-half), min(1, mean+half)
    if max(x) == 0:
        upper = 1 - ALPHA**(1/len(x))
    if min(x) == 1:
        lower = ALPHA**(1/len(x))
    return lower, upper


def profile(name):
    q, scheduler, ratio = name.split('-')
    return NOM['profile_shares'][int(q[1:])-1], scheduler, float(ratio[1:])


def admission(out):
    """Recompute the screen and validation from numerators and denominators."""
    cfg = NOM['admission']
    by_pair = defaultdict(list)
    for row in records('calibration/admission'):
        by_pair[row['scenario'], row['stage'], row['base_profile'], row['target_profile']].append(row)
    summary, eligible = [], defaultdict(list)
    for (sc, stage, base, target), runs in sorted(by_pair.items()):
        a, b = cfg['screen_seed_range' if stage == 'screen' else 'validation_seed_range']
        if sorted(int(r['seed']) for r in runs) != list(range(a, b+1)):
            raise ValueError('Incomplete admission evidence')
        screen = stage == 'screen'
        cut = TARGET * (cfg['risk_guard_fraction'] if screen else 1)
        extra = cfg['quality_guard'] if screen else 0
        row = dict(scenario=sc, stage=stage, base_profile=base, target_profile=target, n=len(runs))

        def read_bytes(field):
            z = column(runs, field + '_bytes')
            if not np.isfinite(z).all() or (z < 0).any():
                raise ValueError('Invalid counter: ' + field)
            return z

        src = np.abs(
            read_bytes('elastic_potential') -
            (read_bytes('elastic_released') +
             read_bytes('elastic_expired') +
             read_bytes('elastic_suppressed'))
        )

        net = np.abs(
            read_bytes('network_offered') -
            (read_bytes('network_loss') +
             read_bytes('network_served') +
             read_bytes('network_expired_remaining'))
        )

        ok = bool(
            (src <= cfg['source_balance_tolerance_bytes']).all()
            and
            (net <= cfg['network_balance_tolerance_bytes']).all()
        )

        row.update(
            max_source_abs_error_bytes=float(src.max()),
            max_network_abs_error_bytes=float(net.max()),
            accounting_ok=int(ok)
        )
        for field in runs[0]:
            if not field.endswith('_offered'):
                continue
            stem = field[:-8]
            elastic = stem.startswith('elastic_')
            value = stem + ('_delivered' if elastic else '_failed')
            x = [int(r[value])/int(r[field]) for r in runs if r[field] and int(r[field])]
            if not x and stage != 'fallback':
                raise ValueError('Missing evidence: ' + field)
            row[stem + '_pct'] = 100 * statistics.fmean(x) if x else ''
            row[stem + '_bound_pct'] = ''
            if not x:
                continue
            limit = statistics.fmean(x) if screen else validate(x)[0 if elastic else 1]
            if not screen:
                row[stem + '_bound_pct'] = 100 * limit
            if elastic:
                floor = (cfg['base_elastic_floor'] if stem == 'elastic_outside'
                         else NOM['scenarios'][sc]['elastic_floor'])
                ok = ok and limit >= floor + extra
            else:
                ok = ok and limit <= cut
        row.update(passed=int(ok), cost='', selected='')
        if screen:
            p, q = profile(base), profile(target)
            cost = (statistics.fmean(column(runs, 'resource_share')) +
                    NOM['degradation_cost_weight'] * (1-q[2]) +
                    NOM['switch_cost'] * statistics.fmean(column(runs, 'switches')))
            row['cost'] = cost
            if ok:
                eligible[sc].append((cost, sum(i != j for i, j in zip(p, q)),
                                     p[0], q[0], -q[2], p[1], q[1], base, target))
        summary.append(row)
    for row in summary:
        if row['stage'] != 'fallback':
            key = (row['base_profile'], row['target_profile'])
            row['selected'] = int(bool(eligible[row['scenario']]) and
                                  min(eligible[row['scenario']])[-2:] == key)
            if row['stage'] == 'validate' and not row['selected']:
                raise ValueError('Validation pair differs from the screening winner.')
    export(out / 'admission_summary.csv', summary)


def control_analysis(output):
    delays = defaultdict(list)
    for r in records('calibration/timer'):
        delays[r['scenario']].append(int(r['delay_ms']))
    for sc, values in sorted(delays.items()):
        for q in config('acknowledgment')['packet']['timer_quantiles']:
            key = ('calibration', sc, 'empirical', 'timer')
            x = np.array(sorted(values))
            add(output, key, 'p{}'.format(round(100*q)), x, 'ms')
            # The estimate here is an order statistic, not a mean.
            output[-1]['estimate'] = x[ceil(q * len(x))-1]
    sizes = defaultdict(list)
    for r in records('acknowledgment/scaling'):
        sizes[int(r['node_count']), float(r['ack_loss_probability'])].append(r)
    for (n, loss), rows in sorted(sizes.items()):
        rows.sort(key=lambda r: int(r['seed']))
        k = ('state', 'multi_node', f'n={n}/loss={loss}', 'confirm')
        ix = indices('state', len(rows))
        for field, unit in [('extra_blocking_ms', 'ms'), ('total_control_bytes', 'bytes'),
                            ('total_control_messages', 'count')]:
            add(output, k, field, column(rows, field), unit, ix)
        timeouts = np.array([r['timed_out'].lower() in ('1', 'true') for r in rows])
        add(output, k, 'timeouts', timeouts*100, 'percent', ix, counts=(int(timeouts.sum()), len(rows)))
    import json
    cases = json.loads((DATA/'acknowledgment/cases.json').read_text(encoding='utf-8'))
    passed = [all(t['expected_gate_open'] == t['actual_gate_open'] for t in c['observations'])
              for c in cases]
    k = ('state', 'multi_node', 'scripted', 'confirm')
    add(output, k, 'matched_cases', 100*np.array(passed), 'percent', counts=(sum(passed), len(cases)))
    rev = next(c for c in cases if c['case'] == 'delayed_revocation')
    begin, end = rev['unobserved_revocation_risk_window_ms']
    add(output, k, 'revocation_lag', np.array([end - begin]), 'ms')


def main(out):
    output = []
    packet_analysis(output)
    admission(out)
    control_analysis(output)
    export(out / 'statistical_summary.csv', output)
    print('Wrote {} estimates and the admission summary.'.format(len(output)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'results')
    main(parser.parse_args().out)
