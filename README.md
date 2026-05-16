# Inventory Management System

A comprehensive Python-based inventory management system designed for large-scale manufacturing operations. This project provides real-time inventory monitoring, intelligent demand forecasting, and advanced inventory control strategies to optimize stock levels and minimize costs.

## 📋 Overview

The system combines classical inventory management techniques (Economic Order Quantity, reorder points, safety stock) with modern demand forecasting methods to provide a complete solution for inventory optimization. It includes a full simulation engine to test strategies under various demand scenarios.

## ✨ Features

- **Real-time Inventory Monitoring**: SQLite-backed persistent storage for inventory data
- **Inventory Control Models**: 
  - Economic Order Quantity (EOQ)
  - Reorder Point calculation
  - Safety Stock optimization
- **Demand Forecasting**:
  - Moving Average method
  - Exponential Smoothing
- **Advanced Simulation Engine**:
  - Demand variation simulation
  - Supplier lead time variability
  - Inventory consumption tracking
  - Multi-scenario evaluation
- **Performance Analytics**:
  - Inventory accuracy metrics
  - Stockout analysis
  - Order frequency tracking
  - Service level measurement

## 📁 Project Structure

```
inventory_system/
├── main.py              # CLI entry point and example usage
├── database.py          # SQLite storage and inventory persistence
├── models.py            # Domain dataclasses and business entities
├── control.py           # Inventory control model implementations (EOQ, reorder point, etc.)
├── forecast.py          # Demand forecasting utilities
├── simulation.py        # Simulation engine and performance evaluation
└── requirements.txt     # Python dependencies
```

## 🚀 Getting Started

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd Chigozie-Emeuwa-Inventory
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

### Usage

Run the inventory management system:
```bash
python inventory_system/main.py
```

## 🛠️ Technologies Used

- **Python 3**: Core programming language
- **SQLite**: Database for inventory data persistence
- **Flask**: Web framework (optional, for future API layer)

## 📊 Use Cases

- Manufacturing plants optimizing stock levels for raw materials
- Distribution centers managing multi-SKU inventory
- Supply chain optimization studies
- Inventory policy testing and validation
- Demand forecasting and planning

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📝 License

This project is provided as-is for educational and operational purposes.

## 👤 Author

Chigozie Emeruwa

---

**Last Updated**: May 2026
