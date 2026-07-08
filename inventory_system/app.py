import sqlite3
import os
import json
import numpy as np
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request, g
from inventory_system.database import (
    init_db,
    add_item,
    get_item,
    get_all_items,
    update_stock,
    record_event,
    get_recent_events,
    delete_item,
    add_supplier,
    get_all_suppliers,
    update_warehouse_stock,
    get_warehouse_stock,
    create_alert,
    get_active_alerts,
    resolve_alert,
)
from inventory_system.models import InventoryEvent, InventoryItem
from inventory_system.forecast import forecast_demand, forecast_next
from inventory_system.control import economic_order_quantity, safety_stock, reorder_point
from inventory_system.simulation import generate_random_demand, generate_lead_times, simulate_inventory

app = Flask(__name__, template_folder='templates')
app.config['JSON_SORT_KEYS'] = False

DB_PATH = 'inventory.db'

# Warehouses in the system
WAREHOUSES = {
    'WH-001': {'name': 'Primary Warehouse', 'location': 'New York', 'capacity': 50000},
    'WH-002': {'name': 'Distribution Center', 'location': 'Chicago', 'capacity': 30000},
    'WH-003': {'name': 'Regional Hub', 'location': 'Houston', 'capacity': 25000},
}

# Operational Scenarios
SCENARIOS = {
    'normal': {'demand_volatility': 0.15, 'lead_time_var': 0.1, 'description': 'Normal Operations'},
    'demand_surge': {'demand_volatility': 0.35, 'lead_time_var': 0.1, 'description': 'High Demand Period'},
    'supplier_delay': {'demand_volatility': 0.15, 'lead_time_var': 0.4, 'description': 'Supplier Delays'},
    'crisis': {'demand_volatility': 0.5, 'lead_time_var': 0.5, 'description': 'Supply Chain Crisis'},
}

def init_db_file():
    """Initialize database with sample data"""
    if not os.path.exists(DB_PATH):
        conn = init_db(DB_PATH)
        
        SAMPLE_ITEMS = [
            {
                'item_code': 'RM-STEEL-001',
                'description': 'Steel Coil - 2mm Thickness',
                'unit_cost': 450.0,
                'annual_demand': 48000.0,
                'holding_cost_rate': 0.22,
                'order_cost': 250.0,
                'lead_time_days': 14.0,
                'current_stock': 1200,
            },
            {
                'item_code': 'RM-PLASTIC-002',
                'description': 'High-Density Polyethylene Pellets',
                'unit_cost': 1.25,
                'annual_demand': 120000.0,
                'holding_cost_rate': 0.25,
                'order_cost': 180.0,
                'lead_time_days': 10.0,
                'current_stock': 8500,
            },
            {
                'item_code': 'RM-RUBBER-003',
                'description': 'Natural Rubber Compound',
                'unit_cost': 3.50,
                'annual_demand': 72000.0,
                'holding_cost_rate': 0.24,
                'order_cost': 200.0,
                'lead_time_days': 21.0,
                'current_stock': 2800,
            },
            {
                'item_code': 'COMP-BEARING-004',
                'description': 'Precision Ball Bearings',
                'unit_cost': 28.75,
                'annual_demand': 36000.0,
                'holding_cost_rate': 0.20,
                'order_cost': 300.0,
                'lead_time_days': 12.0,
                'current_stock': 900,
            },
            {
                'item_code': 'COMP-MOTOR-005',
                'description': 'Electric Motor Assembly 5kW',
                'unit_cost': 245.50,
                'annual_demand': 18000.0,
                'holding_cost_rate': 0.18,
                'order_cost': 400.0,
                'lead_time_days': 16.0,
                'current_stock': 280,
            },
            {
                'item_code': 'PKG-BOX-006',
                'description': 'Corrugated Shipping Boxes',
                'unit_cost': 0.85,
                'annual_demand': 240000.0,
                'holding_cost_rate': 0.30,
                'order_cost': 120.0,
                'lead_time_days': 7.0,
                'current_stock': 15000,
            },
        ]
        
        for item_data in SAMPLE_ITEMS:
            item = InventoryItem(**item_data)
            item.order_quantity = int(round(economic_order_quantity(
                item.annual_demand, item.order_cost, item.holding_cost_rate, item.unit_cost
            )))
            item.safety_stock = round(safety_stock(std_dev_demand=50.0, lead_time_days=item.lead_time_days), 1)
            item.reorder_point = round(reorder_point(
                item.annual_demand / 365.0, item.lead_time_days, item.safety_stock
            ), 1)
            add_item(conn, item)
        
        # Add sample suppliers
        SAMPLE_SUPPLIERS = [
            ('Global Steel Industries', 'John Smith', '+1-555-0101', 'john@globalsteel.com', 'Pittsburgh, PA'),
            ('Pacific Polymers Ltd', 'Sarah Chen', '+1-555-0102', 'sarah@pacificpolymers.com', 'Los Angeles, CA'),
            ('Natural Rubber Co', 'Miguel Santos', '+1-555-0103', 'miguel@naturalrubber.com', 'Houston, TX'),
            ('Precision Components Inc', 'Emma Wilson', '+1-555-0104', 'emma@precisioncomp.com', 'Chicago, IL'),
        ]
        
        for supplier_name, contact, phone, email, address in SAMPLE_SUPPLIERS:
            add_supplier(conn, supplier_name, contact, phone, email, address)
        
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

