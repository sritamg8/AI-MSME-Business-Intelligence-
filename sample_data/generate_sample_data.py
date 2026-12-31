"""
Generate realistic synthetic demonstration datasets for AI MSME Business Intelligence.

Creates three CSV files in sample_data/:
  - Products.csv  (Product Name, Product Category, Product Attributes)
  - Inventory.csv (Product, Current Stock, Reorder Level, Unit Cost, Supplier Lead Time)
  - Sales.csv     (Date, Product, Quantity, Selling Price, Sales Value)

Designed with realistic MSME patterns:
  - Upward/downward trends & weekday seasonality for ML forecasting
  - Low-stock and out-of-stock critical products
  - Sudden demand spike causing an unexpected shortage
  - Slow-moving products tying up capital
  - Statistical sales anomalies (bulk B2B spikes)
  - One newly introduced product with insufficient history (< 7 days)
    to demonstrate honest ML data-sufficiency checks.
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
import random

OUTPUT_DIR = Path(__file__).resolve().parent
END_DATE = date(2026, 12, 14)
NUM_DAYS = 120


def build_datasets(seed: int = 42) -> None:
    rng = random.Random(seed)

    catalog = [
        {
            "name": "Wireless Ergonomic Mouse",
            "category": "Peripherals",
            "attributes": "2.4GHz + Bluetooth; 4000 DPI; Rechargeable; Matte Black",
            "stock": 42,
            "reorder_level": 35,
            "unit_cost": 720.00,
            "selling_price": 1499.00,
            "lead_time": 5,
            "pattern": "growing_star",
        },
        {
            "name": "Mechanical Keyboard Pro",
            "category": "Peripherals",
            "attributes": "Hot-Swappable Tactile Switches; Aluminum Frame; USB-C",
            "stock": 28,
            "reorder_level": 25,
            "unit_cost": 2100.00,
            "selling_price": 4299.00,
            "lead_time": 7,
            "pattern": "steady_high",
        },
        {
            "name": "USB-C Multiport Hub",
            "category": "Smart Accessories",
            "attributes": "8-in-1; 4K HDMI; 100W PD; Gigabit Ethernet",
            "stock": 12,
            "reorder_level": 35,
            "unit_cost": 1150.00,
            "selling_price": 2499.00,
            "lead_time": 7,
            "pattern": "growing_star",
        },
        {
            "name": "27-Inch IPS Monitor",
            "category": "Office Equipment",
            "attributes": "QHD 2560x1440; 75Hz; Anti-Glare; Height Adjustable",
            "stock": 6,
            "reorder_level": 15,
            "unit_cost": 10500.00,
            "selling_price": 16999.00,
            "lead_time": 10,
            "pattern": "steady_medium",
        },
        {
            "name": "Wi-Fi 6 Dual-Band Router",
            "category": "Networking",
            "attributes": "AX3000; 4 External Antennas; MU-MIMO; Office Grade",
            "stock": 18,
            "reorder_level": 16,
            "unit_cost": 2950.00,
            "selling_price": 5499.00,
            "lead_time": 8,
            "pattern": "recent_spike",
        },
        {
            "name": "Thermal Receipt Printer",
            "category": "Office Equipment",
            "attributes": "80mm Direct Thermal; USB + LAN; Auto-Cutter",
            "stock": 9,
            "reorder_level": 18,
            "unit_cost": 3400.00,
            "selling_price": 6999.00,
            "lead_time": 9,
            "pattern": "recent_spike",
        },
        {
            "name": "1080p Webcam HD",
            "category": "Peripherals",
            "attributes": "Dual Mic; Privacy Cover; Low-Light Correction",
            "stock": 55,
            "reorder_level": 25,
            "unit_cost": 1050.00,
            "selling_price": 2299.00,
            "lead_time": 5,
            "pattern": "steady_high_with_anomaly",
        },
        {
            "name": "1TB Portable NVMe SSD",
            "category": "Storage & Power",
            "attributes": "1050MB/s Read; Shock Resistant; USB 3.2 Gen 2",
            "stock": 38,
            "reorder_level": 20,
            "unit_cost": 3950.00,
            "selling_price": 7299.00,
            "lead_time": 6,
            "pattern": "steady_medium",
        },
        {
            "name": "65W GaN Fast Charger",
            "category": "Storage & Power",
            "attributes": "3-Port USB-C/A; Foldable Plug; Surge Protected",
            "stock": 95,
            "reorder_level": 30,
            "unit_cost": 890.00,
            "selling_price": 1999.00,
            "lead_time": 4,
            "pattern": "growing_star",
        },
        {
            "name": "Laser Barcode Scanner",
            "category": "Office Equipment",
            "attributes": "2D Wireless Handheld; Charging Cradle; 300 scans/sec",
            "stock": 3,
            "reorder_level": 12,
            "unit_cost": 2250.00,
            "selling_price": 4499.00,
            "lead_time": 8,
            "pattern": "steady_medium",
        },
        {
            "name": "8-Port Gigabit Switch",
            "category": "Networking",
            "attributes": "Fanless Metal Chassis; Plug-and-Play; QoS Support",
            "stock": 44,
            "reorder_level": 15,
            "unit_cost": 1100.00,
            "selling_price": 2199.00,
            "lead_time": 6,
            "pattern": "steady_low",
        },
        {
            "name": "Laptop Aluminum Stand",
            "category": "Smart Accessories",
            "attributes": "Ergonomic Riser; Foldable; Fits 11-17 inch Laptops",
            "stock": 74,
            "reorder_level": 22,
            "unit_cost": 650.00,
            "selling_price": 1499.00,
            "lead_time": 5,
            "pattern": "steady_medium",
        },
        {
            "name": "UPS Battery Backup 1000VA",
            "category": "Storage & Power",
            "attributes": "600W; 6 Outlets; LCD Status Screen; AVR",
            "stock": 19,
            "reorder_level": 12,
            "unit_cost": 3800.00,
            "selling_price": 6799.00,
            "lead_time": 10,
            "pattern": "steady_low",
        },
        {
            "name": "Cat6 Ethernet Cable Pack",
            "category": "Networking",
            "attributes": "10-Pack 5ft; Snagless RJ45; 10Gbps Rated",
            "stock": 110,
            "reorder_level": 30,
            "unit_cost": 480.00,
            "selling_price": 1199.00,
            "lead_time": 4,
            "pattern": "steady_medium",
        },
        {
            "name": "VGA to HDMI Adapter",
            "category": "Smart Accessories",
            "attributes": "1080p Active Converter; Audio Cable Included",
            "stock": 145,
            "reorder_level": 20,
            "unit_cost": 320.00,
            "selling_price": 699.00,
            "lead_time": 5,
            "pattern": "slow_mover",
        },
        {
            "name": "Wired Trackball Mouse",
            "category": "Peripherals",
            "attributes": "USB-A; Thumb-Operated Optical Ball; Legacy Design",
            "stock": 82,
            "reorder_level": 15,
            "unit_cost": 840.00,
            "selling_price": 1699.00,
            "lead_time": 7,
            "pattern": "slow_mover",
        },
        {
            "name": "Fireproof Document Safe",
            "category": "Office Equipment",
            "attributes": "0.8 Cu Ft; Digital Keypad; UL Fire Rated",
            "stock": 34,
            "reorder_level": 8,
            "unit_cost": 5400.00,
            "selling_price": 9999.00,
            "lead_time": 14,
            "pattern": "slow_mover",
        },
        {
            "name": "AI Smart Voice Recorder",
            "category": "Smart Accessories",
            "attributes": "64GB Storage; Dual Noise-Canceling Mic; Newly Launched",
            "stock": 25,
            "reorder_level": 10,
            "unit_cost": 2700.00,
            "selling_price": 5499.00,
            "lead_time": 7,
            "pattern": "new_launch",
        },
    ]

    # 1. Write Products.csv
    products_path = OUTPUT_DIR / "Products.csv"
    with products_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Product Name", "Product Category", "Product Attributes"])
        for item in catalog:
            writer.writerow([item["name"], item["category"], item["attributes"]])

    # 2. Write Inventory.csv
    inventory_path = OUTPUT_DIR / "Inventory.csv"
    with inventory_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["Product", "Current Stock", "Reorder Level", "Unit Cost", "Supplier Lead Time"]
        )
        for item in catalog:
            writer.writerow(
                [
                    item["name"],
                    item["stock"],
                    item["reorder_level"],
                    f"{item['unit_cost']:.2f}",
                    item["lead_time"],
                ]
            )

    # 3. Write Sales.csv
    start_date = END_DATE - timedelta(days=NUM_DAYS - 1)
    sales_rows: list[tuple[str, str, int, float, float]] = []

    for day_idx in range(NUM_DAYS):
        current_date = start_date + timedelta(days=day_idx)
        weekday = current_date.weekday()  # 0=Mon, 6=Sun
        # MSME B2B/retail pattern: higher Tue-Fri, quieter Sun
        weekday_mult = {0: 1.05, 1: 1.15, 2: 1.2, 3: 1.18, 4: 1.25, 5: 0.85, 6: 0.6}[weekday]
        progress = day_idx / (NUM_DAYS - 1)  # 0.0 -> 1.0

        for item in catalog:
            pattern = item["pattern"]
            qty = 0

            if pattern == "growing_star":
                base = 3.0 + 3.2 * progress
                expected = base * weekday_mult
                qty = max(1, round(rng.gauss(expected, 1.1)))
            elif pattern == "steady_high":
                expected = 3.4 * weekday_mult + 0.5 * progress
                qty = max(0, round(rng.gauss(expected, 1.0)))
            elif pattern == "steady_high_with_anomaly":
                expected = 3.2 * weekday_mult
                qty = max(0, round(rng.gauss(expected, 0.9)))
                # Inject realistic B2B bulk order spikes
                if day_idx in (38, 86, 108):
                    qty += rng.randint(14, 22)
            elif pattern == "steady_medium":
                expected = 2.0 * weekday_mult + 0.3 * progress
                qty = max(0, round(rng.gauss(expected, 0.85)))
            elif pattern == "steady_low":
                if rng.random() < 0.65 * weekday_mult:
                    qty = rng.choice([1, 1, 2])
            elif pattern == "recent_spike":
                if day_idx < NUM_DAYS - 14:
                    if rng.random() < 0.62 * weekday_mult:
                        qty = rng.choice([1, 1, 2])
                else:
                    # Sudden surge in last 14 days
                    expected = 5.5 * weekday_mult
                    qty = max(2, round(rng.gauss(expected, 1.2)))
            elif pattern == "slow_mover":
                # Very sporadic sales, almost none in last 35 days
                if day_idx < NUM_DAYS - 35 and rng.random() < 0.08:
                    qty = 1
                elif day_idx >= NUM_DAYS - 35 and rng.random() < 0.02:
                    qty = 1
            elif pattern == "new_launch":
                # Only 4 days of history at the end
                if day_idx >= NUM_DAYS - 4:
                    qty = rng.randint(1, 3)

            # Global holiday/corporate procurement spike on day 102
            if day_idx == 102 and pattern in ("growing_star", "steady_high", "steady_medium"):
                qty += rng.randint(4, 9)

            if qty > 0:
                price = item["selling_price"]
                sales_value = round(qty * price, 2)
                sales_rows.append(
                    (
                        current_date.isoformat(),
                        item["name"],
                        qty,
                        price,
                        sales_value,
                    )
                )

    sales_path = OUTPUT_DIR / "Sales.csv"
    with sales_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Product", "Quantity", "Selling Price", "Sales Value"])
        for row in sales_rows:
            writer.writerow([row[0], row[1], row[2], f"{row[3]:.2f}", f"{row[4]:.2f}"])

    print(f"Generated {len(catalog)} products and {len(sales_rows)} sales rows in {OUTPUT_DIR}")


if __name__ == "__main__":
    build_datasets()
