import networkx as nx
from network import Network 

def dynamic_backup(network: Network):
    """
    Assign backup nodes for nodes with only 1 live link.
    """
    for node in network.nodes.values(): #for every node in the network
        if not node.is_active or node.is_backup: #if the node is dead or a backup
            continue #skip it

        # Count active links
        active_links = [
            key for key in network.links
            if node.id in key and network.links[key].is_active
            ]
        if len(active_links) == 1:
            # Find nearest candidate
            active_graph = nx.Graph(
                [(u, v) for u, v, data in network.graph.edges(data=True) if data['active']]
            )
            candidates = [
                n for n in network.nodes.values()
                if n.is_active and n.is_backup and n.id != node.id
            ]
            if not candidates:
                continue

            # Choose nearest
            min_dist = float("inf")
            backup_node = None
            for cand in candidates:
                try:
                    dist = nx.shortest_path_length(active_graph, source=node.id, target=cand.id)
                    if dist < min_dist:
                        min_dist = dist
                        backup_node = cand
                except nx.NetworkXNoPath:
                    continue

            if backup_node:
                backup_node.is_backup = True
                backup_node.primary_id = node.id

def get_logical_graph(network: Network) -> nx.Graph:
    """
    Returns a graph where backups count as their primary nodes.
    """
    G = nx.Graph()
    for node in network.nodes.values():
        if node.is_active or node.is_backup:
            logical_ids = {node.id}
            if node.is_backup and node.primary_id is not None:
                logical_ids.add(node.primary_id)
            for lid in logical_ids:
                G.add_node(lid)
    for (u, v), link in network.links.items():
        if link.is_active:
            u_node = network.nodes[u]
            v_node = network.nodes[v]
            # Connect all logical IDs
            u_ids = {u} | ({u_node.primary_id} if u_node.is_backup else set())
            v_ids = {v} | ({v_node.primary_id} if v_node.is_backup else set())
            for ui in u_ids:
                for vi in v_ids:
                    if ui != vi:
                        G.add_edge(ui, vi)
    return G
