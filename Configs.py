from dataclasses import dataclass, field
import networkx as nx
import numpy as np
import random
import matplotlib.pyplot as plt


# -------------------
# Configuration & Data Models
# -------------------

@dataclass
class SimulationConfig:
    topology: str                    # "mesh", "ring", "star", "chain"
    nodes: int = 9                   # total nodes (for ring/chain/star)
    rows: int = 3
    cols: int = 3
    wires_per_link: int = 2
    energy_per_bit: float = 10e-12   # in joules = 10pJ   
    latency_us: float = 1            # baseline latency per link in microseconds
    traffic_pattern: str = "uniform"
    node_failure_rate: float = 0.00
    link_failure_probability: float = 0.10
    fault_mode: str = "uniform" # "uniform", "edges", "clustered"
    cluster_size: int = 1          # for clustered fault mode
    cluster_fail_multiplier: float = 1.0  # multiplier for cluster size
    edge_fail_multiplier: float = 1.0  # multiplier for edge faults
    baseline_wire_count: int = 2
    link_failure_mode: str = "fail-on-any"
    latency_tolerance_us: float = 1000.0
    power_budget: float = 100.0
    power_per_node_mw: float = 1.0
    power_per_wire_mw: float = 0.7
    AREA_NODE: float = 0.60      # mm² per node baseline
    AREA_WIRE: float = 0.18     # mm² per wire/pad overhead
    memory_per_node_kb: int = 32       # baseline memory per node
    repartitioning_strategy: str = "none"  # "none", "coarse", "fine"
    clock_frequency: int = 10e6
    BACKUP_PROTOCOLS: list = field(default_factory=lambda: ["SPI4", "SPI3", "I2C", "UART"])
    EDGE_WIRE_INCREASE: int = 0  # Default: 0; add up to N extra wires specifically to edge links


@dataclass
class Node:
    id: int
    pad_count: int = 9
    coordinates: tuple = (0, 0)
    node_failure_rate: float = 0.00
    is_active: bool = True


@dataclass
class Link:
    node_a: int
    node_b: int
    wire_count: int = 1
    bandwidth_mbps: float = 10.0
    energy_per_bit: float = 10e-12  # in joules = 10pJ
    latency_us: float = 1.0 # baseline latency to send a bit over this link
    link_failure_probability: float = 0.00
    is_active: bool = True
    live_wire_count: int = 0
    current_protocol: str = "SPI4"  # Updated after faults