@app.route('/api/warehouses')
def get_warehouses():
    """Get all warehouse information"""
    return jsonify({
        'warehouses': [
            {
                'code': code,
                'name': info['name'],
                'location': info['location'],
                'capacity': info['capacity'],
                'utilization': np.random.randint(45, 85)
            }
            for code, info in WAREHOUSES.items()
        ]
    })

@app.route('/api/items')
def get_inventory_items():
    """Get all inventory items with analytics"""
    db = get_db()
    items = get_all_items(db)
    return jsonify([{
        'item_code': item.item_code,
        'description': item.description,
        'unit_cost': item.unit_cost,
        'annual_demand': item.annual_demand,
        'current_stock': item.current_stock,
        'order_quantity': item.order_quantity,
        'safety_stock': item.safety_stock,
        'reorder_point': item.reorder_point,
        'lead_time_days': item.lead_time_days,
        'holding_cost_rate': item.holding_cost_rate,
        'order_cost': item.order_cost,
        'status': 'CRITICAL' if item.current_stock < item.reorder_point else ('WARNING' if item.current_stock < item.reorder_point * 1.5 else 'NORMAL'),
        'stock_percentage': round((item.current_stock / (item.reorder_point * 3)) * 100, 1) if item.reorder_point > 0 else 0,
    } for item in items])

@app.route('/api/items', methods=['POST'])
def create_inventory_item():
    """Create or update an inventory item."""
    data = request.get_json(silent=True) or {}
    required_fields = [
        'item_code',
        'description',
        'unit_cost',
        'annual_demand',
        'holding_cost_rate',
        'order_cost',
        'lead_time_days',
        'current_stock',
    ]

    missing_fields = [field for field in required_fields if data.get(field) in (None, '')]
    if missing_fields:
        return jsonify({'error': f"Missing required fields: {', '.join(missing_fields)}"}), 400

    try:
        item = InventoryItem(
            item_code=str(data['item_code']).strip().upper(),
            description=str(data['description']).strip(),
            unit_cost=float(data['unit_cost']),
            annual_demand=float(data['annual_demand']),
            holding_cost_rate=float(data['holding_cost_rate']),
            order_cost=float(data['order_cost']),
            lead_time_days=float(data['lead_time_days']),
            current_stock=int(data['current_stock']),
        )
    except (TypeError, ValueError):
        return jsonify({'error': 'Please enter valid numbers for cost, demand, lead time, and stock.'}), 400

    if not item.item_code or not item.description:
        return jsonify({'error': 'Item code and description are required.'}), 400

    if any(value < 0 for value in [
        item.unit_cost,
        item.annual_demand,
        item.holding_cost_rate,
        item.order_cost,
        item.lead_time_days,
        item.current_stock,
    ]):
        return jsonify({'error': 'Numeric values cannot be negative.'}), 400

    item.order_quantity = int(round(economic_order_quantity(
        item.annual_demand,
        item.order_cost,
        item.holding_cost_rate,
        item.unit_cost,
    )))
    daily_demand = item.annual_demand / 365.0
    demand_std_dev = max(daily_demand * 0.25, 1.0)
    item.safety_stock = round(safety_stock(demand_std_dev, item.lead_time_days), 1)
    item.reorder_point = round(reorder_point(daily_demand, item.lead_time_days, item.safety_stock), 1)

    db = get_db()
    add_item(db, item)

    return jsonify({
        'message': 'Item saved successfully',
        'item': {
            'item_code': item.item_code,
            'description': item.description,
            'current_stock': item.current_stock,
            'order_quantity': item.order_quantity,
            'safety_stock': item.safety_stock,
            'reorder_point': item.reorder_point,
        },
    }), 201

