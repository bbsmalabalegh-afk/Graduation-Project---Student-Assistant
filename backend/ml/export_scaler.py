"""يولّد backend/ml/scaler.json من data/train.csv (محتاج pandas + scikit-learn).
تشغيل:  python -m backend.ml.export_scaler"""
from .predictor import export_scaler_json

if __name__ == "__main__":
    d = export_scaler_json()
    print("scaler.json written:", d["mean"])
