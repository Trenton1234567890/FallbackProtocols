import numpy as np
from network import Network

def generate_traffic_matrix(network: Network, pattern="uniform", total_bits=1e6, hotspot_fraction=0.2):
    """Generate traffic matrix [src][dst] = bits to send"""
    nodes = list(network.nodes.keys())
    n = len(nodes)
    matrix = np.zeros((n, n))

    if pattern == "uniform":
        bits_per_pair = total_bits / (n * (n - 1))
        for i in nodes:
            for j in nodes:
                if i != j:
                    matrix[i][j] = bits_per_pair

    elif pattern == "random":
        # Assign random bits per pair, scaled to total_bits
        rand_vals = np.random.rand(n, n)
        np.fill_diagonal(rand_vals, 0)
        matrix = total_bits * rand_vals / np.sum(rand_vals)

    elif pattern == "hotspot":
        # Few nodes are hotspots
        hotspot_nodes = np.random.choice(nodes, max(1, int(n * hotspot_fraction)), replace=False)
        bits_per_pair = total_bits / (len(hotspot_nodes) * (n - 1))
        for h in hotspot_nodes:
            for j in nodes:
                if h != j:
                    matrix[h][j] = bits_per_pair
    else:
        raise ValueError(f"Unknown traffic pattern: {pattern}")

    return matrix


def apply_dynamic_repartitioning(cfg, metrics):
    """Adjust metrics based on dynamic repartitioning strategy and memory constraints."""
    # Default: no area overhead
    metrics['area_overhead_factor'] = 1.0

    # Skip if disabled
    if cfg.repartitioning_strategy == "none":
        return metrics

    # Strategy-specific adjustments
    if cfg.repartitioning_strategy == "coarse":
        metrics['worst_latency_mean'] *= 1.5   # large one-time latency spike
        metrics['power_mean'] *= 1.5           # higher migration power cost
        metrics['binary_survival_prob'] *= 1.1 # slightly better survival
        metrics['area_overhead_factor'] = 1.2  # coarse accel overhead

    elif cfg.repartitioning_strategy == "fine":
        metrics['worst_latency_mean'] *= 1.2   # smaller spike
        metrics['power_mean'] *= 1.2
        metrics['binary_survival_prob'] *= 1.2 # better survival boost
        metrics['area_overhead_factor'] = 1.1  # smaller accel overhead

    return metrics