@app.route('/api/item/<item_code>/stock', methods=['POST'])
def adjust_item_stock(item_code):
    """Receive or issue stock for an existing item."""
    data = request.get_json(silent=True) or {}
    movement_type = str(data.get('movement_type', '')).strip().lower()
    note = str(data.get('note', '')).strip()

    try:
        quantity = int(data.get('quantity', 0))
    except (TypeError, ValueError):
        return jsonify({'error': 'Quantity must be a whole number.'}), 400

    if movement_type not in {'receive', 'issue'}:
        return jsonify({'error': 'Movement type must be receive or issue.'}), 400
    if quantity <= 0:
        return jsonify({'error': 'Quantity must be greater than zero.'}), 400

    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404

    if movement_type == 'issue' and quantity > item.current_stock:
        return jsonify({'error': 'Cannot issue more than the current stock.'}), 400

    new_stock = item.current_stock + quantity if movement_type == 'receive' else item.current_stock - quantity
    update_stock(db, item.item_code, new_stock)
    record_event(db, InventoryEvent(
        event_day=int(datetime.now().timestamp()),
        item_code=item.item_code,
        quantity=quantity,
        event_type=movement_type,
        note=note or ('Stock received' if movement_type == 'receive' else 'Stock issued'),
    ))

    return jsonify({
        'message': 'Stock updated successfully',
        'item_code': item.item_code,
        'current_stock': new_stock,
    })

@app.route('/api/item/<item_code>', methods=['DELETE'])
def delete_inventory_item(item_code):
    """Delete an item and related movement records."""
    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404

    delete_item(db, item.item_code)
    return jsonify({'message': f'{item.item_code} deleted successfully'})

@app.route('/api/events')
def inventory_events():
    """Get recent stock movement records."""
    db = get_db()
    events = get_recent_events(db, limit=25)
    return jsonify({
        'events': [{
            'event_day': datetime.fromtimestamp(event.event_day).strftime('%Y-%m-%d %H:%M'),
            'item_code': event.item_code,
            'quantity': event.quantity,
            'event_type': event.event_type,
            'note': event.note,
        } for event in events]
    })

@app.route('/api/item/<item_code>')
def get_item_details(item_code):
    """Get detailed analytics for a specific item"""
    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    
    # Calculations
    daily_demand = item.annual_demand / 365.0
    ordering_cycles = item.annual_demand / item.order_quantity if item.order_quantity else 0
    total_inventory_cost = (item.order_quantity / 2 * item.unit_cost * item.holding_cost_rate) + (ordering_cycles * item.order_cost)
    holding_cost = (item.order_quantity / 2) * item.unit_cost * item.holding_cost_rate
    ordering_cost = ordering_cycles * item.order_cost
    
    # Generate demand history
    demand_history = generate_random_demand(periods=30, base_demand=int(daily_demand), volatility=0.25)
    lead_times = generate_lead_times(periods=30, base_lead=int(item.lead_time_days), variability=0.2)
    
    # Forecasting
    forecast = forecast_next(demand_history[-5:], method='moving_average', window=3)
    demand_forecast = forecast_demand(demand_history, periods=30, method='exponential_smoothing', alpha=0.2)
    
    # Simulation
    result = simulate_inventory(db, item_code, demand_history, lead_times, initial_stock=item.current_stock)
    
    # Calculate advanced metrics
    stock_turnover = item.annual_demand / ((item.current_stock + item.reorder_point) / 2)
    cycle_time = 365 / stock_turnover if stock_turnover > 0 else 0
    
    return jsonify({
        'item_code': item.item_code,
        'description': item.description,
        'unit_cost': item.unit_cost,
        'annual_demand': item.annual_demand,
        'daily_demand': round(daily_demand, 2),
        'current_stock': item.current_stock,
        'lead_time_days': item.lead_time_days,
        'calculations': {
            'eoq': item.order_quantity,
            'reorder_point': round(item.reorder_point, 2),
            'safety_stock': item.safety_stock,
            'total_inventory_cost': round(total_inventory_cost, 2),
            'holding_cost': round(holding_cost, 2),
            'ordering_cost': round(ordering_cost, 2),
            'stock_turnover': round(stock_turnover, 2),
            'cycle_time_days': round(cycle_time, 1),
        },
        'forecasting': {
            'next_period': round(forecast, 1),
            'forecast_30_days': [round(v, 1) for v in demand_forecast[:30]],
        },
        'simulation': {
            'total_periods': result.total_periods,
            'total_demand': result.total_demand,
            'stockouts': result.total_stockouts,
            'stockout_percentage': round((result.total_stockouts / result.total_demand * 100), 2) if result.total_demand > 0 else 0,
            'fill_rate': round(result.fill_rate * 100, 2),
            'service_level': round(result.service_level * 100, 2),
            'average_inventory': round(result.average_inventory, 1),
            'orders_placed': result.orders_placed,
            'inventory_days': round(result.average_inventory / daily_demand, 1) if daily_demand > 0 else 0,
        },
        'status': 'CRITICAL' if item.current_stock < item.reorder_point else ('WARNING' if item.current_stock < item.reorder_point * 1.5 else 'NORMAL'),
    })

