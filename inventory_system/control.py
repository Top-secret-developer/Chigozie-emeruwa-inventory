import math


def economic_order_quantity(annual_demand: float, order_cost: float, holding_cost_rate: float, unit_cost: float) -> float:
    """Compute EOQ for a continuous review system."""
    if annual_demand <= 0 or order_cost <= 0 or holding_cost_rate <= 0 or unit_cost <= 0:
        return 0.0
    holding_cost = unit_cost * holding_cost_rate
    return math.sqrt((2.0 * annual_demand * order_cost) / holding_cost)


def safety_stock(std_dev_demand: float, lead_time_days: float, z_score: float = 1.65) -> float:
    """Calculate safety stock using demand uncertainty and lead time."""
    if std_dev_demand <= 0 or lead_time_days <= 0:
        return 0.0
    return z_score * std_dev_demand * math.sqrt(lead_time_days)


def reorder_point(daily_demand: float, lead_time_days: float, safety_stock_level: float) -> float:
    """Calculate reorder point including safety stock."""
    if daily_demand < 0 or lead_time_days < 0:
        return safety_stock_level
    return daily_demand * lead_time_days + safety_stock_level


def reorder_quantity(current_stock: int, target_level: float, min_order: int = 1) -> int:
    """Compute order quantity required to raise stock to a target level."""
    required = max(int(round(target_level - current_stock)), 0)
    return max(required, min_order) if required > 0 else 0
