
import numpy as np
from enum import Enum
import sys

def calculate_prediction_mock(prices, days_x=None):
    n_orig = len(prices)
    prices_array = np.array(prices, dtype=float)
    if days_x is None:
        days_x = list(range(n_orig))
    x_array = np.array(days_x, dtype=float)
    
    w_trend = 0.5
    if n_orig >= 5:
        err_trend_sum = 0.0
        err_mr_sum = 0.0
        for i in range(max(2, n_orig - 3), n_orig - 1):
            past_x = x_array[:i]
            past_y = prices_array[:i]
            target_y = prices_array[i]
            target_x = x_array[i]
            
            try:
                m_p, c_p = np.polyfit(past_x, past_y, 1)
                pred_trend_p = m_p * target_x + c_p
            except Exception as e:
                print(f"DEBUG: polyfit failed at i={i}, using fallback. Error: {e}")
                pred_trend_p = np.mean(past_y)
            
            pred_mr_p = np.mean(past_y)
            err_trend_sum += abs(pred_trend_p - target_y)
            err_mr_sum += abs(pred_mr_p - target_y)
        
        total_err = err_trend_sum + err_mr_sum
        if total_err > 0:
            w_trend = 1.0 - (err_trend_sum / total_err)
    
    return {"success": True, "w_trend": w_trend}

# Test cases
print("Test 2 (Duplicate X):", calculate_prediction_mock([10, 11, 12, 11, 10], days_x=[0, 0, 1, 1, 2]))