@app.route('/api/dashboard')
def dashboard():
    """Get comprehensive dashboard data"""
    db = get_db()
    items = get_all_items(db)
    
    total_items = len(items)
    total_stock = sum(item.current_stock for item in items)
    total_value = sum(item.current_stock * item.unit_cost for item in items)
    critical_items = sum(1 for item in items if item.current_stock < item.reorder_point)
    
    # Calculate total annual demand
    total_annual_demand = sum(item.annual_demand for item in items)
    
    # Calculate average service level
    avg_service_level = 0
    for item in items:
        demand_history = generate_random_demand(periods=30, base_demand=int(item.annual_demand/365), volatility=0.15)
        lead_times = generate_lead_times(periods=30, base_lead=int(item.lead_time_days), variability=0.1)
        result = simulate_inventory(db, item.item_code, demand_history, lead_times, initial_stock=item.current_stock)
        avg_service_level += result.service_level
    
    avg_service_level = round((avg_service_level / total_items * 100) if total_items > 0 else 0, 2)
    
    return jsonify({
        'summary': {
            'total_items': total_items,
            'total_units': total_stock,
            'total_value': round(total_value, 2),
            'critical_items': critical_items,
            'annual_demand': total_annual_demand,
            'avg_service_level': avg_service_level,
        },
        'items': [{
            'item_code': item.item_code,
            'description': item.description,
            'current_stock': item.current_stock,
            'reorder_point': item.reorder_point,
            'safety_stock': item.safety_stock,
            'unit_cost': item.unit_cost,
            'stock_value': round(item.current_stock * item.unit_cost, 2),
            'status': 'CRITICAL' if item.current_stock < item.reorder_point else ('WARNING' if item.current_stock < item.reorder_point * 1.5 else 'NORMAL')
        } for item in items],
        'warehouses': list(WAREHOUSES.keys()),
    })

@app.route('/api/scenarios')
def get_scenarios():
    """Get available operational scenarios"""
    return jsonify({
        'scenarios': [
            {'id': key, 'name': value['description'], 'volatility': value['demand_volatility']}
            for key, value in SCENARIOS.items()
        ]
    })

@app.route('/api/scenario/<scenario_id>/<item_code>')
def run_scenario(scenario_id, item_code):
    """Run simulation for a specific scenario"""
    if scenario_id not in SCENARIOS:
        return jsonify({'error': 'Invalid scenario'}), 404
    
    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    
    scenario = SCENARIOS[scenario_id]
    
    # Generate demand with scenario parameters
    daily_demand = item.annual_demand / 365.0
    demand_history = generate_random_demand(
        periods=90,
        base_demand=int(daily_demand),
        volatility=scenario['demand_volatility']
    )
    lead_times = generate_lead_times(
        periods=90,
        base_lead=int(item.lead_time_days),
        variability=scenario['lead_time_var']
    )
    
    # Run simulation
    result = simulate_inventory(db, item_code, demand_history, lead_times, initial_stock=item.current_stock)
    
    # Calculate metrics
    total_cost = (item.order_quantity / 2 * item.unit_cost * item.holding_cost_rate) + (sum(demand_history) / item.order_quantity * item.order_cost)
    
    return jsonify({
        'scenario': scenario_id,
        'scenario_name': scenario['description'],
        'item_code': item.item_code,
        'item_description': item.description,
        'results': {
            'total_periods': result.total_periods,
            'total_demand': result.total_demand,
            'stockouts': result.total_stockouts,
            'stockout_rate': round((result.total_stockouts / result.total_demand * 100) if result.total_demand > 0 else 0, 2),
            'fill_rate': round(result.fill_rate * 100, 2),
            'service_level': round(result.service_level * 100, 2),
            'average_inventory': round(result.average_inventory, 1),
            'orders_placed': result.orders_placed,
            'total_cost': round(total_cost, 2),
            'cost_per_unit': round(total_cost / result.total_demand, 2) if result.total_demand > 0 else 0,
        }
    })

