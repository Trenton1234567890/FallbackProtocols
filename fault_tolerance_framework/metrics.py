import networkx as nx
import numpy as np
from network import Network, get_active_graph
from config import SimulationConfig

def get_total_nodes(cfg):
    if cfg.topology == "mesh":
        return cfg.rows * cfg.cols
    else:
        return cfg.nodes

def compute_area_estimate(cfg):
    if cfg.topology == "mesh":
        total_nodes = cfg.rows * cfg.cols
        edges = cfg.rows * (cfg.cols - 1) + cfg.cols * (cfg.rows - 1)
    elif cfg.topology == "ring":
        total_nodes = cfg.nodes
        edges = cfg.nodes
    else:
        total_nodes = cfg.nodes
        edges = cfg.nodes - 1
    total_wires = edges * cfg.wires_per_link
    return total_nodes * cfg.AREA_NODE + total_wires * cfg.AREA_WIRE

def binary_survival(graph: nx.Graph) -> bool:
    return nx.is_connected(graph)

def lcc_fraction(graph: nx.Graph, total_nodes: int) -> float:
    if len(graph.nodes) == 0:
        return 0.0
    largest_cc = max(nx.connected_components(graph), key=len)
    return len(largest_cc) / total_nodes

def pairwise_reachability_ratio(graph: nx.Graph) -> float:
    nodes = list(graph.nodes())
    n = len(nodes)
    if n <= 1:
        return 0.0
    reachable_pairs = 0
    total_pairs = n * (n - 1) / 2
    for i in range(n):
        for j in range(i + 1, n):
            if nx.has_path(graph, nodes[i], nodes[j]):
                reachable_pairs += 1
    return reachable_pairs / total_pairs

def compute_energy_latency(network: Network, traffic_matrix, cfg: SimulationConfig):
    total_energy = 0.0
    total_latency = 0.0
    total_pairs = 0
    latencies_per_pair = []

    active_graph = get_active_graph(network)
    active_nodes = list(active_graph.nodes())

    for src in active_nodes:
        for dst in active_nodes:
            if src == dst:
                continue
            bits = traffic_matrix[src][dst]
            if bits == 0:
                continue

            try:
                path = nx.shortest_path(active_graph, src, dst)
            except nx.NetworkXNoPath:
                continue

            path_latency = 0.0
            path_energy = 0.0
            for u, v in zip(path[:-1], path[1:]):
                link = network.links.get(tuple(sorted((u, v))))
                if not link or not link.is_active or link.current_protocol is None:
                    continue  # skip dead links

                # Determine latency scale factors and energy based on current protocol
                if link.current_protocol == "SPI4":
                    latency = 1
                    energy_scale = 1  # baseline energy for SPI4
                elif link.current_protocol == "SPI3":
                    latency = 1 #no change from SPI4 to SPI3 because only CS is removed
                    energy_scale = 1  # no energy change
                elif link.current_protocol == "SPI2":
                    latency = 2 #can be slower due to no pipelining possible unlike SPI3/4 (integrated MOSI/MISO)
                    energy_scale = 1  # no energy change
                elif link.current_protocol == "I2C":
                    if(cfg.clock_frequency >= 3.4e6):
                        latency = cfg.clock_frequency/3.4e6  # pclk/3.4MHz slower than SPI at same PCLK
                    else:
                        latency = 1 #I2C and SPI are same speed approx at lower frequencies
                    energy_scale = 1.5 #needs PU and PD resistors, waste static power
                elif link.current_protocol == "UART":
                    latency= 16  # 16x oversampling means its 16x slower than SPI at the same PCLK YOU CAN CITE ARM PDK IF NEEDED
                    energy_scale = 1.3 #extra 20% power due to start/stop bits and idle periods
                else:
                    continue  # unknown or dead protocol

                path_energy += bits * link.energy_per_bit_pj * 1e-12 * energy_scale
                path_latency += link.latency_us * latency

            total_energy += path_energy
            total_latency += path_latency
            total_pairs += 1
            latencies_per_pair.append(path_latency)

    avg_latency = total_latency / total_pairs if total_pairs > 0 else 0
    worst_latency = max(latencies_per_pair) if latencies_per_pair else 0

    return total_energy, avg_latency, worst_latency, latencies_per_pair