@dataclass
class Network:
    nodes: dict = field(default_factory=dict)  # {node_id: Node}
    links: dict = field(default_factory=dict)  # {(node_a, node_b): Link}
    graph: nx.Graph = field(default_factory=nx.Graph)

    # Add node to network
    def add_node(self, node: Node):
        self.nodes[node.id] = node
        self.graph.add_node(node.id, coords=node.coordinates, active=node.is_active)

    # Add link to network
    def add_link(self, node_a: int, node_b: int, **kwargs):
        key = tuple(sorted((node_a, node_b)))  # normalize
        link = Link(node_a=node_a, node_b=node_b, **kwargs)
        link.live_wire_count = link.wire_count  # initialize as fully healthy
        self.links[key] = link
        self.graph.add_edge(*key,
                            wire_count=link.wire_count,
                            bandwidth=link.bandwidth_mbps,
                            latency=link.latency_us,
                            active=link.is_active)

    
    def simulate_faults(self, cfg: SimulationConfig, link_failure_mode: str):
        # Node failures
        for node in self.nodes.values():
            if random.random() < node.node_failure_rate:
                node.is_active = False
                self.graph.nodes[node.id]['active'] = False
                for neighbor in self.graph.neighbors(node.id):
                    key = tuple(sorted((node.id, neighbor)))
                    if key in self.links:
                        self.links[key].is_active = False
                        self.graph.edges[key]['active'] = False
                print(f"[DEBUG] Node {node.id} FAILED (set inactive)")

        # Cluster selection
        if cfg.fault_mode == "clustered":
            cluster_size = cfg.cluster_size
            x0 = random.randint(0, cfg.rows - cluster_size)
            y0 = random.randint(0, cfg.cols - cluster_size)
            #print(f"[DEBUG] Clustered fault mode: origin=({x0},{y0}), size={cluster_size}")
            def in_cluster(pos):
                x, y = pos
                inside = (x0 <= x < x0 + cluster_size) and (y0 <= y < y0 + cluster_size)
                #if inside:
                    #print(f"[DEBUG] Pos {pos} is INSIDE cluster")
                return inside
        else:
            def in_cluster(_): return False

        # Edge helper
        def on_edge(pos):
            x, y = pos
            edge = (x == 0) or (x == cfg.cols - 1) or (y == 0) or (y == cfg.rows - 1)
            #if edge:
            #    print(f"[DEBUG] Pos {pos} is ON EDGE")
            return edge


        for key, link in self.links.items():
            if not link.is_active:
                continue

            u, v = key
            u_pos = self.nodes[u].coordinates
            v_pos = self.nodes[v].coordinates

            failure_prob = link.link_failure_probability

            # Fault mode selection
            if cfg.fault_mode == "clustered":
                # If either endpoint is inside the cluster, boost probability
                hit_cluster = in_cluster(u_pos) or in_cluster(v_pos)
                if hit_cluster:
                    failure_prob = failure_prob * cfg.cluster_fail_multiplier
                    #print(f"[DEBUG] Link {key} ({u_pos} <-> {v_pos}) in cluster, prob boosted to {failure_prob:.2f}")

            elif cfg.fault_mode == "edges":
                if on_edge(u_pos) and on_edge(v_pos):
                    failure_prob = failure_prob * cfg.edge_fail_multiplier
                    #print(f"[DEBUG] Link {key} on edge, prob boosted to {failure_prob:.2f}")

            elif cfg.fault_mode == "uniform":
                #print(f"[DEBUG] Link {key} using uniform probability {failure_prob:.2f}")
                pass  # uniform mode, no change

            else:
                raise ValueError(f"Unknown fault_mode: {cfg.fault_mode}")

            # Fail wires for this link
            failed_wires = sum(
                random.random() < failure_prob for _ in range(link.wire_count)
            )
            link.live_wire_count = link.wire_count - failed_wires

            # Link activation
            if link_failure_mode == "fail-on-any":
                link.is_active = (failed_wires == 0)
            elif link_failure_mode == "fail-on-all":
                link.is_active = (link.live_wire_count > 0)
            else:
                raise ValueError(f"Unknown link_failure_mode: {link_failure_mode}")

            update_link_protocol_homogeneous(link, cfg)

            self.graph.edges[key]['active'] = link.is_active
            self.graph.edges[key]['protocol'] = link.current_protocol

# -------------------
# Topology Builders (Homogenous)
# -------------------

