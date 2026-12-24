"""Read the public records and reject incomplete or incorrectly paired groups."""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'


def config(name):
    return json.loads((ROOT / 'configs' / (name + '.json')).read_text(encoding='utf-8'))


def records(name):
    with (DATA / (name + '.csv')).open(encoding='utf-8', newline='') as handle:
        yield from csv.DictReader(handle)


def export(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def split_runs():
    """Key = (study, workload, experimental condition, policy)."""
    groups, ids = defaultdict(list), set()
    sources = ['fig3', 'timing', 'acknowledgment', 'resources', 'feedback', 'sensitivity']
    for name in [s + '/runs' for s in sources] + ['fig3/reactive_ack']:
        for r in records(name):
            if r['run_id'] in ids:
                raise ValueError('Duplicate run ' + r['run_id'])
            ids.add(r['run_id'])
            study = name.split('/')[0]
            condition = r.get('condition', 'nominal')
            if study == 'fig3':
                condition = r['panel']
                for old, new in [('offered_new', 'added_offered'), ('blocked_new', 'blocked_count'),
                                 ('early_release', 'pre_effective_count'), ('switches', 'profile_switches')]:
                    r[new] = r[old]
            elif study == 'sensitivity':
                condition = '/'.join(r[k] for k in ('channel', 'delay_mode', 'dt_ms'))
            for term in ['offered', 'failed']:
                if int(r['hard_' + term]) != int(r['base_' + term]) + int(r['added_' + term]):
                    raise ValueError('Inconsistent packet counts in ' + r['run_id'])
            groups[study, r['scenario'], condition, r['method']].append(r)
    expected = {
        'fig3': 6000, 'timing': 5800, 'acknowledgment': 9000, 'resources': 1600,
        'feedback': 800, 'sensitivity': 1200
    }
    for study, n in expected.items():
        if sum(len(g) for k, g in groups.items() if k[0] == study) != n:
            raise ValueError('Incomplete run table for ' + study)
    for k, group in groups.items():
        group.sort(key=lambda r: int(r['seed']))
        if len(group) not in (100, 400) or len({r['seed'] for r in group}) != len(group):
            raise ValueError('Missing or repeated seeds for ' + str(k))
    return dict(sorted(groups.items()))


def contrasts(groups):
    """Yield paired keys in subtraction order. Keep the two panel populations separate."""
    for k in groups:
        study, sc, cond, method = k
        ref, arm = cond, method
        if study == 'fig3':
            arm = 'compiler' if cond == 'a' else 'ack_gated_activation'
        elif study == 'resources':
            arm = 'registered_compiler'
        elif study == 'feedback':
            arm = 'monitor_adapt'  # Positive failure contrast denotes benefit.
        elif study == 'timing' and '_lead' in cond:
            if cond.startswith('uniform'):
                yield k, (study, sc, cond.replace('uniform30to90', 'fixed60'), method)
            ref = cond.split('_lead')[0] + '_lead60'
        elif study == 'acknowledgment':
            arm = 'ack0' if cond == 'synthetic_tail_stress' else 'timer90'
        elif study == 'sensitivity':
            channel, delay, step = cond.split('/')
            if step == '1.0':
                ref = '/'.join(['original', delay, step])
            else:
                ref = '/'.join([channel, delay, '1.0'])
        if (cond, method) != (ref, arm):
            yield k, (study, sc, ref, arm)


def check_pair(k, ref, left, right):
    if len(left) != len(right):
        raise ValueError('Different group sizes')
    for a, b in zip(left, right):
        if a['seed'] != b['seed']:
            raise ValueError('Unmatched seeds')
        if k[0] == 'sensitivity' and k[2].split('/')[0] != ref[2].split('/')[0]:
            continue  # The channel law itself changes.
        if k[0] == 'timing' and k[1] == 'event_sensing' and a['start_ms'] != b['start_ms']:
            continue  # The gap intervention shifts arrivals.
        for field in ('trace_hash', 'external_trace_hash'):
            if field in a and a[field] != b[field]:
                raise ValueError('Different external traces for ' + a['run_id'])
        if k[0] == 'acknowledgment' and a['physical_trace_hash'] != b['physical_trace_hash']:
            raise ValueError('Different physical schedule for ' + a['run_id'])
