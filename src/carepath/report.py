"""Markdown tables and figures for the README."""

from __future__ import annotations

from pathlib import Path

from .readers import FAULTS
from .rules import RULES

BLUE, YELLOW, RED, GREEN = "#1f4e9c", "#e8b100", "#c8102e", "#7bc96f"


def markdown(r: dict) -> str:
    L = [
        f"Reference date {r['reference_date']}; {r['patients_csv']} patients in the CSV export "
        f"({r['alive_on_reference']} alive); {r['patients_fhir']} also as FHIR R4 bundles.",
        "",
        "## Care gaps (CSV export)",
        "",
        "| Rule | Applies | Gaps open | Rate |",
        "|---|---|---|---|",
    ]
    for k, v in r["rules"].items():
        rate = f"{v['gap_rate'] * 100:.1f}%" if v["gap_rate"] is not None else "-"
        L.append(f"| {k} | {v['applies']} | {v['gap_open']} | {rate} |")
    fs = r["fault_study"]
    L += [
        "",
        "## Reader faults: errors against the CSV reference",
        "",
        "| Fault | Detected | Errors | False gaps | Missed gaps | Population changes | Rules affected |",
        "|---|---|---|---|---|---|---|",
    ]
    ok = sum(v["false_gap"] + v["missed_gap"] + v["applicability_changed"] for v in fs["correct_reader"].values())
    L.append(f"| none (correct reader) | - | {ok} | 0 | 0 | 0 | - |")
    for f, v in fs["faults"].items():
        b = v["by_rule"]
        L.append(
            f"| {f} | {'yes' if v['detected'] else 'no'} | {v['errors']} | "
            f"{sum(x['false_gap'] for x in b.values())} | {sum(x['missed_gap'] for x in b.values())} | "
            f"{sum(x['applicability_changed'] for x in b.values())} | {', '.join(v['rules_affected']) or '-'} |"
        )
    sa = r["spec_ambiguity"]
    L += [
        "",
        "## Specification ambiguity: gap rate by rule",
        "",
        "| Rule | 365-day window | calendar year to date | reference date 90 days earlier |",
        "|---|---|---|---|",
    ]
    for k in RULES:
        cells = []
        for src in (r["rules"], sa["calendar_year_window"], sa["reference_date_minus_90_days"]):
            g = src[k]["gap_rate"]
            cells.append(f"{g * 100:.1f}% ({src[k]['gap_open']}/{src[k]['applies']})" if g is not None else "-")
        L.append(f"| {k} | " + " | ".join(cells) + " |")
    return "\n".join(L) + "\n"


def figures(r: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    out.mkdir(parents=True, exist_ok=True)
    fs = r["fault_study"]["faults"]

    # 1. Errors per fault, split by kind.
    names = list(FAULTS)
    fg = [sum(x["false_gap"] for x in fs[f]["by_rule"].values()) for f in names]
    mg = [sum(x["missed_gap"] for x in fs[f]["by_rule"].values()) for f in names]
    pc = [sum(x["applicability_changed"] for x in fs[f]["by_rule"].values()) for f in names]
    y = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(7.4, 4.0))
    ax.barh(y, fg, color=RED, label="false gap (called in for nothing)")
    ax.barh(y, mg, left=fg, color=YELLOW, label="missed gap (overdue patient not called)")
    ax.barh(y, pc, left=np.add(fg, mg), color=BLUE, label="wrong population (rule applied or dropped)")
    ax.set_yticks(y, names)
    ax.invert_yaxis()
    ax.set_xlabel("patient-rule errors against the CSV reference (555 patients, 9 rules)")
    for i, tot in enumerate(np.add(np.add(fg, mg), pc)):
        ax.text(
            tot + 2,
            i,
            "not detected" if tot == 0 else str(int(tot)),
            va="center",
            fontsize=8,
            color="#555555" if tot == 0 else "black",
        )
    ax.set_xlim(0, max(np.add(np.add(fg, mg), pc).max(), 1) * 1.12)
    ax.legend(frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "reader_faults.png", dpi=160)
    plt.close(fig)

    # 2. Gap rates under three readings of the specification.
    sa = r["spec_ambiguity"]
    rules = [k for k in RULES if r["rules"][k]["applies"]]
    vals = [
        [(src[k]["gap_rate"] or 0) * 100 for k in rules]
        for src in (r["rules"], sa["calendar_year_window"], sa["reference_date_minus_90_days"])
    ]
    x = np.arange(len(rules))
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, (v, c, lab) in enumerate(
        zip(vals, (BLUE, YELLOW, GREEN), ("365-day window", "calendar year to date", "reference date 90 days earlier"))
    ):
        ax.bar(x + (i - 1) * 0.27, v, width=0.27, color=c, label=lab)
    ax.set_xticks(x, rules, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("gap rate (%)")
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "spec_ambiguity.png", dpi=160)
    plt.close(fig)