def build_mesh_network(cfg: SimulationConfig) -> Network:
    net = Network()
    G = nx.grid_2d_graph(cfg.rows, cfg.cols)

    mapping = {(r, c): r * cfg.cols + c for r, c in G.nodes()}
    G = nx.relabel_nodes(G, mapping)
    pos = {mapping[(r, c)]: (c, r) for r, c in mapping}

    inv_mapping = {v: k for k, v in mapping.items()}

    # First, create nodes with base pad_count
    for n in G.nodes():
        net.add_node(Node(
            id=n,
            pad_count=cfg.wires_per_link * 4,    # base pads
            coordinates=pos[n],
            node_failure_rate=cfg.node_failure_rate
        ))

    # Helper function to detect edge positions
    def is_on_edge(pos):
        row, col = pos
        return row == 0 or row == cfg.rows - 1 or col == 0 or col == cfg.cols - 1

    # Add links with possible wire augmentation on edges
    for u, v in G.edges():
        upos = inv_mapping[u]
        vpos = inv_mapping[v]

        wires = cfg.wires_per_link
        if cfg.EDGE_WIRE_INCREASE > 0 and (is_on_edge(upos) and is_on_edge(vpos)):
            wires += cfg.EDGE_WIRE_INCREASE

        net.add_link(
            node_a=u,
            node_b=v,
            wire_count=wires,
            energy_per_bit=cfg.energy_per_bit,
            latency_us=cfg.latency_us,
            link_failure_probability=cfg.link_failure_probability
        )

    # Now adjust pad_count of nodes on edges by counting how many edge links they have with extra wires
    edge_wire_inc = cfg.EDGE_WIRE_INCREASE
    if edge_wire_inc > 0:
        # Count how many edge-augmented links connect to each node
        node_edge_wire_additions = {nid: 0 for nid in net.nodes.keys()}

        for (u, v), link in net.links.items():
            upos = inv_mapping[u]
            vpos = inv_mapping[v]
            if is_on_edge(upos) or is_on_edge(vpos):
                # This is an edge link with additional wires
                # Each connected node adds edge_wire_inc pads
                node_edge_wire_additions[u] += edge_wire_inc
                node_edge_wire_additions[v] += edge_wire_inc

        # Update pad_count for those nodes
        for nid, extra_pads in node_edge_wire_additions.items():
            if extra_pads > 0:
                node = net.nodes[nid]
                node.pad_count += extra_pads
                # Optionally update node in graph attributes too, if needed

    return net

def build_torus_network(cfg: SimulationConfig) -> Network:
    """
    Builds a 2D torus topology network:
    - Grid of size cfg.rows x cfg.cols
    - Each node connects to its four neighbors (with wraparound)
    - Uses the same link parameters as a mesh
    """
    net = Network()
    rows, cols = cfg.rows, cfg.cols

    # Map 2D grid to integer node IDs and positions
    mapping = {(r, c): r * cols + c for r in range(rows) for c in range(cols)}
    pos = {mapping[(r, c)]: (c, r) for r in range(rows) for c in range(cols)}
    inv_mapping = {v: k for k, v in mapping.items()}

    # Add nodes
    for n in mapping.values():
        net.add_node(Node(
            id=n,
            pad_count=cfg.wires_per_link * 4,    # 4 directions always in torus
            coordinates=pos[n],
            node_failure_rate=cfg.node_failure_rate
        ))

    # Add links, including wraparound (torus)
    for r in range(rows):
        for c in range(cols):
            this = mapping[(r, c)]
            # Four neighbors with wraparound
            neighbors = [
                ((r, (c + 1) % cols)),     # Right
                ((r, (c - 1) % cols)),     # Left
                (((r + 1) % rows, c)),     # Down
                (((r - 1) % rows, c)),     # Up
            ]
            for nbr_rc in neighbors:
                nbr = mapping[nbr_rc]
                if (this, nbr) not in net.links and (nbr, this) not in net.links:
                    net.add_link(
                        node_a=this,
                        node_b=nbr,
                        wire_count=cfg.wires_per_link,
                        energy_per_bit=cfg.energy_per_bit,
                        latency_us=cfg.latency_us,
                        link_failure_probability=cfg.link_failure_probability,
                    )

    return net


def build_ring_network(cfg: SimulationConfig) -> Network:
    net = Network()
    G = nx.cycle_graph(cfg.nodes)
    pos = nx.circular_layout(G)

    for n in G.nodes():
        net.add_node(Node(
            id=n, 
            pad_count=cfg.wires_per_link * 2,        # since each node only needs to connect forward and back
            coordinates=pos[n],
            node_failure_rate=cfg.node_failure_rate  # propagate config
            ))

    for u, v in G.edges():
        net.add_link(node_a=u, node_b=v,
                     wire_count=cfg.wires_per_link,
                     energy_per_bit=cfg.energy_per_bit,
                     latency_us=cfg.latency_us,
                     link_failure_probability=cfg.link_failure_probability)
    return net


