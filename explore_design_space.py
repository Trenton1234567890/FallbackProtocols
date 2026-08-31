import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os
from Configs import SimulationConfig, run_experiment, compute_area_estimate

# Constants for normalization and area/latency estimation
POWER_MAX = 40.0     # mW, max expected power budget
AREA_MAX = 100.0     # mm², max expected network area
LATENCY_MAX = 100.0  # ms, upper bound latency (converted from µs)
# Scaling factors: tune these to emphasize robustness vs cost
robustness_scale_factor = 2
power_scale_factor = 1.5
area_scale_factor = 1
latency_scale_factor = 1

def compute_fom(metrics, cfg):
    """
    Compute composite Figure-of-Merit (FoM):
        FoM ∝ Robustness^a / (Power^b * Area^c * Latency^d)
    """
    R = metrics.get('binary_survival_prob', 0.0)
    P = metrics.get('power_mean', POWER_MAX)
    P_norm = P / POWER_MAX

    A = compute_area_estimate(cfg)
    A_norm = A / AREA_MAX

    # Convert worst latency from µs → ms before normalization
    L = metrics.get('worst_latency_mean', 0.0)
    L_norm = L / LATENCY_MAX

    # Avoid divide-by-zero
    P_norm = max(P_norm, 1e-6)
    A_norm = max(A_norm, 1e-6)
    L_norm = max(L_norm, 1e-6)

    FoM = (R ** robustness_scale_factor) / (
        (P_norm ** power_scale_factor) *
        (A_norm ** area_scale_factor) *
        (L_norm ** latency_scale_factor)
    )

    if R < 0.7:
        return 0, R, P, A, L  # if system reliability has less than a 70% chance of remaining fully functional, its not a very valuable design
    if P > POWER_MAX:
        return 0, R, P, A, L  # if system consumes power over budget, its not a valuable design
    return FoM, R, P, A, L


def sweep_design_space():
    # Sweeping knobs - coarse grid for demo
    topologies = ["mesh", "star", "ring", "chain"]
    redundancy_levels = [1, 2, 3, 4]       # wires per link
    node_counts = [36]              # 3x3, 4x4, 5x5, ... meshes or just X nodes
    fault_rates = [0.0, 0.1, 0.2, 0.3]     # link failure probabilities

    trials = 10
    records = []  # store results for CSV and plotting

    for topology in topologies:
        for nodes in node_counts:
            rows = cols = int(np.sqrt(nodes))  # still assuming square for mesh/torus
            for wires in redundancy_levels:
                for fault_rate in fault_rates:
                    cfg = SimulationConfig(
                        topology=topology,
                        nodes=nodes,
                        rows=rows,
                        cols=cols,
                        wires_per_link=wires,
                        link_failure_probability=fault_rate,
                        link_failure_mode="fail-on-all",
                        power_budget=POWER_MAX,
                        power_per_node_mw=0.1,
                        power_per_wire_mw=0.3
                    )
                    metrics = run_experiment(cfg, trials=trials)

                    FoM, R, P, A, L = compute_fom(metrics, cfg)

                    record = {
                        "topology": topology,
                        "nodes": nodes,
                        "wires_per_link": wires,
                        "power_budget": POWER_MAX,
                        "link_failure_prob": fault_rate,
                        "survival_prob": R,
                        "power_mean": P,
                        "area_estimate": A,
                        "worst_latency_mean_us": metrics["worst_latency_mean"],
                        "latency_estimate_ms": L,
                        "FoM": FoM
                    }
                    records.append(record)
                    print(f"Topology: {topology}, Nodes: {nodes}, Wires: {wires}, "
                        f"PowerBudget: {POWER_MAX} mW, FaultRate: {fault_rate}, "
                        f"Survival: {R:.3f}, Power: {P:.2f} mW, Area: {A:.2f} mm^2, "
                        f"Latency: {L:.6f} ms, FoM: {FoM:.3f}")

    # Save results CSV
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    RESULTS_DIR = os.path.join(BASE_DIR, "results")
    DATA_DIR = os.path.join(RESULTS_DIR, "data")
    os.makedirs(DATA_DIR, exist_ok=True)
    csv_path = os.path.join(DATA_DIR, "design_space_sweep.csv")
    pd.DataFrame(records).to_csv(csv_path, index=False)
    print(f"Results saved to {csv_path}")

    # Plotting FoM vs major knobs with color for fault_rate
    plt.figure(figsize=(10, 6))
    for fault_rate in fault_rates:
        subset = [r for r in records if r["link_failure_prob"] == fault_rate]
        plt.scatter(
            [r["wires_per_link"] for r in subset],
            [r["FoM"] for r in subset],
            label=f"Fault Rate {fault_rate}",
            alpha=0.7
        )
    plt.xlabel("Wires per Link (Redundancy)")
    plt.ylabel("Composite FoM (higher is better)")
    plt.title("Design Space FoM vs Redundancy by Fault Rate")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()


def plot_fom_vs_fault_rate(records):
    plt.figure(figsize=(10, 6))

    # Unique wires_per_link values for colors and styles
    wires_levels = sorted(set(r["wires_per_link"] for r in records))
    colors = plt.cm.viridis(np.linspace(0, 1, len(wires_levels)))
    markers = ['o', 's', '^', 'D', 'P', '*']

    for i, wires in enumerate(wires_levels):
        subset = [r for r in records if r["wires_per_link"] == wires]
        fault_rates = [r["link_failure_prob"] for r in subset]
        FoMs = [r["FoM"] for r in subset]

        # Example: dashed line if wires is odd, solid if even
        linestyle = '--' if wires % 2 else '-'

        # Plot with color, marker, and linestyle
        plt.plot(fault_rates, FoMs,
                 label=f"Wires per Link: {wires}",
                 color=colors[i],
                 marker=markers[i % len(markers)],
                 linestyle=linestyle,
                 linewidth=2,
                 markersize=7,
                 markeredgewidth=1.5,
                 markeredgecolor='black'
                )

        # Annotate max FoM point
        max_idx = np.argmax(FoMs)
        plt.annotate(
            f"Max FoM: {FoMs[max_idx]:.2f}",
            (fault_rates[max_idx], FoMs[max_idx]),
            textcoords="offset points",
            xytext=(5,10),
            ha='left',
            fontsize=9,
            color=colors[i]
        )

    plt.xlabel("Link Failure Probability (Fault Rate)")
    plt.ylabel("Composite FoM (higher is better)")
    plt.title("Effect of Fault Rate and Wire Count on Design Space FoM")
    plt.legend(title="Redundancy (Wires per Link)", loc='best')
    plt.grid(True)
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    sweep_design_space()
