from numpy import mean
from IPython.core.pylabtools import figsize
import pandas as pd
import matplotlib.pyplot as plt
import geopandas as gpd
import numpy as np


#we need this for open street maps
import osmnx as ox

#get gainesville Florida, USA
place = "Gainesville, Florida, USA"
university = "University of Florida"
boundary_gdf = ox.geocode_to_gdf(place)
boundary_UF = ox.geocode_to_gdf(university)
crs_openmaps = boundary_gdf.crs #save the crs from open street maps for later use on sales pricing
boundary_gdf.plot()
graph = ox.graph_from_place(place, network_type= "drive")
nodes, roads = ox.graph_to_gdfs(graph)

#check to see if the crs matches boundardy_gdf crs
nodes.crs == crs_openmaps

#now filter for main roads (Archer, Newberry, University, 13th street, 16th avenue)
target_rds = [
    'Archer Road',
    'Newberry Road',
    'University Avenue',
    '13th Street',
    '16th Avenue',
    '34th Street'
]
pattern = r'\b(?:' + '|'.join(target_rds) + r')\b'

bigroads = roads[
    roads['name'].fillna('').astype(str).str.contains(pattern, case=False, regex=True)
]

# Verify every street-name derivation captured
bigroads['name'].astype(str).value_counts()

#right now this script exercises some basic data exploration
# using various python libraries

#read in property code data 

#need to identify columns that need to be read as strings because they are codes
code_cols = {
    'Prop_Use_Code': 'string',
    'City_Code': 'string',
    'NBHD_Code': 'string',
    'SBDV_Code': 'string',
}
prop = pd.read_csv("data/ACPA_CAMAData/Property.txt", sep="\t", dtype=code_cols)

#explore the property data a bit
prop["Prop_Use_Code"].unique()
prop["prop_id"].is_unique
(
    prop.groupby(['Prop_Use_Code', 'Prop_Use_Desc'], dropna=False)
    .size()
    .reset_index(name ='n')
    .sort_values('n', ascending=False)
    .head(25)
    )

prop[['HtdSqFt', 'Acres']].describe()
prop['Prop_Use_Code'].unique().tolist()
sfh_codes = ['00100', '00102']  # swap to ['100', '102'] if the raw file has no leading zero

prop_sfh = prop.query("Prop_Use_Code in @sfh_codes")
prop_sfh['Prop_Use_Desc'].unique().tolist()
prop_sfh[['HtdSqFt', 'Acres']].describe()


#get the unique prop ids from the cleaned property.txt file
prop_id_filter = set(prop_sfh['prop_id'])

# we need to read in the shapefiles for gainesville and also note that the shape areas for 
#some of the elements are inflated due to error

#choose columns in the geo file to keep
keep_cols = ['Prop_ID', 'FULLADDR', 'INC_MUNI', 'POST_CODE', 'Shape_Area']
#filter geo to just gainesville for now
gnv_zips = [
    '32601', '32603', '32605', '32606', '32607',
    '32608', '32609', '32610', '32611', '32612',
    '32641', '32653'
]
#load in the shape file using the set filters for prop ID and gainesville zipcodes
geo = (
    gpd.read_file("data/publicparcels/PublicParcels.shp", columns=keep_cols)
       .assign(
           zip5=lambda x: x['POST_CODE'].astype(str).str.strip().str[:5],
           acres=lambda x: x['Shape_Area']/ 43560
       )
       .query("zip5 in @gnv_zips")
       .query("Prop_ID in @prop_id_filter")
)

# 1 row per Gainesville SFH parcel (eliminates multi-polygon cloning at the source)
gnv_parcels = (
    geo.drop(columns='geometry')
    .rename(columns={'Prop_ID': 'prop_id'})
    .drop_duplicates(subset=['prop_id'])
)

#get info on geo
geo.columns

#plot the shapefile quickly to see
mapgnv = geo.plot(column="Shape_Area", legend=True)
mapgnv.set_title("Areas for Gainesville Parcels")

# Quick schema peek (runs in ~2 ms, unlocks Tab completion on `sales['...']`)
sales_peek = pd.read_csv("data/ACPA_CAMAData/Sales.txt", sep="\t", nrows=5)
sales_peek.columns.tolist()

# now read in sales data with the same filters
sales = (
    pd.read_csv("data/ACPA_CAMAData/Sales.txt",sep="\t", 
    dtype = {'DOR_Qual_Code' : 'string', 'Sale_Page' : 'string','Sale_Book': 'string'},
    parse_dates=['Sale_Date'])
    .assign(qual_code = lambda x: x['DOR_Qual_Code'].str.strip().str.zfill(2))
    .query("prop_id in @prop_id_filter")
    )


#look at the head of the dataset(s)
sales.head( n = 10)
sales.info()
sales.Sale_Qualified.unique()

#look at min and max of sales data
sales.Sale_Price.max()
sales.Sale_Price.min()

sales.describe()
sales['Sale_Price'].min()
sales['Sale_Price'].max()


# codes to keep for legitimate sales 
keep_codes = [
    "01-Qualified Examina of Deed",
    "02-Qualified Credible Eviden",
]


# Clean sales data (keeps all unique sale dates per property in 2023–2026)
sales_clean = (
    sales.query("Sale_Vac_Imp == 'No'")
         .query("Sale_Qualified == 'Q'")
         .query("Sale_Date >= '2023-01-01' and Sale_Date <= '2026-12-31'")
         .query("Sale_Price > 100")
         .query("DOR_Qual_Code in @keep_codes")
         .sort_values('Sale_Date', ascending=False)
         .drop_duplicates(subset=['prop_id', 'Sale_Date'], keep="first")
)