def build_chain_network(cfg: SimulationConfig) -> Network:
    net = Network()
    G = nx.path_graph(cfg.nodes)
    pos = {i: (i, 0) for i in G.nodes()}

    for n in G.nodes():
        net.add_node(Node(id=n, 
                          pad_count=cfg.wires_per_link * 2,        # same as ring config
                          coordinates=pos[n],
                          node_failure_rate=cfg.node_failure_rate  # propagate config
                          ))

    for u, v in G.edges():
        net.add_link(node_a=u, node_b=v,
                     wire_count=cfg.wires_per_link,
                     energy_per_bit=cfg.energy_per_bit,
                     latency_us=cfg.latency_us,
                     link_failure_probability=cfg.link_failure_probability)
    return net


def build_star_network(cfg: SimulationConfig) -> Network:
    net = Network()
    G = nx.star_graph(cfg.nodes - 1)
    pos = nx.spring_layout(G)

    for n in G.nodes():
        net.add_node(Node(id=n, 
                          pad_count=cfg.wires_per_link,        # except central node! that node requires cfg.wires_per_link * cfg.nodes pads.
                          coordinates=pos[n],
                          node_failure_rate=cfg.node_failure_rate  # propagate config
                          ))

    for u, v in G.edges():
        net.add_link(node_a=u, node_b=v,
                     wire_count=cfg.wires_per_link,
                     energy_per_bit=cfg.energy_per_bit,
                     latency_us=cfg.latency_us,
                     link_failure_probability=cfg.link_failure_probability)
    return net


# Unified builder
def build_network(cfg: SimulationConfig) -> Network:
    if cfg.topology == "mesh":
        return build_mesh_network(cfg)
    elif cfg.topology == "ring":
        return build_ring_network(cfg)
    elif cfg.topology == "chain":
        return build_chain_network(cfg)
    elif cfg.topology == "star":
        return build_star_network(cfg)
    elif cfg.topology == "torus":
        return build_torus_network(cfg)
    else:
        raise ValueError(f"Unknown topology {cfg.topology}")


# -------------------
# Metrics & Partitioning
# -------------------

def get_total_nodes(cfg: SimulationConfig) -> int:
    if cfg.topology == "mesh" or cfg.topology == "torus":
        return cfg.rows * cfg.cols
    else:
        return cfg.nodes
    
def compute_area_estimate(cfg):
    if cfg.topology == "mesh":
        total_nodes = cfg.rows * cfg.cols
        edges = cfg.rows * (cfg.cols - 1) + cfg.cols * (cfg.rows - 1)
        total_wires = edges * cfg.wires_per_link
    elif cfg.topology == "torus":
        total_nodes = cfg.rows * cfg.cols
        edges = 2 * cfg.rows * cfg.cols  # wrap-around in both directions
        total_wires = edges * cfg.wires_per_link
    elif cfg.topology == "ring":
        total_nodes = cfg.nodes
        edges = cfg.nodes  # ring has N edges
        total_wires = edges * cfg.wires_per_link
    else:
        total_nodes = cfg.nodes
        edges = cfg.nodes - 1  # chain, star, etc. have N-1 edges
        total_wires = edges * cfg.wires_per_link

    return total_nodes * cfg.AREA_NODE + total_wires * cfg.AREA_WIRE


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


# -------------------
# Traffic Detail
# -------------------

def update_link_protocol_homogeneous(link: Link, cfg: SimulationConfig):
    for proto in cfg.BACKUP_PROTOCOLS:
        if proto.startswith("SPI") and link.live_wire_count >= int(proto[-1]):
            link.current_protocol = proto
            link.is_active = True
            return
        elif proto == "I2C" and link.live_wire_count >= 2:
            link.current_protocol = "I2C"
            link.is_active = True
            return
        elif proto == "UART":
            # Always allow UART for any live wires >= 1
            if link.live_wire_count >= 1:
                link.current_protocol = "UART"
                link.is_active = True
                return

    # If we somehow have no wires, deactivate
    link.current_protocol = None
    link.is_active = False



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

# -------------------
# Network Metrics
# -------------------

