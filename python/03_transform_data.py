#this script begins the transformation phase of this ETL

import pandas as pd
import geopandas as gpd
import pathlib as Path

#inputs
DATA_DIRECT = "data/ACPA_CAMAData/" 
PARQUET_INPUT = "data/alachua_parcels.parquet"
CAMA_DATA = "data/ACPA_CAMAData/"
CAMA_LAND = "data/ACPA_CAMAData/Land.txt"
CAMA_PROPERTY = "data/ACPA_CAMAData/Property.txt"
CAMA_SALES = "data/ACPA_CAMAData/Sales.txt"

#output folder
GNV_SALES_CLEAN = "data/outputGEO/"

land = pd.read_csv(CAMA_LAND, delimiter='\t')
property = pd.read_csv(CAMA_PROPERTY, delimiter='\t')
sales = pd.read_csv(CAMA_SALES, delimiter='\t')

pd.read_csv("data/ACPA_CAMAData/Permits.txt", delimiter='\t',encoding="cp1252")

