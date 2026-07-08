from dataclasses import dataclass
from typing import List, Optional

@dataclass
class InventoryItem:
    item_code: str
    description: str
    unit_cost: float
    annual_demand: float
    holding_cost_rate: float
    order_cost: float
    lead_time_days: float
    safety_stock: float = 0.0
    reorder_point: float = 0.0
    order_quantity: float = 0.0
    current_stock: int = 0

@dataclass
class PurchaseOrder:
    order_id: int
    item_code: str
    quantity: int
    order_day: int
    arrival_day: Optional[int]
    status: str

@dataclass
class InventoryEvent:
    event_day: int
    item_code: str
    quantity: int
    event_type: str
    note: Optional[str] = None

@dataclass
class ForecastResult:
    method: str
    forecasted_values: List[float]
    parameters: dict

@dataclass
class SimulationResult:
    total_periods: int
    total_demand: int
    total_stockouts: int
    fill_rate: float
    service_level: float
    average_inventory: float
    orders_placed: int
    average_order_quantity: float
    cycle_inventory: float
    results_by_period: List[dict]

@dataclass
class InventoryPolicy:
    order_quantity: int
    reorder_point: float
    safety_stock: float
    lead_time_days: float
    review_period: int = 1


@dataclass
class Supplier:
    supplier_id: int
    supplier_name: str
    contact_person: str = ''
    phone: str = ''
    email: str = ''
    address: str = ''
    lead_time_avg: int = 0
    reliability_score: float = 0.0


@dataclass
class StockAlert:
    alert_id: int
    item_code: str
    alert_type: str  # 'CRITICAL', 'WARNING', 'LOW_STOCK'
    message: str
    created_at: str
    is_resolved: bool = False


@dataclass
class ABCAnalysis:
    item_code: str
    description: str
    annual_value: float
    percentage_of_total: float
    category: str  # 'A', 'B', 'C'
