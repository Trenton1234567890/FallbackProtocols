import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os

from Configs import SimulationConfig, compute_area_estimate, get_total_nodes, run_experiment

def sweep_power_area_reliability():
    topologies = ["torus", "mesh", "ring", "chain", "star"]
    wire_counts = [1, 2, 3, 4]
    node_sizes = [16, 25, 36]   # keep a few to keep the plot readable
    failure_probs = np.linspace(0, 0.5, 10)  # sweep failure probability range

    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    RESULTS_DIR = os.path.join(BASE_DIR, "results")
    FIG_DIR = os.path.join(RESULTS_DIR, "figures")
    DATA_DIR = os.path.join(RESULTS_DIR, "data")

    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    results = []

    for wires in wire_counts:
        for n in node_sizes:
            for top in topologies:
                for fail_prob in failure_probs:

                    # build config
                    if top in ["mesh", "torus"]:
                        rows = cols = int(np.sqrt(n))
                        cfg = SimulationConfig(
                            topology=top, rows=rows, cols=cols, nodes=n,
                            wires_per_link=wires,
                            link_failure_probability=fail_prob,
                            link_failure_mode="fail-on-all",
                        )
                    else:
                        cfg = SimulationConfig(
                            topology=top, nodes=n, rows=0, cols=0,
                            wires_per_link=wires,
                            link_failure_probability=fail_prob,
                            link_failure_mode="fail-on-all",
                        )

                    # run experiment once per config
                    exp, _ = run_experiment(cfg, trials=50)

                    # collect mean power, area, and reliability
                    area = compute_area_estimate(cfg)
                    power = exp["power_mean"]
                    reliability = np.mean(exp["binary_survival_prob"])  # mean across trials

                    results.append({
                        "topology": top,
                        "wires_per_link": wires,
                        "nodes": n,
                        "fail_prob": fail_prob,
                        "area": area,
                        "power": power,
                        "reliability": reliability
                    })

    # save results
    df = pd.DataFrame(results)
    df_path = os.path.join(DATA_DIR, "pareto_power_area_reliability.csv")
    df.to_csv(df_path, index=False)
    print(f"Saved Pareto data to {df_path}")

    # scatter plot: Area vs Power, color = reliability
    plt.figure(figsize=(8,6))
    sc = plt.scatter(df["area"], df["power"],
                     c=df["reliability"], cmap="viridis", s=60, alpha=0.8)

    plt.xlabel("Area (a.u.)")
    plt.ylabel("Power (a.u.)")
    plt.title("Power vs Area Tradeoff (color = Reliability)")
    plt.colorbar(sc, label="Reliability (0–1)")

    # optional: annotate each point by topology & wires
    for _, row in df.iterrows():
        plt.text(row["area"]*1.01, row["power"]*1.01,
                 f'{row["topology"][0].upper()}{row["wires_per_link"]}',
                 fontsize=6)

    plot_path = os.path.join(FIG_DIR, "pareto_power_area_reliability.png")
    plt.savefig(plot_path, dpi=300, bbox_inches="tight")
    plt.show()

if __name__ == "__main__":
    sweep_power_area_reliability()
