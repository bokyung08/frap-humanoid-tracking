"""Plot the published aggregate table; no model, motion or simulator inputs."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=root / 'assets/results_regenerated.png')
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError('Preserve existing figures; choose a new --out')
    with (root / 'results/retained34_summary.csv').open(encoding='utf-8', newline='') as stream:
        rows = {(row['metric'], row['method']): row for row in csv.DictReader(stream)}
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.spines.left': False, 'axes.edgecolor': '#bbbbbb',
                         'axes.titleweight': 'bold', 'savefig.facecolor': 'white'})
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.3), constrained_layout=True)
    panels = [('anchor_cm', 'World torso position', 'cm / lower is better'),
              ('E_mpbpe_mm', 'Pelvis-relative body', 'mm / lower is better'),
              ('success_percent', 'Full-clip completion', '% / higher is better')]
    for ax, (metric, title, unit) in zip(axes, panels):
        means = [float(rows[metric, method]['mean']) for method in ('Baseline', 'FRAP')]
        stds = [float(rows[metric, method]['sample_sd']) for method in ('Baseline', 'FRAP')]
        ax.bar(['Baseline', 'FRAP'], means, yerr=stds, color=['#d55e00', '#0072b2'],
               width=.56, capsize=4, error_kw={'elinewidth': 1})
        ax.set_title(title, fontsize=12, pad=16)
        ax.set_ylabel(unit)
        ax.set_axisbelow(True)
        ax.yaxis.grid(True, color='#eeeeee')
        ax.tick_params(axis='both', length=0)
        ax.set_ylim(0, max(m + s for m, s in zip(means, stds)) * 1.28)
        for index, (mean, sd) in enumerate(zip(means, stds)):
            ax.text(index, mean + sd + ax.get_ylim()[1] * .035, f'{mean:.2f}', ha='center')
    fig.suptitle('FRAP | 34 development clips, 3 training seeds', fontsize=16, fontweight='bold')
    fig.supxlabel('Mean and sample SD across training-seed means; 16 evaluations per clip.', fontsize=10)
    fig.savefig(args.out, dpi=180)
    plt.close(fig)
    print(args.out)


if __name__ == '__main__':
    main()
