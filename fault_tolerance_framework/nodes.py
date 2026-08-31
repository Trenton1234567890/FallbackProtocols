from dataclasses import dataclass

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
    energy_per_bit_pj: float = 100.0
    latency_us: float = 1.0 # baseline latency to send a bit over this link
    link_failure_probability: float = 0.00
    is_active: bool = True
    live_wire_count: int = 0
    current_protocol: str = "SPI4"  # Updated after faults