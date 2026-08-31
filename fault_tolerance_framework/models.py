from dataclasses import dataclass, field
from pickle import FALSE
import networkx as nx
import random
from config import SimulationConfig

@dataclass
class Node:
    id: int
    pad_count: int = 9
    memory_kb: int = 32
    available_mem_kb: int = memory_kb
    power_usage_mw: float = 0.0
    coordinates: tuple = (0, 0)
    node_failure_rate: float = 0.00
    is_backup: bool = FALSE
    is_active: bool = True


@dataclass
class Link:
    node_a: int
    node_b: int
    type: str = 'SPI'
    wire_count: int = 1
    bandwidth_mbps: float = 10.0
    energy_per_bit_pj: float = 100.0
    latency_us: float = 1.0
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