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


def init_db(db_path: str = ':memory:') -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(CREATE_ITEM_SQL)
    conn.execute(CREATE_PO_SQL)
    conn.execute(CREATE_EVENT_SQL)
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