def pairwise_reachability_ratio(graph):
    """Fraction of node pairs that can still reach each other"""
    if len(graph.nodes) <= 1:
        return 0.0
    reachable_pairs = 0
    total_pairs = 0
    nodes = list(graph.nodes())
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            total_pairs += 1
            if nx.has_path(graph, nodes[i], nodes[j]):
                reachable_pairs += 1
    return reachable_pairs / total_pairs if total_pairs > 0 else 0.0

def lcc_fraction(graph, total_nodes):
    if len(graph.nodes) == 0:
        return 0.0
    largest_cc = max(nx.connected_components(graph), key=len)
    return len(largest_cc) / total_nodes


def run_experiment(cfg: SimulationConfig, trials=100):
    energy_list = []
    static_power_list = []
    dynamic_power_list = []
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
        static_power_mw = len(active_nodes) * cfg.power_per_node_mw + active_wires * cfg.power_per_wire_mw
        #within_budget = total_power_mw <= cfg.power_budget

        # Binary survivability
        binary_survival_list.append(nx.is_connected(active_graph))

        # LCC fraction
        total_nodes = get_total_nodes(cfg)
        lcc_fraction_list.append(lcc_fraction(active_graph, total_nodes))

        # Pairwise reachability
        reachability_list.append(pairwise_reachability_ratio(active_graph))

        # Energy/Latency + tolerance check
        traffic = generate_traffic_matrix(net, pattern=cfg.traffic_pattern, total_bits=1e6)
        energy, avg_latency, worst_latency, latencies_per_pair, dynamic_power = compute_energy_latency(net, traffic, cfg)
        #print(dynamic_power)
        energy_list.append(energy)
        static_power_list.append(static_power_mw)
        dynamic_power_list.append(dynamic_power * 1e3)  # convert W to mW
        power_list.append(static_power_mw + dynamic_power * 1e3)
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



def get_active_graph(network):
    G = network.graph.copy()
    # Remove failed nodes
    for n, data in list(G.nodes(data=True)):
        if not data['active']:
            G.remove_node(n)
    # Remove failed edges
    for u, v, data in list(G.edges(data=True)):
        if not data['active']:
            G.remove_edge(u, v)
    return G


def compute_energy_latency(network: Network, traffic_matrix, cfg: SimulationConfig):
    dynamic_energy = 0.0
    latencies_per_pair = []
    protocol_overhead_us = 0.0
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

                # Calculate bit time depending on protocol and clock
                if link.current_protocol == "SPI4":
                    bit_rate = cfg.clock_frequency  # 1 bit per clock cycle
                    energy_scale = 1.0
                    protocol_overhead_us = 1/cfg.clock_frequency * 1e6  # approx setup time in µs 
                elif link.current_protocol == "SPI3":
                    bit_rate = cfg.clock_frequency
                    energy_scale = 1.0
                    protocol_overhead_us = 1/cfg.clock_frequency * 1e6  # approx setup time in µs 
                elif link.current_protocol == "SPI2":
                    bit_rate = cfg.clock_frequency / 2  # slower
                    energy_scale = 1.0
                    protocol_overhead_us = 0
                elif link.current_protocol == "I2C":
                    bit_rate = min(cfg.clock_frequency, 3.4e6)  # max 3.4 MHz for fast-mode+
                    energy_scale = 1.5
                    protocol_overhead_us = 1/min(cfg.clock_frequency, 3.4e6) * 1e6  # approx setup time
                elif link.current_protocol == "UART":
                    bit_rate = cfg.clock_frequency / 16
                    energy_scale = 1.3
                    protocol_overhead_us = 1/(cfg.clock_frequency / 16) * 1e6  # approx setup time
                else:
                    continue

                bit_time_us = 1e6 / bit_rate  # convert seconds per bit to µs
                send_latency = bits * bit_time_us + protocol_overhead_us

                path_latency += send_latency
                path_energy += bits * link.energy_per_bit * energy_scale

            dynamic_energy += path_energy
            latencies_per_pair.append(path_latency)

    avg_latency = np.mean(latencies_per_pair) if latencies_per_pair else 0
    worst_latency = max(latencies_per_pair) if latencies_per_pair else 0
    dynamic_power = dynamic_energy / (worst_latency * 1e-6) if worst_latency > 0 else 0  # Watts

    return dynamic_energy, avg_latency, worst_latency, latencies_per_pair, dynamic_power


