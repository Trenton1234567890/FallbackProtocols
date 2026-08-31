import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os
from Configs import SimulationConfig, run_experiment
import csv

def sweep_edge_faults_on_mesh():
    edge_fail_multiplier = 1.3   # Fixed multiplier to elevate edge link failure prob
    failure_probs = np.linspace(0, 1, 50)  # Sweep base failure from 0 to 1
    trials = 100
    wire_counts = [1, 2, 3, 4]
    protocol_sets = [
        ["SPI4", "SPI3", "I2C", "UART"],
        ["SPI4", "SPI3", "I2C"],
        ["SPI4", "SPI3"],
        ["SPI4"]
    ]
    protocol_labels = ["SPI4+SPI3+I2C+UART", "SPI4+SPI3+I2C", "SPI4+SPI3", "SPI4 only"]

    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    RESULTS_DIR = os.path.join(BASE_DIR, "results")
    FIG_DIR = os.path.join(RESULTS_DIR, "figures")
    DATA_DIR = os.path.join(RESULTS_DIR, "data")

    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    topology = "mesh"
    rows = cols = 4  # example mesh size

    for p_idx, protocols in enumerate(protocol_sets):
        for w_idx, wires in enumerate(wire_counts):
            results_mean = []
            results_std = []

            print(f"Protocols={protocol_labels[p_idx]}, Wires={wires}, Edge Fail Multiplier={edge_fail_multiplier}")

            for fail_prob in failure_probs:
                cfg = SimulationConfig(
                    topology=topology,
                    rows=rows,
                    cols=cols,
                    wires_per_link=wires,
                    link_failure_probability=fail_prob,
                    link_failure_mode="fail-on-all",
                    BACKUP_PROTOCOLS=protocols,
                    fault_mode="edges",
                    edge_fail_multiplier=edge_fail_multiplier  # fixed multiplier here
                )
                metrics, graph = run_experiment(cfg, trials=trials)
                mean_survival = metrics['binary_survival_prob']
                results_mean.append(mean_survival)
                results_std.append(np.sqrt(mean_survival * (1 - mean_survival) / trials))

            # Save CSV per protocol set and wire count
            csv_path = os.path.join(DATA_DIR, f"edge_faults_{protocol_labels[p_idx]}_wires_{wires}.csv")
            with open(csv_path, mode='w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["link_failure_probability", "mean_survival", "confidence_std"])
                for fp, mean_val, std_val in zip(failure_probs, results_mean, results_std):
                    writer.writerow([fp, mean_val, std_val])
            print(f"CSV saved to {csv_path}")

            # Plotting as before
            fig, ax = plt.subplots(figsize=(7, 5))
            mean = np.array(results_mean)
            std = np.array(results_std)
            ax.plot(failure_probs, mean, marker='o', label=protocol_labels[p_idx])
            ax.fill_between(failure_probs, mean - std, mean + std, alpha=0.2)
            ax.set_title(f"Protocols={protocol_labels[p_idx]}, Wires per link={wires}")
            ax.set_xlabel("Link Failure Probability")
            ax.set_ylabel("Binary Survival Probability")
            ax.grid(True)
            ax.legend()
            plt.tight_layout()
            plot_path = os.path.join(FIG_DIR, f"edge_faults_{protocol_labels[p_idx]}_wires_{wires}.png")
            plt.savefig(plot_path, dpi=300)
            plt.show()
            print(f"Figure saved to {plot_path}")

if __name__ == "__main__":
    sweep_edge_faults_on_mesh()