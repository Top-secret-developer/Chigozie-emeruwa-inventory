import argparse
from inventory_system.database import init_db, add_item, get_item
from inventory_system.models import InventoryItem
from inventory_system.forecast import forecast_demand, forecast_next
from inventory_system.control import economic_order_quantity, safety_stock, reorder_point
from inventory_system.simulation import generate_random_demand, generate_lead_times, simulate_inventory


def build_sample_item() -> InventoryItem:
    return InventoryItem(
        item_code='RAW-001',
        description='Raw material batch',
        unit_cost=25.0,
        annual_demand=12000.0,
        holding_cost_rate=0.25,
        order_cost=150.0,
        lead_time_days=7.0,
        current_stock=500,
    )


def run_demo(db_path: str = ':memory:') -> None:
    conn = init_db(db_path)
    item = build_sample_item()
    item.order_quantity = int(round(economic_order_quantity(item.annual_demand, item.order_cost, item.holding_cost_rate, item.unit_cost)))
    item.safety_stock = round(safety_stock(std_dev_demand=30.0, lead_time_days=item.lead_time_days), 1)
    item.reorder_point = round(reorder_point(item.annual_demand / 365.0, item.lead_time_days, item.safety_stock), 1)
    add_item(conn, item)

    demand_history = generate_random_demand(periods=30, base_demand=300, volatility=0.25)
    lead_times = generate_lead_times(periods=30, base_lead=int(item.lead_time_days), variability=0.2)

    forecast = forecast_next(demand_history[-5:], method='moving_average', window=3)
    demand_forecast = forecast_demand(demand_history, periods=7, method='exponential_smoothing', alpha=0.2)

    result = simulate_inventory(conn, item.item_code, demand_history, lead_times, initial_stock=item.current_stock)

    print('=== Inventory Management Prototype Demo ===')
    print(f'Item: {item.item_code} - {item.description}')
    print(f'EOQ: {item.order_quantity}')
    print(f'Safety stock: {item.safety_stock}')
    print(f'Reorder point: {item.reorder_point}')
    print(f'Forecast next period demand: {forecast:.1f}')
    print(f'7-day demand forecast: {[round(v, 1) for v in demand_forecast]}')
    print('--- Simulation results ---')
    print(f'Total periods: {result.total_periods}')
    print(f'Total demand: {result.total_demand}')
    print(f'Stockouts: {result.total_stockouts}')
    print(f'Fill rate: {result.fill_rate:.3f}')
    print(f'Service level: {result.service_level:.3f}')
    print(f'Average inventory: {result.average_inventory:.1f}')
    print(f'Orders placed: {result.orders_placed}')


def parse_args():
    parser = argparse.ArgumentParser(description='Inventory Management Prototype')
    parser.add_argument('--db', default='inventory.db', help='SQLite database file path')
    return parser.parse_args()


def main():
    args = parse_args()
    run_demo(args.db)


if __name__ == '__main__':
    main()
