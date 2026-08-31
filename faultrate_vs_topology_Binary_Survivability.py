import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os
from Configs import SimulationConfig, run_experiment

def sweep_fault_vs_topology():
    topologies = ["mesh", "ring", "chain", "star"]
    failure_probs = np.linspace(0, 0.9, 20)
    trials = 100
    wire_counts = [1, 2, 3, 4]  # Try low, medium, high redundancy

    # Get absolute path to project root
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    RESULTS_DIR = os.path.join(BASE_DIR, "results")
    FIG_DIR = os.path.join(RESULTS_DIR, "figures")
    DATA_DIR = os.path.join(RESULTS_DIR, "data")

    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    for wires in wire_counts:
        results = {top: [] for top in topologies}

        for top in topologies:
            for fail_prob in failure_probs:
                cfg = SimulationConfig(
                    topology=top,
                    rows=4, cols=4, nodes=16,
                    wires_per_link=wires,
                    link_failure_probability=fail_prob,
                    link_failure_mode="fail-on-all",
                )
                metrics, graph = run_experiment(cfg, trials=trials)
                results[top].append(metrics['binary_survival_prob'])

        # Save data
        df = pd.DataFrame(results, index=failure_probs)
        df.index.name = "failure_prob"
        data_path = os.path.join(DATA_DIR, f"faultrate_vs_topology_wires{wires}_Binary_Survival.csv")
        print(f"Saving data to: {data_path}")
        df.to_csv(data_path)

        # Plot
        plt.figure(figsize=(8, 5))
        for top in topologies:
            plt.plot(failure_probs, results[top], marker='o', label=top.capitalize())

        plt.xlabel("Link Failure Probability")
        plt.ylabel("binary_survival_prob")
        plt.title(f"Fault Tolerance vs Failure Probability (wires={wires})")
        plt.legend()
        plt.grid(True)
        plt.tight_layout()

        plot_path = os.path.join(FIG_DIR, f"faultrate_vs_topology_wires{wires}_Binary_Survival.png")
        plt.savefig(plot_path, dpi=300)
        plt.close()

if __name__ == "__main__":
    sweep_fault_vs_topology()
