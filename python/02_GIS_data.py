#this script will pull the shapefiles necessary for geospatial analyses

import json
from pathlib import Path
import geopandas as gpd
import pandas as pd
import requests
from pathlib import Path


#Phase 1: Imports, Constants & Layer Metadata Check

LAYER_URL = "https://services.arcgis.com/cNo3jpluyt69V8Ek/arcgis/rest/services/PublicParcel/FeatureServer/0"
DATA_DIR = Path("data")
STATE_FILE = DATA_DIR / "gis_sync_state.json"
OUT_PARQUET = DATA_DIR / "alachua_parcels.parquet"


#create a function here to extract and cross check metadata of GIS layer

def get_layer_metadata(layer: str) -> tuple[int| None, int]:
    """Fetch last edit epoch (ms) and maxRecordCount from ArcGIS layer JSON."""
    resp = requests.get(layer, params={'f': 'json'}, timeout=30)
    resp.raise_for_status()
    meta = resp.json()

    editting_info = meta.get('editingInfo', {})
    last_edit = editting_info.get('dataLastEditDate') or editting_info.get('dataLastEditDate')
    max_records = meta.get('maxRecordCount', 2000)
    return last_edit, max_records

if __name__ == "__main__":
    last_edit, max_records = get_layer_metadata(LAYER_URL)
    print(f"lastEditDate: {last_edit} | maxRecordCount: {max_records}")

