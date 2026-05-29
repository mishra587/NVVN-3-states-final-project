import os
import sys
import django
from datetime import datetime, timedelta
import random

# Add project path to system path
sys.path.append(r"/app")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from power.models.state import State
from power.models.historical_data import HistoricalData
from power.models.prediction_history import PredictionHistory
from power.models.training_history import TrainingHistory
from power.tasks.nightly_dispatcher import dispatch_nightly
from django.utils import timezone
import time

def main():
    print("=== STARTING NIGHTLY FLOW VERIFICATION ===")
    
    # 1. Fetch DL state
    state = State.objects.filter(code="DL").first()
    if not state:
        print("DL state not found. Exiting.")
        return
        
    print(f"Found state: {state.name} ({state.code}). Status: {state.status}. is_active: {state.is_active}")
    
    # Ensure status is active
    state.status = "active"
    state.is_active = True
    state.save()

    # 2. Seed dummy load data
    print("Cleaning existing historical data for DL...")
    HistoricalData.objects.filter(state=state).delete()
    
    print("Generating 6000 rows of historical data (approx 21 days at 5-min intervals)...")
    now = timezone.now()
    records = []
    
    # We will generate blocks backwards from now
    base_load = 3000.0
    for i in range(6500):
        dt = now - timedelta(minutes=5 * i)
        # Random load with daily patterns
        hour = dt.hour
        daily_variation = 500.0 * (1.0 + (hour - 12)**2 / 144.0) # higher at noon
        load_mw = base_load + daily_variation + random.uniform(-100, 100)
        
        records.append(HistoricalData(
            state=state,
            datetime=dt,
            load_mw=round(load_mw, 3),
            is_valid=True,
            data_source="verification_seeder"
        ))
        
    print(f"Bulk creating {len(records)} HistoricalData records...")
    HistoricalData.objects.bulk_create(records, batch_size=500)
    print("Historical load data seeded successfully.")
    
    # Verify s.has_valid_load_data()
    print(f"DL state has_valid_load_data(): {state.has_valid_load_data()}")

    # 3. Trigger nightly dispatcher
    print("Triggering dispatch_nightly task...")
    task_ids = dispatch_nightly()
    print(f"Dispatcher returned chord Task IDs: {task_ids}")
    
    # 4. Wait and verify
    print("Waiting for training tasks and prediction callback to execute...")
    print("Checking database for newly created TrainingHistory and PredictionHistory...")
    
    start_time = time.time()
    success = False
    
    # Wait up to 5 minutes (the training should take ~30-60s on Celery)
    for check in range(60):
        time.sleep(5)
        elapsed = int(time.time() - start_time)
        
        trainings = TrainingHistory.objects.filter(state=state).order_by('-created_at')
        predictions = PredictionHistory.objects.filter(state=state).order_by('-predicted_at')
        
        print(f"[{elapsed}s elapsed] Trainings count: {trainings.count()}, Predictions count: {predictions.count()}")
        
        prophet_trained = any(t.model_algorithm == "prophet" for t in trainings)
        xgb_trained = any(t.model_algorithm == "xgboost" for t in trainings)
        prediction_saved = predictions.exists()
        
        if trainings.exists():
            print("  Training records:")
            for t in trainings:
                print(f"    - Type: {t.model_algorithm}, Active: {t.is_active}, MAPE: {t.performance_metrics.get('mape') if t.performance_metrics else None}")
                
        if prediction_saved:
            print("  Prediction records:")
            for p in predictions:
                print(f"    - Date: {p.date}, Predicted by: {p.predicted_by}, Avg load: {p.average_load_mw}")
                
        if prophet_trained and xgb_trained and prediction_saved:
            print("=== SUCCESS: Nightly flow executed successfully! ===")
            success = True
            break
            
    if not success:
        print("=== FAILURE: Nightly flow did not complete within timeout ===")

if __name__ == "__main__":
    main()