print(sales["Sale_Vac_Imp"].unique())

#get an average
plt.clf()
sales_clean.Sale_Price.mean(skipna=True)
sales_clean.Sale_Price.hist()
sales_clean.Sale_Price.describe()

####### Ok now let's join sales by property and geo location 

prop_merge = prop_sfh[['prop_id', 'Parcel', 'City_Code', 'Prop_Use_Code', 'Prop_Use_Desc', 'Acres', 'HtdSqFt']]
sales_merge = (
    sales_clean.drop_duplicates(subset=['prop_id'], keep="first")
    [['prop_id', 'Sale_Date', 'Sale_Price', 'qual_code']]
)

final_geo_gnv = (
    geo.rename(columns={'Prop_ID': 'prop_id'})
    .merge(prop_merge, on = 'prop_id', how = 'left')
    .merge(sales_merge, on = 'prop_id', how = 'left')
    .assign(pricepersqft = lambda x: x['Sale_Price']/x['HtdSqFt'].where(x['HtdSqFt']>0))
    .assign(priceperacre = lambda x: x['Sale_Price']/x['Acres'].where(x['Acres']>0))
    .to_crs(crs_openmaps)
)


plt.clf()
final_geo_gnv.pricepersqft.hist()
mapgnv = final_geo_gnv.plot(column="pricepersqft", legend=True)

plt.close('all')

sold_gnv = final_geo_gnv.dropna(subset=['pricepersqft'])
vmin, vmax = sold_gnv['pricepersqft'].quantile([0.05, 0.95])
sold_pts = sold_gnv.set_geometry(sold_gnv.geometry.centroid)


fig, ax = plt.subplots(figsize=(10, 10))
# Layer 1: City boundary polygon (drawn first so roads sit on top of the fill)
boundary_gdf.plot(
    ax=ax,
    facecolor='#f4f4f4',
    edgecolor='#cecece',
    linewidth=1.5, zorder = 1
)
#layer 2 parcel shape file
final_geo_gnv.plot(ax=ax, color='#e6e6e6', linewidth=0, zorder=2)

#Layer 3: University of Florida
boundary_UF.plot(ax=ax, color = '#e69d2f', zorder = 3)


#layer 4 road network 
roads.plot(
    ax=ax,
    color='#b5b0b0',
    linewidth=0.6,
    alpha=0.5, zorder = 4
)

sold_pts.plot(
    column='pricepersqft',
    ax=ax,
    cmap='viridis',
    vmin=vmin,
    vmax=vmax,
    markersize=5,
    alpha=0.5,
    legend=True,
    legend_kwds={'label': 'Price per Sq Ft ($)', 'shrink': 0.6}, 
    zorder = 5
)

# Layer 6: Main Driveable road network
bigroads.plot(
    ax=ax,
    color='#090808',
    linewidth=1,
    alpha=1,
    zorder = 6
)


ax.set_title('Gainesville Single-Family Sales ($ / Sq Ft, 2023–2026)')
ax.set_axis_off()
plt.tight_layout()

#alright let's examine the sales records by year
gnv_df = (
    gnv_parcels
    .merge(prop_merge, on='prop_id', how='left')
    .merge(sales_clean[['prop_id', 'Sale_Date', 'Sale_Price', 'qual_code']], on='prop_id', how='inner')
    .assign(
        pricepersqft=lambda x: x['Sale_Price'] / x['HtdSqFt'].where(x['HtdSqFt'] > 0),
        priceperacre=lambda x: x['Sale_Price'] / x['Acres'].where(x['Acres'] > 0),
    )
)


#let's drop NAs in sale date and parse the dates into months and year 
gnv_df2 = (gnv_df.dropna(subset='Sale_Date')
    .assign(Sale_Month = lambda x: pd.DatetimeIndex(x['Sale_Date']).month)
    .assign(Sales_Year = lambda x: pd.DatetimeIndex(x['Sale_Date']).year)
    .groupby('Sales_Year').size()
    )


fig,ax = plt.subplots(figsize = (8,5))
gnv_df2.plot(kind = 'bar',ax = ax, color  = 'steelblue')
ax.set_title('Sales Records by Year')
ax.set_xlabel('Year')
ax.set_ylabel('Count')


#ok now let's ask the question, in the past 4 years
#which houses have sold multiple times and are
#the houses that sell often cheaper or pricier?

sale_frequency_price = (gnv_df.dropna(subset=['pricepersqft', 'Sale_Date'])
    .assign(Sale_Month = lambda x: pd.DatetimeIndex(x['Sale_Date']).month)
    .assign(Sales_Year = lambda x: pd.DatetimeIndex(x['Sale_Date']).year)
    .assign(id_col = lambda x: range(1, len(x)+ 1))
    .groupby(['prop_id']).agg(total_count = ('id_col', 'count'),
    median_price = ('pricepersqft', 'median'))
    )


#check the distribution of the sales counts by parcel id
sale_frequency_price.value_counts('total_count')
sale_frequency_price.groupby("total_count").agg(median_price = ('median_price', 'median'))


#ok we have some outliers, let's filter for the the parcels with 7 sales in 4 years...str
sevensales_ids = sale_frequency_price.query("total_count == 7").index

#now let's just pull the prop id for these
wtf = (
    gnv_df.query("prop_id in @sevensales_ids")
    .sort_values(["prop_id", "Sale_Date"])
)
wtf.to_dict(orient='list')
wtf[['Acres','City_Code', 'Prop_Use_Code','Sale_Date',
'qual_code','pricepersqft','Prop_Use_Desc','INC_MUNI']].to_dict(orient='list')