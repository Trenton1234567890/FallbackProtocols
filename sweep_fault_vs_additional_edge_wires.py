# import numpy as np
# import matplotlib.pyplot as plt
# import pandas as pd
# import os
# from Configs import SimulationConfig, run_experiment
# from tqdm import tqdm

# """
# This test explores the effect of having additional wires supporting the outer shell of the mesh network and seeing if fault tolerance is improved, even if the core of the mesh is not as robust

# Sweeps across:
#     - Link redundancy (1–4 wires per link)
#     - Uniform link failure probability (0.0–0.9, 50 points)
#     - Additional Wires added to edge nodes

# Held Constant:
# protocol backups: ALL
# topology: Mesh

# Method:
#     - Build homogeneous networks per config
#     - Inject random link failures (Monte Carlo, 100 trials)
#     - Measure binary survival probability (bidirectional strong connectivity)
#     - Save per-case results (CSV + plot)

# Outputs:
#     - CSV: survival probability per failure probability
#     - PNG: survival curves with std shading

# Notes:
#     - Currently models independent/uniform link failures only.
#     - Extension: clustered fault modes, node failures, or performance metrics.

# Author: [Trenton Elliott]
# Date: 2025-08-14
# """

# from tqdm import tqdm
# import numpy as np
# import matplotlib.pyplot as plt
# import os
# from Configs import SimulationConfig, run_experiment


# def sweep_fault_vs_wires_and_edge_increase_on_mesh():
#     topology = "mesh"
#     failure_probs = np.linspace(0, 1, 30)   # full sweep
#     trials = 100
#     wire_counts = [1, 2, 3, 4]
#     edge_wire_increments = [0, 1, 2, 3]
#     backup_protocols = ["SPI4", "SPI3", "I2C", "UART"]

#     BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
#     RESULTS_DIR = os.path.join(BASE_DIR, "results")
#     FIG_DIR = os.path.join(RESULTS_DIR, "figures")
#     DATA_DIR = os.path.join(RESULTS_DIR, "data")

#     os.makedirs(FIG_DIR, exist_ok=True)
#     os.makedirs(DATA_DIR, exist_ok=True)

#     csv_rows = []

#     for wires in tqdm(wire_counts, desc="Baseline wires"):
#         for edge_inc in tqdm(edge_wire_increments, desc="Edge wire increments", leave=False):
#             results_mean = []
#             for fail_prob in tqdm(failure_probs, desc="Failure probs", leave=False):
#                 cfg = SimulationConfig(
#                     topology=topology,
#                     rows=4,
#                     cols=4,
#                     wires_per_link=wires,
#                     EDGE_WIRE_INCREASE=edge_inc,
#                     link_failure_probability=fail_prob,
#                     link_failure_mode="fail-on-all",
#                     BACKUP_PROTOCOLS=backup_protocols
#                 )
#                 metrics, _ = run_experiment(cfg, trials=trials)
#                 results_mean.append(metrics["binary_survival_prob"])

#                 # Append a row for CSV (long-form data, easy to slice later)
#                 csv_rows.append({
#                     "fail_prob": fail_prob,
#                     "wires_per_link": wires,
#                     "edge_increment": edge_inc,
#                     "survival_prob": metrics["binary_survival_prob"]
#                 })

#     # ---- Save CSV ----
#     df = pd.DataFrame(csv_rows)
#     csv_path = os.path.join(DATA_DIR, f"edge_increment_fullsweep.csv")
#     df.to_csv(csv_path, index=False)
#     print(f"Saved full sweep results to {csv_path}")

#     # ---- Quick visualization example (optional) ----
#     # Example: plot survival curves for each edge increment (baseline wires = 2)
#     example_wires = 2
#     subset = df[df["wires_per_link"] == example_wires]

#     plt.figure(figsize=(8, 6))
#     for edge_inc in edge_wire_increments:
#         sub2 = subset[subset["edge_increment"] == edge_inc]
#         plt.plot(sub2["fail_prob"], sub2["survival_prob"], marker='o', label=f"Edge +{edge_inc}")
#     plt.title(f"Survival vs Failure Probability\nBaseline {example_wires} wires/link")
#     plt.xlabel("Failure Probability")
#     plt.ylabel("Survival Probability")
#     plt.legend()
#     plt.grid(True)
#     plt.tight_layout()
#     save_path = os.path.join(FIG_DIR, f"example_survival_wires{example_wires}.png")
#     plt.savefig(save_path, dpi=300)
#     plt.close()

# if __name__ == "__main__":
#     sweep_fault_vs_wires_and_edge_increase_on_mesh()

import pandas as pd
import matplotlib.pyplot as plt
import os

# --- Load CSV ---
csv_path = "C:/Users/tje4vpm/Desktop/2026 DATE Fault Tolerance Python/8_20_26 PYfaultTolerance/8_20_26 PYfaultTolerance/2026 DATE Fault Tolerance Python/Python Fault Tolerant DistComp_9_4_25/results/data/edge_increment_fullsweep.csv"
df = pd.read_csv(csv_path)
colors = ["#0072bdff", "#d95319ff", "#edb120ff", "#7e2f8eff", "#77ac30ff"]
# --- Filter for 2 wires per link ---
df_subset = df[df["wires_per_link"] == 2]

# --- Plot survival curves for each edge increment ---
fig, ax = plt.subplots(figsize=(8, 6))

for edge_inc, subdf in df_subset.groupby("edge_increment"):
    subdf_sorted = subdf.sort_values("fail_prob")
    ax.plot(
        subdf_sorted["fail_prob"],
        subdf_sorted["survival_prob"],
        marker="o",
        label=f"Edge increment = {edge_inc}",
        color = colors[edge_inc % len(colors)]  # cycle through if more columns than colors
    )

ax.set_title("Mesh Network (2 wires/link, varying edge increments)")
ax.set_xlabel("Link Failure Probability")
ax.set_ylabel("Binary Survival Probability")
ax.set_ylim(-0.05, 1.05)
ax.grid(True)
ax.legend(title="Edge increment")

# --- Save as SVG/PNG ---
plot_path = csv_path.replace(".csv", "_wires2_plot.svg")
plt.savefig(plot_path, format="svg")
plt.show()