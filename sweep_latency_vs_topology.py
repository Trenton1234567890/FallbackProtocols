import numpy as np
import pandas as pd
import os
from Configs import SimulationConfig, run_experiment

def sweep_latency_vs_topology():
    topologies = ["mesh", "ring", "chain", "star", "torus"]
    link_failure_prob = np.linspace(0, 1, 50)  
    wire_counts = np.arange(1, 5)  # 1 to 4 wires
    trials = 100

    # Prepare rows for CSV
    rows = []

    for top in topologies:
        for fail in link_failure_prob:
            for wires in wire_counts:
                cfg = SimulationConfig(
                    topology=top,
                    rows=3, cols=3, nodes=9,
                    wires_per_link=wires,
                    link_failure_probability=fail,
                    link_failure_mode="fail-on-all",
                )
                metrics, _ = run_experiment(cfg, trials=trials)
                
                row = {
                    "topology": top,
                    "link_failure_prob": fail,
                    "wires_per_link": wires,
                    "avg_latency_us": metrics["avg_latency_mean"],
                    "worst_latency_us": metrics["worst_latency_mean"],
                    "tolerance_fraction": metrics["tolerance_fraction_mean"],
                    "binary_survival_prob": metrics["binary_survival_prob"],
                    "lcc_fraction": metrics["lcc_fraction_mean"],
                    "reachability_ratio": metrics["reachability_ratio_mean"]
                }
                rows.append(row)

    df = pd.DataFrame(rows)

    # Path setup
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    RESULTS_DIR = os.path.join(BASE_DIR, "results")
    DATA_DIR = os.path.join(RESULTS_DIR, "data")
    os.makedirs(DATA_DIR, exist_ok=True)

    # Save CSV
    data_path = os.path.join(DATA_DIR, "latency_vs_topology.csv")
    df.to_csv(data_path, index=False)
    print(f"CSV saved to {data_path}")

import pandas as pd
import matplotlib.pyplot as plt
import os

# --- Load CSV ---
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BASE_DIR, "results", "data")
csv_path = os.path.join(DATA_DIR, "latency_vs_topology.csv")
df = pd.read_csv(csv_path)

# Check CSV columns: make sure you have 'topology', 'wires_per_link', 'link_failure_prob', 'avg_latency_mean'
print(df.columns)

topologies = df['topology'].unique()
wire_counts = sorted(df['wires_per_link'].unique())

plt.figure(figsize=(10, 6))

for wires in wire_counts:
    for top in topologies:
        subset = df[(df['topology'] == top) & (df['wires_per_link'] == wires)]
        subset = subset.sort_values("link_failure_prob")

        # Keep only configs where survival probability is "good enough"
        subset = subset[subset["binary_survival_prob"] > 0.9]

        if not subset.empty:
            plt.plot(subset['link_failure_prob'], subset['worst_latency_us'],
                     marker='o', label=f"{top.capitalize()}, wires={wires}")


plt.xlabel("Link Failure Probability")
plt.ylabel("Worst Latency (µs)")
plt.title("Worst Latency vs Topology & Wire Count")
plt.grid(True)
plt.legend()
plt.tight_layout()

# --- Save figure ---
FIG_DIR = os.path.join(BASE_DIR, "results", "figures")
os.makedirs(FIG_DIR, exist_ok=True)
fig_path = os.path.join(FIG_DIR, "worst_latency_vs_topology.png")
plt.savefig(fig_path, dpi=300)
plt.show()
print(f"Figure saved to {fig_path}")



if __name__ == "__main__":
    sweep_latency_vs_topology()
