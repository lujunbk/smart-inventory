
import numpy as np
from enum import Enum
import sys

class TrendType(Enum):
    UP = "up"
    DOWN = "down"
    STABLE = "stable"

class VolatilityLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class Product:
    def __init__(self, name):
        self.name = name

def calculate_prediction_mock(prices, days_x=None, last_purchase_price=None):
    # Copying logic from prediction.py to test
    n_orig = len(prices)
    MIN_DATA_POINTS = 1
    if n_orig < MIN_DATA_POINTS:
        return {"error": "Too few points"}
    
    prices_array = np.array(prices, dtype=float)
    if days_x is None:
        days_x = list(range(n_orig))
    x_array = np.array(days_x, dtype=float)
    
    current_actual = float(prices_array[-1])
    last_day = x_array[-1]
    avg_long = np.mean(prices_array)
    std_dev = np.std(prices_array)
    cv = (std_dev / avg_long * 100) if avg_long > 0 else 1.0
    
    w_trend = 0.5
    if n_orig >= 5:
        err_trend_sum = 0.0
        err_mr_sum = 0.0
        for i in range(n_orig - 3, n_orig - 1):
            past_x = x_array[:i]
            past_y = prices_array[:i]
            target_y = prices_array[i]
            target_x = x_array[i]
            
            try:
                m_p, c_p = np.polyfit(past_x, past_y, 1)
                pred_trend_p = m_p * target_x + c_p
            except Exception as e:
                print(f"DEBUG: polyfit failed at i={i}: {e}")
                raise e
            
            pred_mr_p = np.mean(past_y)
            err_trend_sum += abs(pred_trend_p - target_y)
            err_mr_sum += abs(pred_mr_p - target_y)
        
        total_err = err_trend_sum + err_mr_sum
        if total_err > 0:
            w_trend = 1.0 - (err_trend_sum / total_err)
            w_trend = max(0.2, min(0.8, w_trend))

    # rest of logic...
    return {"success": True, "w_trend": w_trend}

# Test cases
try:
    print("Test 1 (5 points):", calculate_prediction_mock([10, 11, 12, 11, 10]))
    # Duplicate X values test
    print("Test 2 (Duplicate X):", calculate_prediction_mock([10, 11, 12, 11, 10], days_x=[0, 0, 1, 1, 2]))
except Exception as e:
    print("CRASHED:", e)
