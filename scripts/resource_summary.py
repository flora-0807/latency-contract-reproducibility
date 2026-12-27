"""Compute within-horizon allocation and service, and on-time payload per run."""
import argparse
from pathlib import Path
import numpy as np
from _tables import ROOT, config, export, split_runs, contrasts, check_pair


def measures(rows, sizes):
    def col(field):
        return np.array([float(r[field]) for r in rows])

    # The two time integrals were accumulated at the bottleneck before drain.
    allocated = col('allocated_bytes')
    used = col('served_bytes')
    if not np.isfinite(allocated).all() or (allocated <= 0).any():
        raise ValueError('Invalid allocated bytes')
    if not np.isfinite(used).all() or (used < 0).any():
        raise ValueError('Invalid served bytes')
    if (used > allocated + 1e-5).any():
        raise ValueError('Service exceeds allocated capacity')
    base = (col('base_offered') - col('base_failed')) * sizes['critical_bytes']
    new = (col('added_offered') - col('added_failed')) * sizes.get('event_bytes', sizes['critical_bytes'])
    elastic = col('elastic_delivered_bytes')
    return dict(share_pct=100 * col('resource_share'), allocated_bytes=allocated,
                served_bytes=used, unused_bytes=allocated - used,
                on_time_bytes=base + new + elastic, elastic_bytes=elastic,
                elastic_delivery_pct=100 * elastic / col('elastic_offered_bytes'),
                utilization_pct=100 * used / allocated)


def main(out):
    groups = split_runs()
    settings = config('nominal')['scenarios']
    values = {k: measures(g, settings[k[1]]) for k, g in groups.items()}
    result = []

    def report(k, series, ref=None):
        row = dict(study=k[0], scenario=k[1], condition=k[2], method=k[3],
                   reference_condition=ref[2] if ref else '', reference_method=ref[3] if ref else '',
                   n=len(groups[k]), duration_ms=groups[k][0]['duration_ms'])
        for name, array in series.items():
            row[name] = float(np.mean(array))
        result.append(row)

    for key, val in values.items():
        report(key, val)
    for key, ref in contrasts(groups):
        check_pair(key, ref, groups[key], groups[ref])
        report(key, {f: v - values[ref][f] for f, v in values[key].items()}, ref)
    export(out / 'resource_summary.csv', result)
    print('Resource estimates: {} groups and {} paired differences.'.format(
        len(groups), len(result) - len(groups)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'results')
    main(parser.parse_args().out)
