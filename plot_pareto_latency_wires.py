import pandas as pd
import numpy as np
import plotly.graph_objects as go

# --- Load CSV ---
data = pd.read_csv('C:/Users/tje4vpm/Desktop/2026 DATE Fault Tolerance Python/8_20_26 PYfaultTolerance/8_20_26 PYfaultTolerance/2026 DATE Fault Tolerance Python/Python Fault Tolerant DistComp_9_4_25/results/data/latency_vs_topology.csv')

# --- Compute total wires per topology ---
num_links_map = {'chain': 15, 'star': 16, 'ring': 16, 'mesh': 24, 'torus': 32}
data['total_wires'] = data.apply(lambda row: row['wires_per_link'] * num_links_map[row['topology']], axis=1)

# --- Filter by survival probability ---
data = data[data['binary_survival_prob'] >= 0.1]

# --- Optional: remove specific lines ---
remove_lines = [('chain',1), ('star',1), ('chain',2), ('star',2)]
for top, w in remove_lines:
    data = data[~((data['topology']==top) & (data['wires_per_link']==w))]

# --- Compute 2D Pareto front for each link_failure_prob slice ---
pareto_points = []
for fp in sorted(data['link_failure_prob'].unique()):
    slice_ = data[data['link_failure_prob']==fp]
    slice_ = slice_.sort_values(['avg_latency_us','total_wires'])
    pareto_mask = np.ones(len(slice_), dtype=bool)
    for i, row_i in enumerate(slice_.itertuples()):
        for j, row_j in enumerate(slice_.itertuples()):
            if i==j: continue
            if row_j.avg_latency_us <= row_i.avg_latency_us and row_j.total_wires <= row_i.total_wires:
                if row_j.avg_latency_us < row_i.avg_latency_us or row_j.total_wires < row_i.total_wires:
                    pareto_mask[i] = False
                    break
    pareto_points.append(slice_[pareto_mask])
pareto_df = pd.concat(pareto_points)

# --- 3D scatter plot ---
fig = go.Figure()

for topology in pareto_df['topology'].unique():
    for w in pareto_df['wires_per_link'].unique():
        df_sub = pareto_df[(pareto_df['topology']==topology) & (pareto_df['wires_per_link']==w)]
        if df_sub.empty: continue
        fig.add_trace(go.Scatter3d(
            x=df_sub['total_wires'],
            y=df_sub['avg_latency_us'],
            z=df_sub['link_failure_prob'],
            mode='markers',
            name=f"{topology}, wires={w}",
            marker=dict(size=6)
        ))

fig.update_layout(
    scene=dict(
        xaxis_title='Total Wires in Network',
        yaxis_title='Average Latency (us)',
        zaxis_title='Link Failure Probability',
    ),
    title='3D Pareto: Latency & Wire Count vs Link Failure',
)
fig.write_html("pareto_3d.html")
print("3D Pareto plot saved to pareto_3d.html")

