import sqlite3
from typing import List, Optional
from .models import InventoryItem, PurchaseOrder, InventoryEvent

CREATE_ITEM_SQL = '''
CREATE TABLE IF NOT EXISTS items (
    item_code TEXT PRIMARY KEY,
    description TEXT,
    unit_cost REAL,
    annual_demand REAL,
    holding_cost_rate REAL,
    order_cost REAL,
    lead_time_days REAL,
    safety_stock REAL,
    reorder_point REAL,
    order_quantity REAL,
    current_stock INTEGER
);
'''

CREATE_PO_SQL = '''
CREATE TABLE IF NOT EXISTS purchase_orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code TEXT,
    quantity INTEGER,
    order_day INTEGER,
    arrival_day INTEGER,
    status TEXT
);
'''

CREATE_EVENT_SQL = '''
CREATE TABLE IF NOT EXISTS inventory_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_day INTEGER,
    item_code TEXT,
    quantity INTEGER,
    event_type TEXT,
    note TEXT
);
'''

CREATE_SUPPLIER_SQL = '''
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_name TEXT UNIQUE NOT NULL,
    contact_person TEXT,
    phone TEXT,
    email TEXT,
    address TEXT,
    lead_time_avg INTEGER,
    reliability_score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
'''

CREATE_WAREHOUSE_STOCK_SQL = '''
CREATE TABLE IF NOT EXISTS warehouse_stock (
    warehouse_stock_id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code TEXT,
    warehouse_id TEXT,
    quantity INTEGER,
    UNIQUE(item_code, warehouse_id)
);
'''

CREATE_ALERTS_SQL = '''
CREATE TABLE IF NOT EXISTS stock_alerts (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code TEXT,
    alert_type TEXT,
    message TEXT,
    is_resolved INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP
);
'''


def init_db(db_path: str = ':memory:') -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(CREATE_ITEM_SQL)
    conn.execute(CREATE_PO_SQL)
    conn.execute(CREATE_EVENT_SQL)
    conn.execute(CREATE_SUPPLIER_SQL)
    conn.execute(CREATE_WAREHOUSE_STOCK_SQL)
    conn.execute(CREATE_ALERTS_SQL)
    conn.commit()
    return conn


def add_item(conn: sqlite3.Connection, item: InventoryItem) -> None:
    conn.execute(
        'INSERT OR REPLACE INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        (
            item.item_code,
            item.description,
            item.unit_cost,
            item.annual_demand,
            item.holding_cost_rate,
            item.order_cost,
            item.lead_time_days,
            item.safety_stock,
            item.reorder_point,
            item.order_quantity,
            item.current_stock,
        ),
    )
    conn.commit()


def get_item(conn: sqlite3.Connection, item_code: str) -> Optional[InventoryItem]:
    row = conn.execute('SELECT * FROM items WHERE item_code = ?', (item_code,)).fetchone()
    if row is None:
        return None
    return InventoryItem(
        item_code=row[0],
        description=row[1],
        unit_cost=row[2],
        annual_demand=row[3],
        holding_cost_rate=row[4],
        order_cost=row[5],
        lead_time_days=row[6],
        safety_stock=row[7],
        reorder_point=row[8],
        order_quantity=row[9],
        current_stock=row[10],
    )


def get_all_items(conn: sqlite3.Connection) -> List[InventoryItem]:
    rows = conn.execute('SELECT * FROM items').fetchall()
    items = []
    for row in rows:
        items.append(InventoryItem(
            item_code=row[0],
            description=row[1],
            unit_cost=row[2],
            annual_demand=row[3],
            holding_cost_rate=row[4],
            order_cost=row[5],
            lead_time_days=row[6],
            safety_stock=row[7],
            reorder_point=row[8],
            order_quantity=row[9],
            current_stock=row[10],
        ))
    return items


def update_stock(conn: sqlite3.Connection, item_code: str, quantity: int) -> None:
    conn.execute('UPDATE items SET current_stock = ? WHERE item_code = ?', (quantity, item_code))
    conn.commit()


def delete_item(conn: sqlite3.Connection, item_code: str) -> None:
    conn.execute('DELETE FROM inventory_events WHERE item_code = ?', (item_code,))
    conn.execute('DELETE FROM purchase_orders WHERE item_code = ?', (item_code,))
    conn.execute('DELETE FROM items WHERE item_code = ?', (item_code,))
    conn.commit()


def record_event(conn: sqlite3.Connection, event: InventoryEvent) -> None:
    conn.execute(
        'INSERT INTO inventory_events (event_day, item_code, quantity, event_type, note) VALUES (?, ?, ?, ?, ?)',
        (event.event_day, event.item_code, event.quantity, event.event_type, event.note),
    )
    conn.commit()


