from dataclasses import dataclass, field

@dataclass
class SimulationConfig:
    topology: str                    # "mesh", "ring", "star", "chain, torus"
    nodes: int = 9                   # total nodes (for ring/chain/star)
    rows: int = 3
    cols: int = 3
    wires_per_link: int = 2
    energy_per_bit_pj: float = 100
    latency_us: float = 1                # baseline latency per link in microseconds
    traffic_pattern: str = "uniform"
    node_failure_rate: float = 0.00
    link_failure_probability: float = 0.10
    fault_mode: str = "uniform" # "uniform", "edges", "clustered"
    cluster_size: int = 1          # for clustered fault mode
    cluster_fail_multiplier: float = 1.0  # multiplier for cluster size
    edge_fail_multiplier: float = 1.0  # multiplier for edge faults
    baseline_wire_count: int = 2
    latency_scaling_mode: str = "inverse"
    link_failure_mode: str = "fail-on-any"
    latency_tolerance_us: float = 1000.0
    power_budget: float = 100.0
    power_per_node_mw: float = 1.0
    power_per_wire_mw: float = 0.7
    AREA_NODE: float = 1.0      # mm² per node baseline
    AREA_WIRE: float = 0.05     # mm² per wire/pad overhead
    memory_per_node_kb: int = 32       # baseline memory per node
    repartitioning_strategy: str = "none"  # "none", "coarse", "fine"
    clock_frequency: int = 10e6
    BACKUP_PROTOCOLS: list = field(default_factory=lambda: ["SPI4", "SPI3", "I2C", "UART"])
    EDGE_WIRE_INCREASE: int = 0  # Default: 0; add up to N extra wires specifically to edge links