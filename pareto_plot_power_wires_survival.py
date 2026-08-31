
import pandas as pd
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# Load your CSV
df = pd.read_csv('C:/Users/tje4vpm/Desktop/2026 DATE Fault Tolerance Python/8_20_26 PYfaultTolerance/8_20_26 PYfaultTolerance/2026 DATE Fault Tolerance Python/Python Fault Tolerant DistComp_9_4_25/results/data/power_vs_topology4x4.csv')

x = df['wires_per_link']
y = df['link_failure_prob']
z = df['power_mean']

topologies = df['topology'].unique()
markers = ['o', '^', 's', 'x', '*']  # extend if needed
step = 5  # plot marker every 3 points

fig = plt.figure(figsize=(10,7))
ax = fig.add_subplot(111, projection='3d')

for topo, marker in zip(topologies, markers):
    subset = df[df['topology'] == topo]
    
    # Plot all points with color only
    ax.scatter(subset['wires_per_link']*.18, 
               subset['link_failure_prob'], 
               subset['power_mean'], 
               c=subset['binary_survival_prob'], 
               cmap='viridis', s=40, alpha=0.6)
    
    # Overlay fewer points with shapes
    ax.scatter(subset['wires_per_link'][::step]*.18, 
               subset['link_failure_prob'][::step], 
               subset['power_mean'][::step], 
               c=subset['binary_survival_prob'][::step], 
               cmap='viridis', s=80, marker=marker,
               edgecolor='k', label=topo)

# Labels
ax.set_xlabel('Area to Accomodate Wires per Link')
ax.set_ylabel('Wire Failure Probability')
ax.set_zlabel('Power Mean (mW)')

# Colorbar for survivability
sc = ax.scatter([], [], [], c=[], cmap='viridis')  # dummy for colorbar
cbar = plt.colorbar(sc)
cbar.set_label('Binary Survivability Probability')

ax.legend(title='Topology')
plt.title('3D Plot: Power vs Link Failure vs Topology')
plt.show()