@app.route('/api/compare-items')
def compare_items():
    """Compare multiple items performance"""
    db = get_db()
    items = get_all_items(db)
    
    comparison_data = []
    for item in items:
        daily_demand = item.annual_demand / 365.0
        demand_history = generate_random_demand(periods=30, base_demand=int(daily_demand), volatility=0.15)
        lead_times = generate_lead_times(periods=30, base_lead=int(item.lead_time_days), variability=0.1)
        result = simulate_inventory(db, item.item_code, demand_history, lead_times, initial_stock=item.current_stock)
        
        comparison_data.append({
            'item_code': item.item_code,
            'description': item.description,
            'eoq': item.order_quantity,
            'service_level': round(result.service_level * 100, 2),
            'fill_rate': round(result.fill_rate * 100, 2),
            'inventory_turnover': round(item.annual_demand / ((item.current_stock + item.reorder_point) / 2), 2) if (item.current_stock + item.reorder_point) else 0,
            'stock_value': round(item.current_stock * item.unit_cost, 2),
        })
    
    return jsonify({'comparison': comparison_data})


# =============== NEW FEATURE ENDPOINTS ===============

@app.route('/api/abc-analysis')
def abc_analysis():
    """Perform ABC analysis on inventory items"""
    db = get_db()
    items = get_all_items(db)
    
    # Calculate annual values
    item_values = []
    total_value = 0
    
    for item in items:
        annual_value = item.current_stock * item.unit_cost
        item_values.append({
            'item_code': item.item_code,
            'description': item.description,
            'annual_value': annual_value,
            'current_stock': item.current_stock,
            'unit_cost': item.unit_cost,
        })
        total_value += annual_value
    
    # Sort by value (highest first)
    item_values.sort(key=lambda x: x['annual_value'], reverse=True)
    
    # Assign ABC categories (A: 80%, B: 15%, C: 5%)
    a_threshold = total_value * 0.80
    b_threshold = total_value * 0.95
    
    running_total = 0
    abc_items = []
    
    for item in item_values:
        running_total += item['annual_value']
        if running_total <= a_threshold:
            category = 'A'
        elif running_total <= b_threshold:
            category = 'B'
        else:
            category = 'C'
        
        abc_items.append({
            'item_code': item['item_code'],
            'description': item['description'],
            'annual_value': round(item['annual_value'], 2),
            'percentage': round((item['annual_value'] / total_value * 100), 2),
            'category': category,
        })
    
    return jsonify({
        'total_inventory_value': round(total_value, 2),
        'analysis': abc_items,
        'summary': {
            'a_items': len([i for i in abc_items if i['category'] == 'A']),
            'b_items': len([i for i in abc_items if i['category'] == 'B']),
            'c_items': len([i for i in abc_items if i['category'] == 'C']),
        }
    })


@app.route('/api/suppliers')
def get_suppliers():
    """Get all suppliers"""
    db = get_db()
    suppliers = get_all_suppliers(db)
    return jsonify({'suppliers': suppliers})


@app.route('/api/suppliers', methods=['POST'])
def add_new_supplier():
    """Add a new supplier"""
    data = request.get_json(silent=True) or {}
    
    supplier_name = str(data.get('supplier_name', '')).strip()
    if not supplier_name:
        return jsonify({'error': 'Supplier name is required'}), 400
    
    db = get_db()
    supplier_id = add_supplier(
        db,
        supplier_name,
        str(data.get('contact_person', '')).strip(),
        str(data.get('phone', '')).strip(),
        str(data.get('email', '')).strip(),
        str(data.get('address', '')).strip()
    )
    
    return jsonify({
        'message': 'Supplier added successfully',
        'supplier_id': supplier_id
    }), 201


