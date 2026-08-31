import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os
from Configs import SimulationConfig, run_experiment

def sweep_power_vs_wires():
    redundancy_levels = [1, 2, 3, 4]  # wires per link (including baseline)
    trials = 100

    power_consumptions = []
    survival_probs = []

    for wires in redundancy_levels:
        cfg = SimulationConfig(
            topology="mesh",
            nodes=9,
            rows=3, cols=3,
            wires_per_link=wires,
            link_failure_probability=0.4,
            link_failure_mode="fail-on-all",
            power_budget=1e9,  # effectively no cap
            power_per_node_mw=0.5,
            power_per_wire_mw=0.7
        )
        metrics = run_experiment(cfg, trials=trials)

        power_consumptions.append(metrics.get('power_mean', np.nan))
        survival_probs.append(metrics['binary_survival_prob'])

        print(f"Wires per link: {wires}, Power consumption: {metrics.get('power_mean', 'NA')}, "
              f"Survival Probability: {metrics['binary_survival_prob']:.3f}")

    # Convert results to DataFrame for saving
    df = pd.DataFrame({
        "Wires per Link": redundancy_levels,
        "Power Consumption (mW)": power_consumptions,
        "Binary Survival Probability": survival_probs
    })

    # --- Path setup ---
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    RESULTS_DIR = os.path.join(BASE_DIR, "results")
    FIG_DIR = os.path.join(RESULTS_DIR, "figures")
    DATA_DIR = os.path.join(RESULTS_DIR, "data")
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    # Save CSV
    data_path = os.path.join(DATA_DIR, "power_vs_wires.csv")
    df.to_csv(data_path, index=False)
    print(f"Data saved to: {data_path}")

    # --- Plotting ---
    fig, ax1 = plt.subplots(figsize=(8, 5))

    # Power on left axis
    color = 'tab:blue'
    ax1.set_xlabel("Wires per Link (Redundancy)")
    ax1.set_ylabel("Power Consumption (mW)", color=color)
    ax1.plot(redundancy_levels, power_consumptions, 'o-', color=color, label="Power Consumption")
    ax1.tick_params(axis='y', labelcolor=color)

    # Survival probability on right axis
    ax2 = ax1.twinx()
    color = 'tab:orange'
    ax2.set_ylabel("Binary Survival Probability", color=color)
    ax2.plot(redundancy_levels, survival_probs, 's--', color=color, label="Survival Probability")
    ax2.tick_params(axis='y', labelcolor=color)

    plt.title("Effect of Redundancy on Power vs Binary Survival Probability")
    fig.tight_layout()

    # Save figure
    plot_path = os.path.join(FIG_DIR, "power_vs_wires.png")
    plt.savefig(plot_path, dpi=300)
    print(f"Figure saved to: {plot_path}")

    plt.show()


if __name__ == "__main__":
    sweep_power_vs_wires()
