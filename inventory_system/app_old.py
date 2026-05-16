import sqlite3
import os
from flask import Flask, render_template, jsonify, request, g
from inventory_system.database import init_db, add_item, get_item, get_all_items
from inventory_system.models import InventoryItem
from inventory_system.forecast import forecast_demand, forecast_next
from inventory_system.control import economic_order_quantity, safety_stock, reorder_point
from inventory_system.simulation import generate_random_demand, generate_lead_times, simulate_inventory

app = Flask(__name__, template_folder='templates')

# Database path
DB_PATH = 'inventory.db'

# Initialize database file if it doesn't exist
if not os.path.exists(DB_PATH):
    conn = init_db(DB_PATH)
    # Add sample items
    SAMPLE_ITEMS = [
        {
            'item_code': 'RAW-001',
            'description': 'Raw material batch',
            'unit_cost': 25.0,
            'annual_demand': 12000.0,
            'holding_cost_rate': 0.25,
            'order_cost': 150.0,
            'lead_time_days': 7.0,
            'current_stock': 500,
        },
        {
            'item_code': 'RAW-002',
            'description': 'Component assembly',
            'unit_cost': 50.0,
            'annual_demand': 6000.0,
            'holding_cost_rate': 0.20,
            'order_cost': 200.0,
            'lead_time_days': 10.0,
            'current_stock': 300,
        },
        {
            'item_code': 'RAW-003',
            'description': 'Packaging material',
            'unit_cost': 5.0,
            'annual_demand': 24000.0,
            'holding_cost_rate': 0.30,
            'order_cost': 100.0,
            'lead_time_days': 5.0,
            'current_stock': 2000,
        }
    ]
    
    for item_data in SAMPLE_ITEMS:
        item = InventoryItem(**item_data)
        item.order_quantity = int(round(economic_order_quantity(
            item.annual_demand, item.order_cost, item.holding_cost_rate, item.unit_cost
        )))
        item.safety_stock = round(safety_stock(std_dev_demand=30.0, lead_time_days=item.lead_time_days), 1)
        item.reorder_point = round(reorder_point(
            item.annual_demand / 365.0, item.lead_time_days, item.safety_stock
        ), 1)
        add_item(conn, item)
    conn.close()

def get_db():
    """Get database connection for current request"""
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH, check_same_thread=False)
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/items')
def get_inventory_items():
    db = get_db()
    items = get_all_items(db)
    return jsonify([{
        'item_code': item.item_code,
        'description': item.description,
        'unit_cost': item.unit_cost,
        'current_stock': item.current_stock,
        'order_quantity': item.order_quantity,
        'safety_stock': item.safety_stock,
        'reorder_point': item.reorder_point,
    } for item in items])


@app.route('/api/item/<item_code>')
def get_item_details(item_code):
    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    
    # Generate demand simulation
    demand_history = generate_random_demand(periods=30, base_demand=int(item.annual_demand/365), volatility=0.25)
    lead_times = generate_lead_times(periods=30, base_lead=int(item.lead_time_days), variability=0.2)
    
    # Forecast
    forecast = forecast_next(demand_history[-5:], method='moving_average', window=3)
    demand_forecast = forecast_demand(demand_history, periods=7, method='exponential_smoothing', alpha=0.2)
    
    # Simulate
    result = simulate_inventory(db, item_code, demand_history, lead_times, initial_stock=item.current_stock)
    
    return jsonify({
        'item_code': item.item_code,
        'description': item.description,
        'unit_cost': item.unit_cost,
        'annual_demand': item.annual_demand,
        'current_stock': item.current_stock,
        'order_quantity': item.order_quantity,
        'safety_stock': item.safety_stock,
        'reorder_point': item.reorder_point,
        'lead_time_days': item.lead_time_days,
        'next_forecast': round(forecast, 1),
        'demand_forecast': [round(v, 1) for v in demand_forecast],
        'simulation': {
            'total_periods': result.total_periods,
            'total_demand': result.total_demand,
            'stockouts': result.total_stockouts,
            'fill_rate': round(result.fill_rate, 3),
            'service_level': round(result.service_level, 3),
            'avg_inventory': round(result.average_inventory, 1),
            'orders_placed': result.orders_placed,
        }
    })


@app.route('/api/dashboard')
def dashboard():
    db = get_db()
    items = get_all_items(db)
    total_items = len(items)
    total_stock = sum(item.current_stock for item in items)
    low_stock = sum(1 for item in items if item.current_stock < item.safety_stock)
    
    return jsonify({
        'total_items': total_items,
        'total_stock': total_stock,
        'low_stock_count': low_stock,
        'items': [{
            'item_code': item.item_code,
            'description': item.description,
            'current_stock': item.current_stock,
            'reorder_point': item.reorder_point,
            'safety_stock': item.safety_stock,
            'status': 'Low Stock' if item.current_stock < item.reorder_point else 'Normal'
        } for item in items]
    })


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
