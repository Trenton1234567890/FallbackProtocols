# import numpy as np
# import matplotlib.pyplot as plt
# import pandas as pd
# import os
# from Configs import SimulationConfig, run_experiment


# def sweep_cluster_faults_on_mesh():
#     cluster_sizes = [0, 1, 2, 3]   # Vary cluster size
#     failure_probs = np.linspace(0, 1, 30)  # Failure probabilities from 0 to 1
#     trials = 100
#     wire_counts = [1, 2, 3, 4]
#     protocol_sets = [
#         ["SPI4", "SPI3", "I2C", "UART"],
#         ["SPI4", "SPI3", "I2C"],
#         ["SPI4", "SPI3"],
#         ["SPI4"]
#     ]
#     protocol_labels = ["SPI4+SPI3+I2C+UART", "SPI4+SPI3+I2C", "SPI4+SPI3", "SPI4 only"]

#     BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
#     RESULTS_DIR = os.path.join(BASE_DIR, "results")
#     FIG_DIR = os.path.join(RESULTS_DIR, "figures")
#     DATA_DIR = os.path.join(RESULTS_DIR, "data")

#     os.makedirs(FIG_DIR, exist_ok=True)
#     os.makedirs(DATA_DIR, exist_ok=True)

#     topology = "mesh"
#     rows = cols = 4  # Mesh size

#     for p_idx, protocols in enumerate(protocol_sets):
#         fig, axes = plt.subplots(2, 2, figsize=(14, 10), sharex=True, sharey=True)
#         axes = axes.flatten()

#         # For each cluster size subplot, plot all wire counts as separate curves
#         for cs_idx, cluster_size in enumerate(cluster_sizes):
#             ax = axes[cs_idx]

#             for wires in wire_counts:
#                 results_mean = []
#                 results_std = []

#                 print(f"Starting: protocols={protocol_labels[p_idx]}, wires={wires}, cluster_size={cluster_size}")

#                 for fail_prob in failure_probs:
#                     cfg = SimulationConfig(
#                         topology=topology,
#                         rows=rows,
#                         cols=cols,
#                         wires_per_link=wires,
#                         link_failure_probability=fail_prob,  # 0 to 1 range
#                         link_failure_mode="fail-on-all",
#                         BACKUP_PROTOCOLS=protocols,
#                         fault_mode="clustered",
#                         cluster_size=cluster_size,
#                         cluster_fail_multiplier=1.3  # Extra failure rate on cluster links
#                     )
#                     metrics, graph = run_experiment(cfg, trials=trials)
#                     mean_survival = metrics['binary_survival_prob']
#                     results_mean.append(mean_survival)
#                     results_std.append(np.sqrt(mean_survival * (1 - mean_survival) / trials))

#                 mean = np.array(results_mean)
#                 std = np.array(results_std)
#                 ax.plot(failure_probs, mean, marker='o', label=f"Wires={wires}")
#                 ax.fill_between(failure_probs, mean - std, mean + std, alpha=0.2)

#             ax.set_title(f"Cluster size = {cluster_size}")
#             ax.grid(True)
#             if cs_idx >= 2:
#                 ax.set_xlabel("Link Failure Probability")
#             if cs_idx % 2 == 0:
#                 ax.set_ylabel("Binary Survival Probability")
#             ax.legend()

#         fig.suptitle(f"Cluster Faults vs Link Failure Probability\nProtocols: {protocol_labels[p_idx]}", fontsize=16)
#         plt.tight_layout(rect=[0, 0, 1, 0.96])
#         plot_path = os.path.join(FIG_DIR, f"cluster_faults_protocol_{p_idx}.png")
#         plt.savefig(plot_path, dpi=300)
#         plt.show()


# if __name__ == "__main__":
#     sweep_cluster_faults_on_mesh()

import matplotlib.pyplot as plt
import pandas as pd
import os

# Choose which cluster to plot (0 to 3)
cluster_num = 3
# Define wire counts
wires = [1, 2, 3, 4]
colors = ["#0072bdff", "#d95319ff", "#edb120ff", "#7e2f8eff", "#77ac30ff"]
plt.figure(figsize=(8,6))
plt.xlabel('Link Failure Probability')
plt.ylabel('Binary Survival Probability')
plt.title(f'Survival Probability vs Link Failure in 4x4 Mesh (Fault Cluster Size {cluster_num})')

base_path = r'C:\Users\tje4vpm\Desktop\2026 DATE Fault Tolerance Python\8_20_26 PYfaultTolerance\8_20_26 PYfaultTolerance\2026 DATE Fault Tolerance Python\Python Fault Tolerant DistComp_9_4_25\results\data\cluster_faults_MATLAB'

for w in wires:
    filename = os.path.join(base_path, f'cluster_{cluster_num}_wires_{w}_protocol_0.csv')
    data = pd.read_csv(filename)  # Read CSV with headers automatically
    plt.plot(data['link_failure_probability'], data['mean_survival'], marker='o', linestyle='-', color=colors[w-1], label=f'Wires={w}')

plt.grid(True)
plt.legend()
plt.show()


