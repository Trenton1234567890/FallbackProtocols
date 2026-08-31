from config import SimulationConfig
from topology import build_network
from visualize import visualize_network
from backups import dynamic_backup
from network import get_active_graph
from metrics import lcc_fraction, pairwise_reachability_ratio, get_total_nodes, compute_energy_latency
from traffic import generate_traffic_matrix, apply_dynamic_repartitioning

import numpy as np
import networkx as nx

def run_experiment(cfg: SimulationConfig, trials=100):
    energy_list = []
    power_list = []
    avg_latency_list = []
    worst_latency_list = []
    binary_survival_list = []
    lcc_fraction_list = []
    reachability_list = []
    tolerance_fraction_list = []
    returned_network = None  # To hold network of a specific trial

    for _ in range(trials):
        net = build_network(cfg)
        net.simulate_faults(cfg, cfg.link_failure_mode)
        if (_ == 0):
            returned_network = net

        active_graph = get_active_graph(net)

        # --- Power calculation ---
        active_nodes = list(active_graph.nodes())
        active_wires = sum(link.live_wire_count for link in net.links.values())
        total_power_mw = len(active_nodes) * cfg.power_per_node_mw + active_wires * cfg.power_per_wire_mw
        within_budget = total_power_mw <= cfg.power_budget

        # Binary survivability
        binary_survival_list.append(nx.is_connected(active_graph))

        # LCC fraction
        total_nodes = get_total_nodes(cfg)
        lcc_fraction_list.append(lcc_fraction(active_graph, total_nodes))

        # Pairwise reachability
        reachability_list.append(pairwise_reachability_ratio(active_graph))

        # Energy/Latency + tolerance check
        traffic = generate_traffic_matrix(net, pattern=cfg.traffic_pattern, total_bits=1e6)
        energy, avg_latency, worst_latency, latencies_per_pair = compute_energy_latency(net, traffic, cfg)

        energy_list.append(energy)
        power_list.append(total_power_mw)
        avg_latency_list.append(avg_latency)
        worst_latency_list.append(worst_latency)

        # Check tolerance
        if latencies_per_pair:
            within_tol = [lat <= cfg.latency_tolerance_us for lat in latencies_per_pair]
            tolerance_fraction = np.mean(within_tol)
        else:
            tolerance_fraction = 0.0
        tolerance_fraction_list.append(tolerance_fraction)

    results = {
        "energy_mean": np.mean(energy_list),
        "energy_std": np.std(energy_list),
        "power_mean": np.mean(power_list),
        "power_std": np.std(power_list),
        "avg_latency_mean": np.mean(avg_latency_list),
        "avg_latency_std": np.std(avg_latency_list),
        "worst_latency_mean": np.mean(worst_latency_list),
        "worst_latency_std": np.std(worst_latency_list),
        "binary_survival_prob": np.mean(binary_survival_list),
        "lcc_fraction_mean": np.mean(lcc_fraction_list),
        "reachability_ratio_mean": np.mean(reachability_list),
        "tolerance_fraction_mean": np.mean(tolerance_fraction_list),
    }

    # Apply repartitioning effects
    results = apply_dynamic_repartitioning(cfg, results)

    return results, returned_network

cfg = SimulationConfig(
   topology="mesh",
   nodes=25,
   rows=4,
   cols=4,
   wires_per_link=2,
   link_failure_probability=0.2,
   link_failure_mode="fail-on-all",
   BACKUP_PROTOCOLS=["SPI4","SPI3", "I2C", "UART"],
   fault_mode="uniform",  # "uniform", "edges", "clustered"
   cluster_fail_multiplier=10.0,
   edge_fail_multiplier=10.0,
   cluster_size=1,  # for clustered fault mode
   repartitioning_strategy="none",  # "none", "coarse", "fine"
   EDGE_WIRE_INCREASE=0,  # additional wires for edge links
)
net = build_network(cfg)

# Run experiment / compute metrics
results, net = run_experiment(cfg, trials=100)
# Visualize
visualize_network(net, title="Network after faults & backups")

# --- Print metrics ---
print(f"Energy mean: {results['energy_mean']:.6f} J ± {results['energy_std']:.6f}")
print(f"Latency mean: {results['avg_latency_mean']:.3f} µs ± {results['avg_latency_std']:.3f}")
print(f"Binary survival probability: {results['binary_survival_prob']:.2%}")
print(f"LCC fraction (mean): {results['lcc_fraction_mean']:.2%}")
print(f"Pairwise reachability (mean): {results['reachability_ratio_mean']:.2%}")
