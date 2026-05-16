import random
from typing import List, Tuple
from .control import reorder_point, reorder_quantity, safety_stock
from .database import create_purchase_order, receive_orders, record_event, update_stock, get_item
from .models import InventoryItem, InventoryPolicy, SimulationResult


def generate_random_demand(periods: int, base_demand: int, volatility: float) -> List[int]:
    return [max(0, int(round(random.gauss(base_demand, base_demand * volatility)))) for _ in range(periods)]


def generate_lead_times(periods: int, base_lead: int, variability: float) -> List[int]:
    return [max(1, int(round(random.gauss(base_lead, base_lead * variability)))) for _ in range(periods)]


def initialize_policy(item: InventoryItem, std_dev_demand: float, service_level_z: float = 1.65) -> InventoryPolicy:
    order_quantity = int(round(safety_stock(std_dev_demand, item.lead_time_days, service_level_z) + item.annual_demand / 12))
    safety = safety_stock(std_dev_demand, item.lead_time_days, service_level_z)
    reorder = reorder_point(item.annual_demand / 365.0, item.lead_time_days, safety)
    return InventoryPolicy(order_quantity=order_quantity, reorder_point=reorder, safety_stock=safety, lead_time_days=item.lead_time_days)


def simulate_inventory(conn, item_code: str, demand_pattern: List[int], lead_time_pattern: List[int], initial_stock: int, review_period: int = 1) -> SimulationResult:
    item = get_item(conn, item_code)
    if item is None:
        raise ValueError(f'Item {item_code} not found')

    current_stock = initial_stock
    item.current_stock = current_stock
    update_stock(conn, item_code, current_stock)

    std_dev = max(1.0, sum((d - (sum(demand_pattern) / len(demand_pattern))) ** 2 for d in demand_pattern) / len(demand_pattern)) ** 0.5
    policy = initialize_policy(item, std_dev)
    results = []
    total_stockouts = 0
    sum_inventory = 0
    total_demand = 0
    orders_placed = 0
    order_quantities = []
    pending_orders = []

    for day in range(len(demand_pattern)):
        demand = demand_pattern[day]
        total_demand += demand

        # receive any due purchase orders
        arrivals = receive_orders(conn, day)
        for order in arrivals:
            current_stock += order.quantity
            record_event(conn, type('obj', (), {'event_day': day, 'item_code': item_code, 'quantity': order.quantity, 'event_type': 'receipt', 'note': f'Order {order.order_id} received'}))

        # fulfill demand
        if current_stock >= demand:
            current_stock -= demand
            shortfall = 0
        else:
            shortfall = demand - current_stock
            total_stockouts += shortfall
            current_stock = 0
        record_event(conn, type('obj', (), {'event_day': day, 'item_code': item_code, 'quantity': demand, 'event_type': 'demand', 'note': f'Fulfilled {demand - shortfall}, stockout {shortfall}'}))

        sum_inventory += current_stock

        # review inventory and place order if below reorder point
        if day % review_period == 0 and current_stock <= policy.reorder_point:
            order_qty = reorder_quantity(current_stock, policy.order_quantity)
            if order_qty > 0:
                arrival_day = day + lead_time_pattern[day]
                order_id = create_purchase_order(conn, type('obj', (), {
                    'order_id': None,
                    'item_code': item_code,
                    'quantity': order_qty,
                    'order_day': day,
                    'arrival_day': arrival_day,
                    'status': 'open'
                }))
                orders_placed += 1
                order_quantities.append(order_qty)
                record_event(conn, type('obj', (), {'event_day': day, 'item_code': item_code, 'quantity': order_qty, 'event_type': 'order', 'note': f'Placed order {order_id} arriving day {arrival_day}'}))

        results.append({
            'day': day,
            'demand': demand,
            'stock': current_stock,
            'reorder_point': policy.reorder_point,
            'order_quantity': policy.order_quantity,
        })

    average_inventory = sum_inventory / len(demand_pattern)
    fill_rate = max(0.0, 1.0 - total_stockouts / total_demand) if total_demand else 1.0
    service_level = max(0.0, 1.0 - total_stockouts / total_demand) if total_demand else 1.0

    return SimulationResult(
        total_periods=len(demand_pattern),
        total_demand=total_demand,
        total_stockouts=total_stockouts,
        fill_rate=fill_rate,
        service_level=service_level,
        average_inventory=average_inventory,
        orders_placed=orders_placed,
        average_order_quantity=(sum(order_quantities) / len(order_quantities)) if order_quantities else 0,
        cycle_inventory=average_inventory / 2,
        results_by_period=results,
    )
