from dataclasses import dataclass, field
import numpy as np
from typing import List, Dict, Any, Tuple
from Configs import SimulationConfig, compute_area_estimate, run_experiment


@dataclass
class UserConstraints:
    power_budget_mw: float
    area_budget_mm2: float
    memory_budget_kb: int
    latency_tolerance_us: float
    node_failure_rate: float
    link_failure_probability: float
    fault_mode: str
    cluster_size: int
    cluster_fail_multiplier: float
    edge_fail_multiplier: float
    ml_model_size_kb: int
    fixed_topology_nodes: Dict[int, str] = field(default_factory=dict)  # e.g., {node_id: 'sensor'}


def estimate_network_scale(constraints: UserConstraints, memory_per_node_kb: int = 32,
                           redundancy_ratio: float = 0.1) -> Tuple[int, int, int]:
    """
    Estimate total nodes including redundancy, along with required and spare counts.
    """
    required_nodes = int(np.ceil(constraints.ml_model_size_kb / memory_per_node_kb))
    spare_nodes = int(np.ceil(required_nodes * redundancy_ratio))
    total_nodes = required_nodes + spare_nodes
    print(f"Step 1: Estimated network size: {total_nodes} "
          f"(required {required_nodes} + spares {spare_nodes})")
    return total_nodes, required_nodes, spare_nodes


def decide_topologies(constraints: UserConstraints, total_nodes: int) -> List[str]:
    """
    Choose multiple candidate topologies based on fixed node constraints or node count.
    """
    chosen_topologies: List[str] = []

    if constraints.fixed_topology_nodes:
        print("Step 2: Fixed topology requirements detected.")
        if len(constraints.fixed_topology_nodes) > total_nodes/1.5:
            chosen_topologies.extend(['chain', 'ring', 'star'])
        else:
            chosen_topologies.extend(['torus', 'mesh'])
    else:
        print("Step 2: No fixed topology constraints, choosing based on node count.")
        if total_nodes <= 16:
            chosen_topologies.extend(['mesh', 'torus', 'star', 'chain', 'ring'])
        elif total_nodes <= 64:
            chosen_topologies.extend(['torus', 'mesh'])
        else:
            chosen_topologies.extend(['torus', 'mesh'])

    print(f"Step 3: Candidate topologies: {chosen_topologies}")
    return chosen_topologies


def set_fault_parameters(constraints: UserConstraints) -> Dict[str, Any]:
    """
    Return fault model related parameters based on user constraints.
    """
    print("Step 4: Setting fault model parameters...")
    return {
        "fault_mode": constraints.fault_mode,
        "cluster_size": constraints.cluster_size,
        "cluster_fail_multiplier": constraints.cluster_fail_multiplier,
        "edge_fail_multiplier": constraints.edge_fail_multiplier,
    }


def dimension_links_and_protocols(fault_params: Dict[str, Any]) -> List[Tuple[int, List[str]]]:
    """
    Return a list of valid (wires_per_link, backup_protocols) tuples covering combinations consistent with fault config.
    Ensures protocol support aligns with wire count.
    """
    print("Step 5: Dimensioning links and enumerating protocol sets based on faults...")

    # Initialize base_wires based on fault conditions
    if fault_params["fault_mode"] == "clustered" and fault_params["cluster_size"] > 2:
        base_wires = 3
    else:
        base_wires = 2

    if fault_params["edge_fail_multiplier"] > 2.0 and base_wires < 4:
        base_wires += 1

    wire_options = [base_wires]
    if base_wires < 3:
        wire_options.append(3)
    if 4 not in wire_options:
        wire_options.append(4)

    # Define protocol sets keyed by wires_per_link for logical consistency
    protocol_sets = {
        1: ["UART"],
        2: ["SPI3", "I2C", "UART"],
        3: ["SPI4", "SPI3", "I2C", "UART"],
        4: ["SPI4", "SPI3", "I2C", "UART"],
    }

    candidates = []
    for wires in sorted(set(wire_options)):
        backup_protocols = protocol_sets.get(wires, ["UART"])
        candidates.append((wires, backup_protocols))
        print(f"  - Candidate: wires_per_link = {wires}, backup_protocols = {backup_protocols}")

    return candidates



