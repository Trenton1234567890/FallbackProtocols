import networkx as nx
from models import Network, Node
from config import SimulationConfig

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
            energy_per_bit_pj=cfg.energy_per_bit_pj,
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
                        energy_per_bit_pj=cfg.energy_per_bit_pj,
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
                     energy_per_bit_pj=cfg.energy_per_bit_pj,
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
                     energy_per_bit_pj=cfg.energy_per_bit_pj,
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
                     energy_per_bit_pj=cfg.energy_per_bit_pj,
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

