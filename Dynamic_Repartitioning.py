import networkx as nx
import numpy as np
import matplotlib.pyplot as plt
import random

# ------------- Task Model -------------

class Task:
    def __init__(self, name, memory_kb, order): # order is position in task graph
        self.name = name
        self.memory_kb = memory_kb
        self.order = order
        self.assigned_node = None

# Default simple CNN task list (linear dependency)
DEFAULT_TASKS = [ 
    Task("Conv1", 10, 0), #0th task with 10KB memory required
    Task("ReLU1", 2, 1),  #1st task with 2KB memory required
    Task("Conv2", 15, 2),
    Task("ReLU2", 2, 3),
    Task("Conv3", 15, 4),
    Task("ReLU3", 2, 5),
    Task("Conv4", 15, 6),
    Task("ReLU4", 2, 7),
    Task("FC", 8, 8),
    Task("Softmax", 1, 9),
]

# ----------- Network Setup ------------

def build_mesh():
    G = nx.grid_2d_graph(5, 5)  # 25 nodes, positions are (row, col)
    mapping = {(r, c): r * 5 + c for r, c in G.nodes()}
    G = nx.relabel_nodes(G, mapping)

    for n in G.nodes:
        G.nodes[n]['memory_kb'] = 16 #each node has 16KB memory
        G.nodes[n]['available_kb'] = 16 #all memory free initially
        G.nodes[n]['active'] = True  # nodes never fail here
    for u, v in G.edges:
        G.edges[u, v]['active'] = True # all links start active
        G.edges[u, v]['wire_count'] = 2 # 2 wires per link
        G.edges[u, v]['latency_us'] = 1 # baseline latency to send a bit over this link
        G.edges[u, v]['energy_per_bit_pj'] = 100 # 100 pJ/bit energy
    return G

# --------- Fault Injection ----------

def inject_single_link_fault(G):
    active_edges = [(u,v) for u,v in G.edges if G.edges[u,v]['active']] # only consider active edges
    if active_edges:
        fail_edge = random.choice(active_edges) # randomly pick one active edge to fail
        G.edges[fail_edge]['active'] = False # mark it as failed
        print(f"[FAULT] Injected link failure at edge {fail_edge}")
        return fail_edge
    return None

# --------- Task Assignment -----------

def assign_tasks_initial(G, tasks):
    node_order = sorted(G.nodes)
    for task in tasks:
        assigned = False
        for n in node_order:
            if G.nodes[n]['active'] and G.nodes[n]['available_kb'] >= task.memory_kb:
                task.assigned_node = n
                G.nodes[n]['available_kb'] -= task.memory_kb
                assigned = True
                break
        if not assigned:
            print(f"[WARN] Could not assign task {task.name} due to memory constraints")

    print("[INFO] Initial task assignments:")
    for t in tasks:
        print(f"  {t.name} -> Node {t.assigned_node}")

# ------- Debug Memory State -----------

def print_memory_state(G):
    print("Current node memory state:")
    for n in sorted(G.nodes):
        print(f" Node {n}: total {G.nodes[n]['memory_kb']} KB, "
              f"available {G.nodes[n]['available_kb']} KB")

# ------- Dynamic Repartitioning -----------

