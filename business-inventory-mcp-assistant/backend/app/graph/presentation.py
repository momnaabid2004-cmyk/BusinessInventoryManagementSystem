"""Turn structured tool results into simple display blocks for the UI."""

_TABLES = {
    "search_products": ("Products", ["sku", "name", "category", "selling_price", "stock", "stock_status"]),
    "get_low_stock_products": ("Needs restocking", ["sku", "name", "stock", "reorder_level",
                                                    "suggested_order_quantity", "preferred_supplier"]),
    "get_out_of_stock_products": ("Out of stock", ["sku", "name", "category", "reorder_level"]),
    "get_stock_movements": ("Stock movements", ["at", "sku", "type", "quantity_change", "stock_after", "reason"]),
    "search_sales": ("Sales", ["sale_id", "local_time", "items", "total", "status"]),
    "get_top_selling_products": ("Top sellers", ["rank", "sku", "name", "units", "revenue"]),
    "search_suppliers": ("Suppliers", ["id", "name", "contact_person", "phone", "email"]),
}
_STATS = {
    "check_stock": ("Stock", ["sku", "name", "stock", "unit", "reorder_level", "stock_status"]),
    "get_inventory_summary": ("Inventory", ["total_products", "total_units", "low_stock_count",
                                            "out_of_stock_count", "stock_value_at_cost"]),
    "generate_sales_summary": ("Sales summary", ["transaction_count", "units_sold", "revenue", "discounts",
                                                 "tax_collected", "average_order_value",
                                                 "cost_of_goods_sold", "gross_profit"]),
}


def block_for(tool: str, data) -> dict | None:
    if tool in _TABLES:
        title, columns = _TABLES[tool]
        rows = data.get("items", []) if isinstance(data, dict) else data
        if not rows:
            return None
        columns = [c for c in columns if any(c in row for row in rows)]
        return {"type": "table", "title": title, "columns": columns,
                "rows": [{c: row.get(c) for c in columns} for row in rows]}
    if tool in _STATS:
        title, keys = _STATS[tool]
        return {"type": "stats", "title": title, "stats": {k: data[k] for k in keys if k in data}}
    if tool == "create_purchase_order":
        return {"type": "table", "title": f"Draft purchase order #{data['purchase_order_id']} – "
                f"{data['supplier']} (total {data['total']})",
                "columns": ["sku", "name", "quantity", "unit_cost", "line_total"], "rows": data["items"]}
    return None
