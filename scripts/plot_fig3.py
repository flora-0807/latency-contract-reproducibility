"""Recompute Figure 3 and its paired contrasts from complete run records."""
import json
import argparse
import csv
from pathlib import Path

import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
SCENES = ('periodic_control', 'xr_frame', 'event_sensing')
POLICIES = {'a': ('compiler', 'unsafe_reactive'),
            'b': ('ack_gated_activation', 'timer_based_activation_p95')}
ROOT = HERE.parent
with (ROOT / 'configs' / 'statistics.json').open(encoding='utf-8') as f:
    config = json.load(f)['fig3']
NBOOT, BOOTSEED = config['replicates'], config['seed']
TRIALS = {'a': (15001, 12000), 'b': (17501, 4200)}

def read_rows(file):
    with file.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def write_rows(file, fields, rows):
    with file.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def calculate(rows, out):
    """Use equal weights for whole runs. Never resample packets independently."""
    if len(rows) != 4800:
        raise ValueError("Expected two matched panels, each with 2,400 observations")
    matches = {}
    for r in rows:
        key = (r['panel'], r['scenario'], r['seed'])
        paired = (r['trace_hash'], r['delay_ms'], r['startup_offered'], r['offered_new'])
        if matches.setdefault(key, paired) != paired:
            raise ValueError(f"Unmatched input at {key}")
    ids = np.random.default_rng(BOOTSEED).integers(0, 400, size=(NBOOT, 400))
    def stats(x):
        lo, hi = np.quantile(x[ids].mean(axis=1), [.025, .975])
        return (x.mean(), lo, hi)
    vals, results, diffs = {}, [], []
    for panel, methods in POLICIES.items():
        first, ms = TRIALS[panel]
        for i, scene in enumerate(SCENES):
            rates = {}
            for j, method in enumerate(methods):
                rr = sorted((r for r in rows if r['panel'] == panel and
                             r['scenario'] == scene and r['method'] == method),
                            key=lambda r: int(r['seed']))
                assert [int(r['seed']) for r in rr] == list(range(first, first+400))
                assert {int(r['duration_ms']) for r in rr} == {ms}
                def col(k):
                    return np.array([int(r[k]) for r in rr])
                rates[j] = 100 * (col('startup_failed') / col('startup_offered') if panel == 'a'
                                  else col('blocked_new') / col('offered_new'))
                vals[panel, j, i] = stats(rates[j])
                results.append([panel, scene, method, len(rr), *vals[panel, j, i]])
            # The contrast is a difference of matched run-level rates.
            # A positive value means that the first method has a lower rate.
            diffs.append([panel, scene, methods[1], methods[0], 400,
                          *stats(rates[1] - rates[0])])
    fields = ['panel', 'scenario', 'method', 'n', 'mean_pct', 'low_pct', 'high_pct']
    write_rows(out/'fig3_summary.csv', fields, [dict(zip(fields, v)) for v in results])
    fields = ['panel', 'scenario', 'minuend', 'subtrahend', 'n_pairs',
              'reduction_pp', 'low_pp', 'high_pp']
    write_rows(out/'fig3_paired.csv', fields, [dict(zip(fields, v)) for v in diffs])
    return vals