def find_reassignment(G, affected_node, tasks):
    tasks_to_migrate = [t for t in tasks if t.assigned_node == affected_node]
    if not tasks_to_migrate:
        print(f"[DEBUG] No tasks to migrate from node {affected_node}")
        return 0.0, 0.0

    print(f"[DEBUG] Tasks to migrate from node {affected_node}: {[t.name for t in tasks_to_migrate]}")
    print_memory_state(G)

    migration_latency_us = 0.0
    migration_energy_j = 0.0

    active_nodes = [n for n, d in G.nodes(data=True) if d['active']]
    active_edges = [(u,v) for u,v,d in G.edges(data=True) if d['active']]
    H = G.edge_subgraph(active_edges).copy()

    for task in tasks_to_migrate:
        candidates = [n for n in active_nodes if G.nodes[n]['available_kb'] >= task.memory_kb and n != affected_node]
        print(f"[DEBUG] Candidate nodes for {task.name} (need {task.memory_kb} KB): {candidates}")

        if not candidates:
            print(f"[FAIL] No nodes with enough memory to migrate {task.name}")
            continue

        lengths = {}
        for c in candidates:
            try:
                path = nx.shortest_path(H, source=affected_node, target=c)
                length = len(path) - 1
                lengths[c] = length
                print(f"[PATH] {task.name}: Path {path} ({length} hops)")
            except nx.NetworkXNoPath:
                print(f"[DEBUG] No path to candidate node {c} for task {task.name}")

        if not lengths:
            print(f"[FAIL] No reachable node for migrating {task.name}")
            continue

        dest_node = min(lengths, key=lengths.get)
        hops = lengths[dest_node]

        latency_spike = hops * task.memory_kb * 0.1
        energy_cost = hops * task.memory_kb * 1e-9 + 1e-6 #(random overhead)

        migration_latency_us += latency_spike
        migration_energy_j += energy_cost


        # Free memory on the source node before migration
        G.nodes[affected_node]['available_kb'] += task.memory_kb

        task.assigned_node = dest_node
        G.nodes[dest_node]['available_kb'] -= task.memory_kb

        print(f"[MIGRATE] {task.name} from node {affected_node} to node {dest_node} ({hops} hops)")
        print_memory_state(G)

    return migration_latency_us, migration_energy_j

# --------- Detect nodes with damaged links -----------

def nodes_with_damaged_links(G, tasks):
    task_nodes = set(t.assigned_node for t in tasks if t.assigned_node is not None)
    damaged_nodes = set()
    for n in task_nodes:
        for nbr in G.neighbors(n):
            if not G.edges[n, nbr]['active']:
                damaged_nodes.add(n)
                break
    print(f"[DEBUG] Nodes with tasks & damaged links: {damaged_nodes}")
    return damaged_nodes

# --------- Latency-based Repartition Decision -----------

def needs_repartition(G, failed_edges, tasks, latency_threshold_us=2.0):
    """
    Check if network needs repartition after one or more link failures.
    failed_edges: list of (u, v) tuples
    """
    if not failed_edges:
        print("[DEBUG] No failed edges passed to needs_repartition")
        return False

    # Deactivate all failed edges temporarily
    for edge in failed_edges:
        if edge in G.edges:
            G.edges[edge]['active'] = False
    print(f"[DEBUG] Evaluating repartition need after failing edges {failed_edges}")

    # Work with only active edges
    active_edges = [(u, v) for u, v, d in G.edges(data=True) if d.get('active', True)]
    H = G.edge_subgraph(active_edges).copy()

    total_latency = 0.0
    count = 0

    for i in range(len(tasks) - 1):
        src_node = tasks[i].assigned_node
        dst_node = tasks[i + 1].assigned_node

        # Skip if either task isn't on an active node
        if not G.nodes[src_node]['active'] or not G.nodes[dst_node]['active']:
            continue

        try:
            path = nx.shortest_path(H, src_node, dst_node)
            path_length = len(path) - 1
            print(f"[PATH] {tasks[i].name} -> {tasks[i+1].name}: path {path} ({path_length} hops)")
        except nx.NetworkXNoPath:
            print(f"[FAIL] No path between {tasks[i].name} (node {src_node}) and {tasks[i+1].name} (node {dst_node})")
            return True  # Immediate trigger if disconnected

        link_latency_us = 1.0
        latency = path_length * link_latency_us
        total_latency += latency
        count += 1

    if count == 0:
        print("[DEBUG] No valid task communication pairs to evaluate latency")
        return False

    avg_latency = total_latency / count
    print(f"[DEBUG] Average latency after failure: {avg_latency:.2f} us (threshold {latency_threshold_us} us)")

    return avg_latency > latency_threshold_us


