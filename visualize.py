import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from network import Network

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
