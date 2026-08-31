# """
# sweep_fault_vs_topology_protocols.py
# ========================
# Systematic simulation of wireline fault tolerance.

# Sweeps across:
#     - Topology: mesh, ring, chain, star, torus
#     - Link redundancy (1–4 wires per link)
#     - Protocol fallback sets (from SPI4-only to SPI4+SPI3+I2C+UART)
#     - Uniform link failure probability (0.0–0.9, 50 points)

# Outputs:
#     - CSV: one per (protocol set, wire count) with 5 columns (topologies)
#     - PNG: one per (protocol set, wire count) with 5 survival curves

# Author: [Trenton Elliott]
# Date: 2025-09-10
# """

# import numpy as np
# import matplotlib.pyplot as plt
# import pandas as pd
# import os
# from Configs import SimulationConfig, run_experiment

# def sweep_fault_vs_topology_protocols():
#     topologies = ["torus", "mesh", "ring", "chain", "star"]
#     failure_probs = np.linspace(0, 1, 50)  # 50 points from 0 to 1
#     trials = 100
#     wire_counts = [1, 2, 3, 4]  # redundancy levels
#     protocol_sets = [
#         #["SPI4"],
#         #["SPI4", "SPI3"],
#         #["SPI4", "SPI3", "I2C"],
#         ["SPI4", "SPI3", "I2C", "UART"]
#     ]
#     protocol_labels = ["SPI4+SPI3+I2C+UART"]#["SPI4", "SPI4+SPI3", "SPI4+SPI3+I2C", "SPI4+SPI3+I2C+UART"]

#     # Get absolute path to project root
#     BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
#     RESULTS_DIR = os.path.join(BASE_DIR, "results")
#     FIG_DIR = os.path.join(RESULTS_DIR, "figures")
#     DATA_DIR = os.path.join(RESULTS_DIR, "data")

#     os.makedirs(FIG_DIR, exist_ok=True)
#     os.makedirs(DATA_DIR, exist_ok=True)

#     # Loop over protocol sets
#     for p_idx, protocols in enumerate(protocol_sets):
#         proto_label = protocol_labels[p_idx]

#         for wires in wire_counts:
#             results_mean = {top: [] for top in topologies}
#             results_std = {top: [] for top in topologies}

#             for top in topologies:
#                 for fail_prob in failure_probs:
#                     cfg = SimulationConfig(
#                         topology=top,
#                         rows=4, cols=4, nodes=16,
#                         wires_per_link=wires,
#                         link_failure_probability=fail_prob,
#                         link_failure_mode="fail-on-all",
#                         BACKUP_PROTOCOLS=protocols
#                     )
#                     metrics, graph = run_experiment(cfg, trials=trials)
#                     results_mean[top].append(metrics['binary_survival_prob'])
#                     results_std[top].append(np.sqrt(metrics['binary_survival_prob'] *
#                                                     (1 - metrics['binary_survival_prob']) / trials))

#             # --- Save CSV ---
#             df_mean = pd.DataFrame(results_mean, index=failure_probs)
#             df_mean.index.name = "failure_prob"
#             csv_path = os.path.join(
#                 DATA_DIR,
#                 f"faultrate_{proto_label}_wires{wires}_Binary_Survival_4x4.csv"
#             )
#             print(f"Saving data to: {csv_path}")
#             df_mean.to_csv(csv_path)

#             # --- Plot with shaded std ---
#             fig, ax = plt.subplots(figsize=(8, 6))
#             for top in topologies:
#                 mean = np.array(results_mean[top])
#                 std = np.array(results_std[top])
#                 ax.plot(failure_probs, mean, marker='o', label=top.capitalize())
#                 ax.fill_between(failure_probs, mean - std, mean + std, alpha=0.2)

#             ax.set_title(f"Protocols={proto_label}, Wires={wires}")
#             ax.grid(True)
#             ax.legend()
#             ax.set_xlabel("Link Failure Probability")
#             ax.set_ylabel("Binary Survival Probability")

#             plot_path = os.path.join(
#                 FIG_DIR,
#                 f"faultrate_{proto_label}_wires{wires}_Binary_Survival_4x4.png"
#             )
#             plt.savefig(plot_path, dpi=300)
#             plt.close(fig)

# if __name__ == "__main__":
#     sweep_fault_vs_topology_protocols()


import pandas as pd
import matplotlib.pyplot as plt
import os

# Example input
csv_path = "C:/Users/tje4vpm/Desktop/2026 DATE Fault Tolerance Python/8_20_26 PYfaultTolerance/8_20_26 PYfaultTolerance/2026 DATE Fault Tolerance Python/Python Fault Tolerant DistComp_9_4_25/results/data/faultrate_SPI4+SPI3+I2C+UART_wires4_Binary_Survival_4x4.csv"
svg_path = csv_path.replace(".csv", ".svg")

df = pd.read_csv(csv_path, index_col="failure_prob")

# Pick a color cycle (can be any Matplotlib named colors or hex codes)
colors = ["#0072bdff", "#d95319ff", "#edb120ff", "#7e2f8eff", "#77ac30ff"]

fig, ax = plt.subplots(figsize=(8, 6))

for i, col in enumerate(df.columns):
    mean = df[col].values
    color = colors[i % len(colors)]  # cycle through if more columns than colors
    ax.plot(df.index, mean, marker='o', label=col.capitalize(), color=color)

ax.set_title("Protocols=SPI4+SPI3+I2C+UART, Wires=4")
ax.grid(True)
ax.legend()
ax.set_xlabel("Link Failure Probability")
ax.set_ylabel("Binary Survival Probability")

plt.savefig(svg_path, format="svg")
plt.close(fig)