@app.route('/api/alerts')
def get_stock_alerts():
    """Get all active stock alerts"""
    db = get_db()
    alerts = get_active_alerts(db)
    
    # Check for critical items and create alerts if not already present
    items = get_all_items(db)
    existing_codes = {alert['item_code'] for alert in alerts}
    
    for item in items:
        if item.current_stock < item.reorder_point and item.item_code not in existing_codes:
            create_alert(db, item.item_code, 'CRITICAL', 
                        f'{item.item_code}: Stock level ({item.current_stock}) below reorder point ({item.reorder_point})')
    
    alerts = get_active_alerts(db)
    return jsonify({'alerts': alerts, 'total': len(alerts)})


@app.route('/api/alerts/<int:alert_id>/resolve', methods=['POST'])
def resolve_stock_alert(alert_id):
    """Mark an alert as resolved"""
    db = get_db()
    resolve_alert(db, alert_id)
    return jsonify({'message': 'Alert resolved'})


@app.route('/api/warehouse-transfer', methods=['POST'])
def warehouse_transfer():
    """Transfer inventory between warehouses"""
    data = request.get_json(silent=True) or {}
    
    item_code = str(data.get('item_code', '')).strip().upper()
    from_warehouse = str(data.get('from_warehouse', '')).strip()
    to_warehouse = str(data.get('to_warehouse', '')).strip()
    quantity = int(data.get('quantity', 0))
    
    if not all([item_code, from_warehouse, to_warehouse, quantity > 0]):
        return jsonify({'error': 'Invalid transfer parameters'}), 400
    
    if from_warehouse not in WAREHOUSES or to_warehouse not in WAREHOUSES:
        return jsonify({'error': 'Invalid warehouse'}), 400
    
    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    
    # Record transfer as events
    record_event(db, InventoryEvent(
        event_day=int(datetime.now().timestamp()),
        item_code=item_code,
        quantity=quantity,
        event_type='transfer_out',
        note=f'Transfer from {from_warehouse} to {to_warehouse}'
    ))
    
    record_event(db, InventoryEvent(
        event_day=int(datetime.now().timestamp()),
        item_code=item_code,
        quantity=quantity,
        event_type='transfer_in',
        note=f'Transfer from {from_warehouse} to {to_warehouse}'
    ))
    
    return jsonify({
        'message': 'Transfer completed successfully',
        'item_code': item_code,
        'from_warehouse': from_warehouse,
        'to_warehouse': to_warehouse,
        'quantity': quantity
    })


@app.route('/api/purchase-orders')
def get_purchase_orders():
    """Get all purchase orders"""
    db = get_db()
    rows = db.execute('SELECT order_id, item_code, quantity, order_day, arrival_day, status FROM purchase_orders ORDER BY order_id DESC').fetchall()
    
    orders = []
    for row in rows:
        orders.append({
            'order_id': row[0],
            'item_code': row[1],
            'quantity': row[2],
            'order_day': row[3],
            'arrival_day': row[4],
            'status': row[5],
        })
    
    return jsonify({'purchase_orders': orders})


@app.route('/api/purchase-orders', methods=['POST'])
def create_purchase_order_api():
    """Create a new purchase order"""
    data = request.get_json(silent=True) or {}
    
    item_code = str(data.get('item_code', '')).strip().upper()
    quantity = int(data.get('quantity', 0))
    arrival_day = int(data.get('arrival_day', 0))
    
    if not item_code or quantity <= 0:
        return jsonify({'error': 'Invalid purchase order data'}), 400
    
    db = get_db()
    item = get_item(db, item_code)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    
    cursor = db.execute(
        'INSERT INTO purchase_orders (item_code, quantity, order_day, arrival_day, status) VALUES (?, ?, ?, ?, ?)',
        (item_code, quantity, int(datetime.now().timestamp()), arrival_day, 'open')
    )
    db.commit()
    
    return jsonify({
        'message': 'Purchase order created',
        'order_id': cursor.lastrowid,
        'item_code': item_code,
        'quantity': quantity
    }), 201


if __name__ == '__main__':
    init_db_file()
    app.run(debug=True, host='0.0.0.0', port=5000)