def simulate_and_evaluate(constraints: UserConstraints, topology: str, wires_per_link: int,
                          backup_protocols: List[str], trials: int = 50) -> Dict[str, Any]:
    """
    Create simulation config, run experiment, and evaluate results against constraints.
    """
    import math

    node_count = max(int(math.ceil(constraints.ml_model_size_kb / 32)), 9) #32 here is a standin for memory_per_node_kb
    side_len = int(math.ceil(math.sqrt(node_count)))

    cfg = SimulationConfig(
        topology=topology,
        nodes=node_count,
        rows=side_len,
        cols=side_len,
        wires_per_link=wires_per_link,
        energy_per_bit_pj=100,
        latency_us=1,
        traffic_pattern="uniform",
        node_failure_rate=0,
        link_failure_probability=constraints.link_failure_probability,
        fault_mode=constraints.fault_mode,
        cluster_size=constraints.cluster_size,
        cluster_fail_multiplier=constraints.cluster_fail_multiplier,
        edge_fail_multiplier=constraints.edge_fail_multiplier,
        BACKUP_PROTOCOLS=backup_protocols,
    )

    results, _ = run_experiment(cfg, trials=trials)

    print("Step 7: Evaluating against user constraints:")
    print(f"  - Power: {results['power_mean']:.2f} mW (Budget: {constraints.power_budget_mw} mW)")
    area = compute_area_estimate(cfg)
    print(f"  - Area: {area:.3f} mm² (Budget: {constraints.area_budget_mm2} mm²)")
    print(f"  - Latency: {results['worst_latency_mean']:.3f} us (Tolerance: {constraints.latency_tolerance_us} us)")
    print(f"  - Reliability (survival prob): {results['binary_survival_prob']:.2%}")

    power_ok = results['power_mean'] <= constraints.power_budget_mw
    area_ok = area <= constraints.area_budget_mm2
    latency_ok = results['worst_latency_mean'] <= constraints.latency_tolerance_us
    reliability_ok = results['binary_survival_prob'] >= 0.9  # example threshold

    feasible = power_ok and area_ok and latency_ok and reliability_ok

    return {
        "config": cfg,
        "results": results,
        "feasible": feasible,
        "metrics_summary": {
            "power_ok": power_ok,
            "area_ok": area_ok,
            "latency_ok": latency_ok,
            "reliability_ok": reliability_ok
        }
    }


def report_pareto_optimal_designs(runs: List[Dict[str, Any]]):
    """
    Sort and show top candidate designs by power, latency, and reliability.
    """
    print("Step 8: Reporting Pareto-optimal designs...")
    # Sort by metrics: prioritize reliability, then power, then latency
    runs.sort(key=lambda d: (
                             -d['results']['binary_survival_prob'],
                             d['results']['power_mean'],
                             d['results']['worst_latency_mean']
                             ))

    for i, run in enumerate(runs[:5]):
        cfg = run['config']
        res = run['results']
        print(f"Design {i+1}: Topology={cfg.topology}, Wires={cfg.wires_per_link}, Protocols={cfg.BACKUP_PROTOCOLS}")
        print(f"  Power: {res['power_mean']:.2f} mW, Latency: {res['worst_latency_mean']:.1f} us, Reliability: {res['binary_survival_prob']:.2%}\n")

import matplotlib.pyplot as plt

def plot_tradeoff(runs):
    powers = [r['results']['power_mean'] for r in runs]
    latencies = [r['results']['worst_latency_mean'] for r in runs]
    reliabilities = [r['results']['binary_survival_prob'] for r in runs]

    plt.figure(figsize=(8,6))
    scatter = plt.scatter(powers, latencies, c=reliabilities, cmap='viridis', s=100, alpha=0.7)
    plt.colorbar(scatter, label='Reliability')
    plt.xlabel('Power (mW)')
    plt.ylabel('Avg Latency (μs)')
    plt.title('Power vs Latency with Reliability Coloring')
    plt.grid(True)
    plt.show()


def main():
    user_constraints = UserConstraints(
        power_budget_mw=10,
        area_budget_mm2=10,
        memory_budget_kb=512,
        latency_tolerance_us=500,
        node_failure_rate=0,
        link_failure_probability=0.4,
        fault_mode="uniform",
        cluster_size=2,
        cluster_fail_multiplier=2.5,
        edge_fail_multiplier=1.5,
        ml_model_size_kb=300,
        fixed_topology_nodes={1,2,3,4,5,6}  # No fixed nodes by default
    )

    total_nodes, _, _ = estimate_network_scale(user_constraints)
    chosen_topologies = decide_topologies(user_constraints, total_nodes)
    fault_params = set_fault_parameters(user_constraints)
    candidate_link_configs = dimension_links_and_protocols(fault_params)

    runs = []
    for topology in chosen_topologies:
        for wires_choice, protocol_set in candidate_link_configs:
            # You can also try nearby wire counts if desired, e.g. wires_choice-1, but be careful with 0
            runs.append(simulate_and_evaluate(user_constraints, topology, wires_choice, protocol_set))
    plot_tradeoff(runs)

    # Optionally test wire counts near candidate wires - example:
    # for wires_choice, protocol_set in candidate_link_configs:
    #     for candidate_wires in [wires_choice, max(1, wires_choice-1)]:
    #         runs.append(simulate_and_evaluate(user_constraints, topology, candidate_wires, protocol_set))

    report_pareto_optimal_designs(runs)



if __name__ == "__main__":
    main()