# --------- Visualization -----------

def visualize(G, tasks, title):
    pos = {n: (n % 5, 2 - (n // 5)) for n in G.nodes}  # grid layout
    plt.figure(figsize=(6,6))
    node_colors = []
    for n in G.nodes:
        if not G.nodes[n]['active']:
            node_colors.append('lightgray')
        elif any(t.assigned_node == n for t in tasks):
            node_colors.append('skyblue')
        else:
            node_colors.append('white')

    nx.draw(G, pos, with_labels=True, node_color=node_colors, node_size=600, font_weight='bold')

    active_edges = [(u,v) for u,v,d in G.edges(data=True) if d['active']]
    inactive_edges = [(u,v) for u,v,d in G.edges(data=True) if not d['active']]
    edge_labels = {(u,v): "X" if not d['active'] else "" for u,v,d in G.edges(data=True)}
    nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels)
    nx.draw_networkx_edges(G, pos, edgelist=active_edges, edge_color='black', width=2)
    nx.draw_networkx_edges(G, pos, edgelist=inactive_edges, edge_color='red', style='dashed', width=2)

    plt.title(title)
    plt.axis('off')
    plt.show()

# --------- Main Simulation -----------

def main():
    random.seed(43)
    np.random.seed(43)

    G = build_mesh()
    tasks = [Task(t.name, t.memory_kb, t.order) for t in DEFAULT_TASKS]

    assign_tasks_initial(G, tasks)
    visualize(G, tasks, "Initial Task Assignment")

    faults = []
    faults.append(inject_single_link_fault(G))
    faults.append(inject_single_link_fault(G))
    faults.append(inject_single_link_fault(G))
    faults.append(inject_single_link_fault(G))
    faults.append(inject_single_link_fault(G))
    faults.append(inject_single_link_fault(G))
    faults.append(inject_single_link_fault(G))

    visualize(G, tasks, "After Link Fault Injection (before decision)")

    if needs_repartition(G, faults, tasks, latency_threshold_us=1.2):
        print("[ACTION] Repartitioning required!")
        damaged_link_nodes = nodes_with_damaged_links(G, tasks)
        migration_latency, migration_energy = 0.0, 0.0

        active_edges = [(u,v) for u,v,d in G.edges(data=True) if d['active']]
        H = G.edge_subgraph(active_edges).copy()

        for node in damaged_link_nodes:
            tasks_on_node = [t for t in tasks if t.assigned_node == node]
            should_migrate = False

            for task in tasks_on_node:
                neighbors = []
                if task.order > 0:
                    neighbors.append(tasks[task.order - 1])
                if task.order < len(tasks) - 1:
                    neighbors.append(tasks[task.order + 1])

                for nbr in neighbors:
                    if nbr.assigned_node is None:
                        continue
                    try:
                        path = nx.shortest_path(H, node, nbr.assigned_node)
                        hops = len(path) - 1
                        if hops > 3:  # LATENCY LIMIT HERE
                            print(f"[CHECK] Task {task.name} has {hops} hops to neighbor {nbr.name} — too far")
                            should_migrate = True
                            break
                    except nx.NetworkXNoPath:
                        print(f"[CHECK] No path from {task.name} to neighbor {nbr.name} — migration needed")
                        should_migrate = True
                        break

                if should_migrate:
                    break

            if should_migrate:
                print(f"[DECIDE] Node {node} should migrate its task(s)")
                lat, eng = find_reassignment(G, node, tasks)
                migration_latency += lat
                migration_energy += eng
            else:
                print(f"[DECIDE] Node {node} retains its task(s)")

        print(f"[RESULT] Total migration latency spike: {migration_latency:.2f} us")
        print(f"[RESULT] Total migration energy overhead: {migration_energy*1e6:.2f} uJ")
    else:
        print("[ACTION] Routing update sufficient; no repartitioning needed.")

    visualize(G, tasks, "After Migration or Routing Update")

if __name__ == "__main__":
    main()
