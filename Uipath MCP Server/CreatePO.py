
import math
from supabase import create_client
from typing import Any, Dict, List
from dotenv import load_dotenv
load_dotenv()
import os
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
def create_PO(Product_Name: str) -> dict:
    print("modules loaded in CreatePO.py")
    # Step 1: Get inventory data
    resp = supabase.table("Inventory_Stock").select("*").eq("Product_Name", Product_Name).limit(1).execute()
    rows = resp.data or []
    
    if not rows:
        raise ToolError(f"Part {Product_Name} not found")
    
    item = rows[0]
    current_stock = item.get("Current_Stock")
    reorder_threshold = item.get("Reorder_Threshold")
    print("Current stock and reorder threshold: "+str(current_stock), str(reorder_threshold)) 
    
    # Validate required fields
    if current_stock is None or reorder_threshold is None:
        raise ToolError(f"Missing stock or threshold data for {Product_Name}")

    # Step 2: Check if PO is needed
    if current_stock >= reorder_threshold:
        return {
            "message": "No need of Purchase Order",
            "Product_Name": Product_Name,
            "Current_Stock": current_stock,
            "Reorder_Threshold": reorder_threshold
        }

    # Step 3: Prepare Purchase Order
    quantity_to_order = reorder_threshold - current_stock
    print("Quantity to order: "+str(quantity_to_order))
    # Fetch last PO_Number to generate next
    last_po_resp = supabase.table("Purchase_Order").select("PO_Number").order("PO_Number", desc=True).limit(1).execute()
    last_po = last_po_resp.data[0]["PO_Number"] if last_po_resp.data else "PO-0000"
    
    # Generate new PO number (simple increment logic)
    try:
        prefix = last_po.split("-")[0]
        suffix_num = int(last_po.split("-")[1]) + 1
        new_po_number = f"{prefix}-{suffix_num:04d}"
        print("New PO Number: "+str(new_po_number))  
    except Exception as e:
        new_po_number = "PO-0001"  # fallback

    # Build PO record
    po_data = {
        "PO_Number": new_po_number,
        "Product_ID": item["Product_ID"],
        "Product_Name": item["Product_Name"],
        "Quantity": quantity_to_order,
        "Supplier": item["Supplier"],
        "Status": "Pending",
        "Store_ID": item["Store_ID"],
        "Store_Location": item["Store_Location"]
    }
    print("PO Data: "+str(po_data))
    # Insert into Purchase_Order table
    po_resp = supabase.table("Purchase_Order").insert(po_data).execute()

    if not po_resp.data:
        raise ToolError(f"Failed to create purchase order for {Product_Name}")

    # Return success
    return {
        "message": "Purchase order created successfully",
        "PO_Number": new_po_number,
        "Product_Name": Product_Name,
        "Quantity": quantity_to_order,
        "Status": "Pending"
    }

print("CreatePO.py executed")
#create_purchase_order("Spark Plug")  # Test call