def make_plot(stats, out):
    available = {font.name for font in fontManager.ttflist}
    font = next(f for f in ('Arial', 'Liberation Sans', 'DejaVu Sans') if f in available)
    mpl.rcParams.update({
        'font.family': font, 'font.size': 8.4, 'axes.labelsize': 9.2,
        'axes.linewidth': .65, 'xtick.labelsize': 8.4, 'ytick.labelsize': 8.2,
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.fonttype': 'none',
        'svg.hashsalt': 'Fig3-network-0001', 'axes.axisbelow': True,
        'hatch.linewidth': .4, 'savefig.facecolor': 'white',
    })
    W, H = 516, 188  # PDF points at nominal two-column size
    fig = plt.figure(figsize=(W/72,H/72), facecolor='white')
    def axes(x,y,w,h):
        return fig.add_axes([x/W,y/H,w/W,h/H])
    fig.add_artist(Rectangle((.65/W,.65/H), 1-1.3/W, 1-1.3/H,
                             transform=fig.transFigure, fill=False,
                             edgecolor='#161616', linewidth=.6))
    colors = ('#257FB5', '#F5A34C')
    ink = '#181818'
    alabs = (('Contract-driven control','Reactive control'),
             ('ACK gating','Fixed 90-ms timer'))
    ylabels = ('Startup deadline-violation rate (%)', 'Activation-blocked rate (%)')
    labels = ('Periodic control', 'XR frames', 'Event sensing')
    def format_value(triple):
        mean = triple[0]
        if mean < .01:  # Show the nonzero rare XR result without rounding to zero.
            return f'{mean:.5f}'
        return f'{mean:.3f}' if mean < 1 else f'{mean:.2f}'

    def draw_bar(ax, x, triple, color, width=.31, label=None, num=None, size=8.0, offset=2):
        mean, low, hi = triple
        rect = ax.bar(x, mean, width=width, color=color, linewidth=.52,
                      edgecolor=ink, zorder=2, label=label)
        if hi-low > 1.e-10:
            ax.errorbar(x, mean, yerr=[[mean-low],[hi-mean]], fmt='none',
                        color=ink, elinewidth=.70, capthick=.70,
                        capsize=2.4, zorder=4, clip_on=False)
        if num is not None:
            assert abs(float(num) - mean) <= .5*10**(-len(num.split('.')[1]))+1e-12
            ax.annotate(num,(x,hi),xytext=(0,offset),textcoords='offset points',
                        color=ink,fontsize=size,ha='center',va='bottom',zorder=5)
        return rect

    for k, panel in enumerate(('a','b')):
        xleft, width = (38,214) if k == 0 else (289,218)
        ax = axes(xleft,34,width,145)
        ax.set_xlim(-.53,2.53)
        ax.set_xticks([0,1,2])
        ax.set_xticklabels(labels)
        ax.set_ylabel(ylabels[k], labelpad=4)
        ax.set_ylim(0, (80,12)[k])
        ax.set_yticks(range(0,(81,13)[k],(20,3)[k]))
        ax.tick_params(direction='out',width=.58,length=2.75,pad=2.6)
        ax.grid(axis='y', linestyle='--', dashes=(3,2), linewidth=.44, color='#C4C9CD')
        for j in (0,1):
            for i in (0,1,2):
                draw_bar(ax, i+(j-.5)*.34, stats[panel,j,i], colors[j],
                         label=alabs[k][j] if i == 0 else None,
                         num=format_value(stats[panel,j,i]) if k or j else None,offset=2.4)
        leg = ax.legend(loc='upper left', bbox_to_anchor=(.02,.977), ncol=1,
                        frameon=True, fancybox=False, framealpha=1, edgecolor='#B0B0B0',
                        borderaxespad=0, borderpad=.36, labelspacing=.32, handlelength=1.4, 
                        handleheight=.85, handletextpad=.5, fontsize=8.2)
        leg.get_frame().set_linewidth(.45)
        fig.text((xleft+width*.5)/W,11.2/H,'('+panel+')',size=10.0,ha='center',va='center')
        if k == 0:
            # A linear inset keeps zero in view, including the lower XR endpoint.
            fig.add_artist(Rectangle(((xleft+6)/W,(34+28)/H), 138/W,88/H,
                                     facecolor='white', edgecolor='none',
                                     transform=fig.transFigure, zorder=2))
            zoom = axes(xleft+24,34+40,114,65)
            zoom.set_zorder(3)
            zoom.set_title('Contract-driven control (%)', pad=3., fontsize=7.9)
            zoom.set_xlim(-.51,2.51)
            zoom.set_ylim(0,1.20)
            zoom.set_yticks([0,.5,1])
            zoom.set_yticklabels(['0','0.5','1'])
            zoom.set_xticks([0,1,2])
            zoom.set_xticklabels(['Periodic','XR','Sensing'])
            zoom.tick_params(axis='both', direction='out', labelsize=7.7, pad=2,
                             length=2.,width=.55)
            zoom.axhline(1, ls='--', dashes=(4,2), lw=.8, color='#9A3829')
            zoom.text(1.,1.095,'1% target',ha='center',va='center',fontsize=7.45,
                      color='#8A2D20')
            for i in (0,1,2):
                draw_bar(zoom,i,stats[panel,0,i],colors[0],.48,
                         num=format_value(stats[panel,0,i]),size=7.9,offset=2.2)
            for spine in zoom.spines.values():
                spine.set_linewidth(.55)
    fig.savefig(out / 'Fig3.pdf', dpi=360, metadata={'CreationDate': None, 'ModDate': None})
    plt.close(fig)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=ROOT / 'results')
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = read_rows(ROOT / 'data' / 'fig3' / 'runs.csv')
    make_plot(calculate(data, args.out), args.out)
    print('Wrote Fig3.pdf, fig3_summary.csv and fig3_paired.csv')
