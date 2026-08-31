import networkx as nx
import random
from nodes import Node, Link

class Network:
    def __init__(self):
        self.nodes = {}  # {id: Node}
        self.links = {}  # {(u,v): Link}
        self.graph = nx.Graph()

    def add_node(self, node: Node):
        self.nodes[node.id] = node
        self.graph.add_node(node.id, coords=node.coordinates, active=node.is_active)

    def add_link(self, node_a: int, node_b: int, **kwargs):
        key = tuple(sorted((node_a, node_b)))
        link = Link(node_a=node_a, node_b=node_b, **kwargs)
        link.live_wire_count = link.wire_count
        self.links[key] = link
        self.graph.add_edge(*key,
                            wire_count=link.wire_count,
                            bandwidth=link.bandwidth_mbps,
                            latency=link.latency_us,
                            active=link.is_active)

    def simulate_faults(self, cfg):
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

        # Link failures
        for key, link in self.links.items():
            if not link.is_active:
                continue
            u, v = key
            failure_prob = link.link_failure_probability
            failed_wires = sum(random.random() < failure_prob for _ in range(link.wire_count))
            link.live_wire_count = link.wire_count - failed_wires

            if cfg.link_failure_mode == "fail-on-any":
                link.is_active = (failed_wires == 0)
            elif cfg.link_failure_mode == "fail-on-all":
                link.is_active = (link.live_wire_count > 0)
            self.graph.edges[key]['active'] = link.is_active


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