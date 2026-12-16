#this script will pull the shapefiles necessary for geospatial analyses

from xml.sax.handler import all_features
import json
from pathlib import Path
import geopandas as gpd
import pandas as pd
import requests


#Phase 1: Imports, Constants & Layer Metadata Check

LAYER_URL = "https://services.arcgis.com/cNo3jpluyt69V8Ek/arcgis/rest/services/PublicParcel/FeatureServer/0"
DATA_DIR = Path("data")
STATE_FILE = DATA_DIR / "gis_sync_state.json"
OUT_PARQUET = DATA_DIR / "alachua_parcels.parquet"
QUERY_URL = f"{LAYER_URL}/query"


#create a function here to extract and cross check metadata of GIS layer

def get_layer_metadata(layer: str) -> tuple[int| None, int]:
    """Fetch last edit epoch (ms) and maxRecordCount from ArcGIS layer JSON."""
    resp = requests.get(layer, params={'f': 'json'}, timeout=30)
    resp.raise_for_status()
    meta = resp.json()

    editting_info = meta.get('editingInfo', {})
    last_edit = editting_info.get('lastEditDate') or editting_info.get('dataLastEditDate')
    max_records = meta.get('maxRecordCount', 2000)
    return last_edit, max_records


#phase two is to download the GIS Data conditionally
def sync_gis_parcels(force: bool = False):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    saved_edit = None
    if STATE_FILE.exists() and not force and OUT_PARQUET.exists():
        state = json.loads(STATE_FILE.read_text())
        saved_edit = state.get('last_edit_date')

    last_edit, max_records = get_layer_metadata(layer = LAYER_URL)

    if last_edit == saved_edit and not force and saved_edit is not None:
        print("GIS parcels are unchanged on ArcGIS. Skipping download.")
        return False
    print(f"Fetching parcels from ArcGIS (page size: {max_records})")

    all_features = []
    offset = 0

    while True:
        params = {"where": "1=1",
        "outFields": "*", "outSR": "4326",
        "f" : "geojson", "resultOffset": offset,
        "resultRecordCount": max_records}

        resp = requests.get(QUERY_URL, timeout= 60, params = params) 
        resp.raise_for_status()
        page = resp.json()

        features = page.get("features", [])

        if not features:
            break
        all_features.extend(features)
        print(f"Downloaded {len(all_features):,} parcels...")
        if len(features) < max_records:
                break
        offset = offset + len(features)
    
    gdf = gpd.GeoDataFrame.from_features(all_features, crs = "EPSG:4326")
    gdf.to_parquet(OUT_PARQUET, index= False)

    #update JSON
    new_state = {"last_edit_date" : last_edit, "record_count" : len(all_features)}
    STATE_FILE.write_text(json.dumps(new_state, indent = 2))
    print(f"Saved {len(gdf):,} parcels to {OUT_PARQUET}")
    return True



if __name__ == "__main__":
    sync_gis_parcels()