# -------------------
# Visualization
# -------------------

WIRE_COLOR_MAP = {1: "#ff0000", 2: "#ffa500", 3: "#adff2f", 4: "#00ff00"}
# Edge coloring
protocol_colors = {"SPI4": "green", "SPI3": "lime", "I2C": "orange", "UART": "red"}

def visualize_network(network: Network, title="Network Topology"):
    pos = {n.id: n.coordinates for n in network.nodes.values()}

    plt.figure(figsize=(6, 6))

    # Node coloring: blue = active, gray = failed
    node_colors = [
        "skyblue" if node.is_active else "lightgray"
        for node in network.nodes.values()
    ]
    nx.draw_networkx_nodes(network.graph, pos, node_size=600, node_color=node_colors)
    nx.draw_networkx_labels(network.graph, pos, font_weight="bold")

    # Edge drawing
    for (u, v), link in network.links.items():
        #color = WIRE_COLOR_MAP.get(link.wire_count, "black")
        color = protocol_colors.get(link.current_protocol, "gray")
        if link.is_active:
            # Parallel wires with color
            if link.wire_count == 1:
                nx.draw_networkx_edges(network.graph, pos, edgelist=[(u, v)], edge_color=color)
            else:
                p1, p2 = np.array(pos[u]), np.array(pos[v])
                direction = p2 - p1
                perp = np.array([-direction[1], direction[0]])
                perp = perp / np.linalg.norm(perp) * 0.01
                start_offset = -(link.wire_count - 1) / 2
                for i in range(link.wire_count):
                    #offset = perp * (start_offset + i)
                    offset = 0 #just show single line, no parallel
                    nx.draw_networkx_edges(
                        network.graph,
                        {u: p1 + offset, v: p2 + offset},
                        edgelist=[(u, v)],
                        edge_color=color
                    )
        else:
            # Failed link = dashed red
            nx.draw_networkx_edges(
                network.graph, pos, edgelist=[(u, v)], style="dashed", edge_color="red"
            )

    plt.title(title)
    plt.axis("off")
    plt.show()






# ######################
# #   RUNNING TESTS     #
# ######################
cfg = SimulationConfig(
   topology="torus",
   nodes=9,
   rows=3,
   cols=3,
   wires_per_link=4,
   link_failure_probability=0.3,
   link_failure_mode="fail-on-all",
   BACKUP_PROTOCOLS=["SPI4","SPI3","SPI2","UART"],
   fault_mode="uniform",  # "uniform", "edges", "clustered"
   cluster_fail_multiplier=10.0,
   edge_fail_multiplier=10.0,
   cluster_size=1,  # for clustered fault mode
   repartitioning_strategy="none",  # "none", "coarse", "fine"
   EDGE_WIRE_INCREASE=0
)

results, net = run_experiment(cfg, trials=100)

# --- Visualize a single network instance ---
#net = build_network(cfg)
#visualize_network(net, title="Mesh Network Test")
#net.simulate_faults(cfg, cfg.link_failure_mode)
visualize_network(net, title="Mesh Network Test")

# --- Print metrics ---
print(f"Power mean: {results['power_mean']:.6f} mW ± {results['power_std']:.6f}")
print(f"Latency mean: {results['avg_latency_mean']:.3f} µs ± {results['avg_latency_std']:.3f}")
print(f"Binary survival probability: {results['binary_survival_prob']:.2%}")
print(f"LCC fraction (mean): {results['lcc_fraction_mean']:.2%}")
print(f"Pairwise reachability (mean): {results['reachability_ratio_mean']:.2%}")
