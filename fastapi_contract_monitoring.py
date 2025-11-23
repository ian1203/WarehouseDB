"""
FastAPI Middleware for Contract Monitoring System
Connects watsonx Orchestrate to Supabase database
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client, Client
from typing import Optional, List, Dict, Any
import os
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file (for local development)
load_dotenv()

# ================================================================
# CONFIGURATION
# ================================================================

# Get Supabase credentials from environment variables
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Validate environment variables
if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError(
        "Missing required environment variables: SUPABASE_URL and SUPABASE_KEY\n"
        "Please set them in your Render dashboard or .env file"
    )

# Initialize Supabase client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ================================================================
# FASTAPI APP SETUP
# ================================================================

app = FastAPI(
    title="Contract Monitoring API",
    description="API for querying contract fulfillment and warehouse data",
    version="1.0.0"
)

# Enable CORS for watsonx Orchestrate
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify watsonx domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================================================================
# HELPER FUNCTIONS
# ================================================================

def format_response(data: List[Dict], message: str = "Success") -> Dict[str, Any]:
    """Format API response consistently"""
    return {
        "status": "success",
        "message": message,
        "count": len(data),
        "data": data,
        "timestamp": datetime.now().isoformat()
    }

def handle_error(error: Exception, endpoint: str) -> Dict[str, Any]:
    """Handle errors consistently"""
    return {
        "status": "error",
        "message": f"Error querying {endpoint}: {str(error)}",
        "data": [],
        "timestamp": datetime.now().isoformat()
    }

# ================================================================
# HEALTH CHECK
# ================================================================

@app.get("/")
def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "Contract Monitoring API",
        "version": "1.0.0",
        "endpoints": {
            "supplier_summary": "/api/supplier-summary",
            "violations": "/api/violations",
            "action_items": "/api/action-items",
            "financial_impact": "/api/financial-impact",
            "upcoming_deliveries": "/api/upcoming-deliveries",
            "violation_details": "/api/violation-details",
            "inventory_needs": "/api/inventory-needs",
            "executive_summary": "/api/executive-summary"
        }
    }

@app.get("/health")
def health_check():
    """Health check with database connection test"""
    try:
        # Test database connection
        response = supabase.table('contracts').select("count").limit(1).execute()
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

# ================================================================
# ENDPOINT 1: SUPPLIER SUMMARY
# ================================================================

@app.get("/api/supplier-summary")
def get_supplier_summary(
    violations_only: Optional[bool] = Query(False, description="Show only suppliers with violations")
):
    """
    Get aggregated supplier performance metrics
    
    Returns:
    - supplier_name: Name of the supplier
    - line_items: Total number of line items
    - violations: Number of violations
    - clean: Number of clean deliveries
    - at_risk: Number of at-risk items
    - contract_value: Total contract value
    """
    try:
        query = supabase.table('supplier_summary').select('*')
        
        if violations_only:
            query = query.gt('violations', 0)
        
        response = query.order('violations', desc=True).execute()
        
        return format_response(
            response.data,
            f"Retrieved {len(response.data)} suppliers"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "supplier_summary"))

# ================================================================
# ENDPOINT 2: VIOLATIONS
# ================================================================

@app.get("/api/violations")
def get_violations(
    status: Optional[str] = Query(None, description="Filter by status: open, in_review, escalated, resolved"),
    min_impact: Optional[float] = Query(None, description="Minimum financial impact")
):
    """
    Get all contract violations
    
    Returns:
    - violation_id: Unique identifier
    - contract_id: Associated contract
    - violation_type: Type of violation
    - expected_value: What was expected
    - actual_value: What was received
    - financial_impact: Cost impact
    - status: Current status
    """
    try:
        query = supabase.table('violations').select('*')
        
        if status:
            query = query.eq('status', status)
        
        if min_impact:
            query = query.gte('financial_impact', min_impact)
        
        response = query.order('financial_impact', desc=True).execute()
        
        return format_response(
            response.data,
            f"Retrieved {len(response.data)} violations"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "violations"))

# ================================================================
# ENDPOINT 3: ACTION ITEMS
# ================================================================

@app.get("/api/action-items")
def get_action_items(
    priority: Optional[str] = Query(None, description="Filter by priority: 🔴 CRITICAL, 🔴 URGENT, 🟠 HIGH, 🟡 MEDIUM")
):
    """
    Get action items that need immediate attention
    
    Returns:
    - action_type: Type of action needed
    - supplier_name: Affected supplier
    - priority: Priority level
    - recommended_action: What to do
    - days_overdue: How many days overdue (if applicable)
    """
    try:
        query = supabase.table('action_items_today').select('*')
        
        if priority:
            query = query.eq('priority', priority)
        
        response = query.execute()
        
        return format_response(
            response.data,
            f"Retrieved {len(response.data)} action items"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "action_items_today"))

# ================================================================
# ENDPOINT 4: FINANCIAL IMPACT
# ================================================================

@app.get("/api/financial-impact")
def get_financial_impact():
    """
    Get financial exposure from violations
    
    Returns:
    - supplier_name: Supplier name
    - violation_type: Type of violation
    - financial_impact: Dollar amount
    - impact_percentage: Percentage of contract value
    - risk_level: Risk classification
    """
    try:
        response = supabase.table('financial_impact_dashboard').select('*').order('financial_impact', desc=True).execute()
        
        # Calculate total exposure
        total_exposure = sum(item['financial_impact'] for item in response.data)
        
        result = format_response(
            response.data,
            f"Total financial exposure: ${total_exposure:,.2f}"
        )
        result['total_exposure'] = total_exposure
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "financial_impact_dashboard"))

# ================================================================
# ENDPOINT 5: UPCOMING DELIVERIES
# ================================================================

@app.get("/api/upcoming-deliveries")
def get_upcoming_deliveries(
    days: Optional[int] = Query(30, description="Number of days to look ahead (default: 30)")
):
    """
    Get upcoming deliveries in the next N days
    
    Returns:
    - supplier_name: Supplier name
    - item_description: Item details
    - expected_delivery_date: When it's due
    - urgency: How urgent (🔴 OVERDUE, 🟠 DUE THIS WEEK, etc.)
    - risk_status: At risk or on track
    """
    try:
        response = supabase.table('upcoming_deliveries').select('*').execute()
        
        return format_response(
            response.data,
            f"Retrieved {len(response.data)} upcoming deliveries"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "upcoming_deliveries"))

# ================================================================
# ENDPOINT 6: VIOLATION DETAILS
# ================================================================

@app.get("/api/violation-details")
def get_violation_details(
    severity: Optional[str] = Query(None, description="Filter by severity")
):
    """
    Get comprehensive violation details
    
    Returns:
    - violation_id: Unique identifier
    - supplier_name: Supplier name
    - violation_type: Type of violation
    - severity: Severity classification
    - financial_impact: Dollar amount
    - days_open: Days since detection
    """
    try:
        query = supabase.table('violation_details').select('*')
        
        if severity:
            query = query.ilike('severity', f'%{severity}%')
        
        response = query.execute()
        
        return format_response(
            response.data,
            f"Retrieved {len(response.data)} violation details"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "violation_details"))

# ================================================================
# ENDPOINT 7: INVENTORY NEEDS
# ================================================================

@app.get("/api/inventory-needs")
def get_inventory_needs():
    """
    Get inventory gaps (what's missing from warehouse)
    
    Returns:
    - supplier_name: Supplier name
    - item_description: Item details
    - quantity_ordered: How much was ordered
    - quantity_received: How much was received
    - quantity_gap: The shortage
    - gap_value: Financial value of gap
    """
    try:
        response = supabase.table('inventory_needs').select('*').order('gap_value', desc=True).execute()
        
        # Calculate total gap value
        total_gap_value = sum(item['gap_value'] for item in response.data if item['gap_value'])
        
        result = format_response(
            response.data,
            f"Total inventory gap value: ${total_gap_value:,.2f}"
        )
        result['total_gap_value'] = total_gap_value
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "inventory_needs"))

# ================================================================
# ENDPOINT 8: EXECUTIVE SUMMARY
# ================================================================

@app.get("/api/executive-summary")
def get_executive_summary():
    """
    Get high-level KPIs for executive dashboard
    
    Returns:
    - total_contracts: Number of contracts
    - active_violations: Number of active violations
    - total_financial_exposure: Total dollars at risk
    - clean_deliveries: Number of clean deliveries
    - failed_deliveries: Number of failed deliveries
    - quality_pass_rate: Percentage of quality tests passed
    """
    try:
        response = supabase.table('executive_summary').select('*').execute()
        
        if response.data and len(response.data) > 0:
            summary = response.data[0]
            
            # Calculate quality pass rate
            passed = summary.get('passed_inspections', 0)
            failed = summary.get('failed_inspections', 0)
            total_tests = passed + failed
            quality_pass_rate = (passed / total_tests * 100) if total_tests > 0 else 0
            
            summary['quality_pass_rate'] = round(quality_pass_rate, 2)
            
            return {
                "status": "success",
                "message": "Executive summary retrieved",
                "data": summary,
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "status": "success",
                "message": "No data available",
                "data": {},
                "timestamp": datetime.now().isoformat()
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "executive_summary"))

# ================================================================
# CUSTOM QUERIES
# ================================================================

@app.get("/api/query/suppliers-with-violations")
def get_suppliers_with_violations():
    """Quick query: Get all suppliers that have violations"""
    try:
        response = supabase.table('supplier_summary').select('*').gt('violations', 0).order('violations', desc=True).execute()
        return format_response(response.data, f"Found {len(response.data)} suppliers with violations")
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "suppliers_with_violations"))

@app.get("/api/query/critical-violations")
def get_critical_violations():
    """Quick query: Get violations with financial impact >= $50,000"""
    try:
        response = supabase.table('violations').select('*').gte('financial_impact', 50000).order('financial_impact', desc=True).execute()
        return format_response(response.data, f"Found {len(response.data)} critical violations")
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "critical_violations"))

@app.get("/api/query/poor-performers")
def get_poor_performers():
    """Quick query: Get suppliers with poor ratings"""
    try:
        response = supabase.table('supplier_performance').select('*').eq('overall_rating', 'poor').execute()
        return format_response(response.data, f"Found {len(response.data)} poor performing suppliers")
    except Exception as e:
        raise HTTPException(status_code=500, detail=handle_error(e, "poor_performers"))

# ================================================================
# RUN SERVER
# ================================================================

if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("CONTRACT MONITORING API")
    print("=" * 60)
    print(f"Database: {SUPABASE_URL}")
    print("Starting server on http://localhost:8000")
    print("API Documentation: http://localhost:8000/docs")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