def get_recent_events(conn: sqlite3.Connection, limit: int = 20) -> List[InventoryEvent]:
    rows = conn.execute(
        '''
        SELECT event_day, item_code, quantity, event_type, note
        FROM inventory_events
        ORDER BY event_id DESC
        LIMIT ?
        ''',
        (limit,),
    ).fetchall()
    return [
        InventoryEvent(
            event_day=row[0],
            item_code=row[1],
            quantity=row[2],
            event_type=row[3],
            note=row[4],
        )
        for row in rows
    ]


def create_purchase_order(conn: sqlite3.Connection, order: PurchaseOrder) -> int:
    cursor = conn.execute(
        'INSERT INTO purchase_orders (item_code, quantity, order_day, arrival_day, status) VALUES (?, ?, ?, ?, ?)',
        (order.item_code, order.quantity, order.order_day, order.arrival_day, order.status),
    )
    conn.commit()
    return cursor.lastrowid


def open_orders(conn: sqlite3.Connection, current_day: int) -> List[PurchaseOrder]:
    rows = conn.execute('SELECT * FROM purchase_orders WHERE status = ?', ('open',)).fetchall()
    return [
        PurchaseOrder(order_id=row[0], item_code=row[1], quantity=row[2], order_day=row[3], arrival_day=row[4], status=row[5])
        for row in rows
    ]


def receive_orders(conn: sqlite3.Connection, current_day: int) -> List[PurchaseOrder]:
    rows = conn.execute('SELECT * FROM purchase_orders WHERE arrival_day = ? AND status = ?', (current_day, 'open')).fetchall()
    orders = []
    for row in rows:
        order = PurchaseOrder(order_id=row[0], item_code=row[1], quantity=row[2], order_day=row[3], arrival_day=row[4], status=row[5])
        orders.append(order)
        conn.execute('UPDATE purchase_orders SET status = ? WHERE order_id = ?', ('received', row[0]))
    conn.commit()
    return orders


# Supplier Management Functions
def add_supplier(conn: sqlite3.Connection, supplier_name: str, contact_person: str = '', phone: str = '', email: str = '', address: str = '') -> int:
    cursor = conn.execute(
        'INSERT INTO suppliers (supplier_name, contact_person, phone, email, address, lead_time_avg, reliability_score) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (supplier_name, contact_person, phone, email, address, 0, 0.0)
    )
    conn.commit()
    return cursor.lastrowid


def get_all_suppliers(conn: sqlite3.Connection) -> List[dict]:
    rows = conn.execute('SELECT * FROM suppliers ORDER BY supplier_name').fetchall()
    return [
        {
            'supplier_id': row[0],
            'supplier_name': row[1],
            'contact_person': row[2],
            'phone': row[3],
            'email': row[4],
            'address': row[5],
            'lead_time_avg': row[6],
            'reliability_score': row[7],
        }
        for row in rows
    ]


# Warehouse Stock Management Functions
def update_warehouse_stock(conn: sqlite3.Connection, item_code: str, warehouse_id: str, quantity: int) -> None:
    conn.execute(
        'INSERT OR REPLACE INTO warehouse_stock (item_code, warehouse_id, quantity) VALUES (?, ?, ?)',
        (item_code, warehouse_id, quantity)
    )
    conn.commit()


def get_warehouse_stock(conn: sqlite3.Connection, item_code: str) -> dict:
    rows = conn.execute('SELECT warehouse_id, quantity FROM warehouse_stock WHERE item_code = ?', (item_code,)).fetchall()
    return {row[0]: row[1] for row in rows}


# Stock Alerts Functions
def create_alert(conn: sqlite3.Connection, item_code: str, alert_type: str, message: str) -> None:
    conn.execute(
        'INSERT INTO stock_alerts (item_code, alert_type, message) VALUES (?, ?, ?)',
        (item_code, alert_type, message)
    )
    conn.commit()


def get_active_alerts(conn: sqlite3.Connection) -> List[dict]:
    rows = conn.execute('SELECT alert_id, item_code, alert_type, message, created_at FROM stock_alerts WHERE is_resolved = 0 ORDER BY created_at DESC').fetchall()
    return [
        {
            'alert_id': row[0],
            'item_code': row[1],
            'alert_type': row[2],
            'message': row[3],
            'created_at': row[4],
        }
        for row in rows
    ]


def resolve_alert(conn: sqlite3.Connection, alert_id: int) -> None:
    from datetime import datetime
    conn.execute(
        'UPDATE stock_alerts SET is_resolved = 1, resolved_at = ? WHERE alert_id = ?',
        (datetime.now().isoformat(), alert_id)
    )
    conn.commit()
