import pandas as pd
import matplotlib.pyplot as plt
import geopandas as gpd
import numpy as np

#right now this script exercises some basic data exploration
# using various python libraries

sales = pd.read_csv("data/ACPA_CAMAData/Sales.txt",sep="\t")
property = pd.read_csv("data/ACPA_CAMAData/Property.txt",sep="\t")
geo = gpd.read_file("data/publicparcels/PublicParcels.shp")

geo_safe = geo.drop(columns=['geometry'])
geo.nlargest(5, 'StatedArea')[['Prop_ID', 'FULLADDR', 'StatedArea', 'Shape_Area']]

#get info on geo
geo.columns

#filter geo to just gainesville for now
gnv_zips = [
    '32601', '32603', '32605', '32606', '32607',
    '32608', '32609', '32610', '32611', '32612',
    '32641', '32653'
]
geo_gnv = (
    geo.assign(zip5=lambda x: x['POST_CODE'].astype(str).str.strip().str[:5])
       .query("zip5 in @gnv_zips")
)

#plot the shapefile quickly to see
map = geo_gnv.plot(column="Shape_Area", legend=True)
map.set_title("Areas for Gainesville Parcels")

#look at the head of the dataset(s)
sales.head( n = 10)
sales.info()
sales.Sale_Qualified.unique()

property.head( n = 10)


#look at min and max of sales data
sales.Sale_Price.max()
sales.Sale_Price.min()

sales.describe()
sales['Sale_Price'].min()
sales['Sale_Price'].max()

float(sales['Sale_Price'].max())


#get an average
sales.Sale_Price.mean(skipna=True)

#plot histograms
sales.Sale_Price.hist()

plt.show()

#######


#ok now let's join sales prices to geo
#but first let's see if there are multiple sales for each id
sales['prop_id'].value_counts()
#so above we see that there afre definitely multiple sales for property ID

#now let's see if we can keep the newest date
print("Sale_Qualified:", sales['Sale_Qualified'].value_counts(dropna=False))
print("\nSale_Vac_Imp:", sales['Sale_Vac_Imp'].value_counts(dropna=False))

# Check unit relationship between Shape_Area and StatedArea (~43,560 = sq ft vs acres)
ratio = (geo['Shape_Area'] / geo['StatedArea'].replace(0, np.nan)).median()
print(f"\nMedian Shape_Area / StatedArea ratio: {ratio:,.1f}")

# See what building / use-code columns exist in Property.txt
property.info()sales['Sale_Date'] = pd.to_datetime(sales["Sale_Date"])

(
    sales.groupby(['Sale_Qualified', 'DOR_Qual_Code'], dropna=False)['Sale_Price']
         .agg(['count', 'min', 'median', 'max'])
         .sort_values('count', ascending=False)
         .head(15)
)

sales['Sale_Vac_Imp'].unique()


# codes to keep for legitimate sales 
keep_codes = [
    "01-Qualified Examina of Deed",
    "02-Qualified Credible Eviden",
]

# Clean sales data 
sales_clean = (
    sales.query("Sale_Vac_Imp == 'No'")
         .query("Sale_Qualified == 'Q'")
         .query("Sale_Date > '2023-01-01' and Sale_Date <= '2026-12-31'")
         .query("Sale_Price > 100")
         .query("DOR_Qual_Code in @keep_codes")
         .sort_values('Sale_Date', ascending=False)
         .drop_duplicates(subset=['prop_id'], keep="first")
         )

#we have no NA prices
sales_clean['Sale_Price'].isna().sum()

#now let's clean up the geo areas
geo_sales = geo_gnv.merge(
    sales_clean,
    left_on='Prop_ID',
    right_on='prop_id',
    how='left'
)

# Peek at the 10.5-billion-acre typo(s)
geo_sales.nlargest(5, 'StatedArea')[['Prop_ID', 'FULLADDR', 'StatedArea', 'Shape_Area', 'Sale_Price']]

# Drop StatedArea and build clean acres + price_per_acre from Shape_Area
geo_sales_clean = (
    geo_sales.drop(columns=['StatedArea'])
             .assign(
                 acres=lambda x: x['Shape_Area'].where(x['Shape_Area'] >= 500) / 43560,
                 price_per_acre=lambda x: x['Sale_Price'] / x['acres'],
                 log_price_per_acre=lambda x: np.log10(x['price_per_acre'])
             )
)

#filter out sales dates beyond 3 years ago
#and also develop new metric of price per area of property 

geo_sales_new_price = (
    geo_sales.assign(
        stated_area_clean=lambda x: x['StatedArea'].replace(0, np.nan),
                 price_per_unit=lambda x: x['Sale_Price'] / x['StatedArea'],
                 log_sales=lambda x: np.log(x['price_per_unit'])
             )
)



map = geo_sales_new_price.plot(column="log_sales", legend=True)
plt.close('all')  # clears any leftover GeoPandas map figures

geo_sales_new_price['log_sales'].hist(bins=100, ax=ax)
ax.set_xlabel('log10(Price per Unit)')
plt.show()

fig, ax = plt.subplots(figsize=(10, 8))
geo_sales_new_price.plot(
    column="log_sales",
    legend=True,
    missing_kwds={"color": "lightgrey", "label": "No 2023+ sale / 0 area"},
    ax=ax
)


geo_sales_new_price['log_sales'].isna().sum()


# Leftjoin, keeping geo on the left to preserve the GeoDataFrame class
geo_sales = geo.merge(
    new_df,
    left_on='Prop_ID',
    right_on='prop_id',
    how='left'
)

print("Total parcels:        ", len(geo_sales_new_price))
print("Matched a 2023+ sale: ", geo_sales_new_price['Sale_Price'].notna().sum())
print("Missing StatedArea:   ", geo_sales_new_price['StatedArea'].isna().sum())
print("Zero StatedArea:      ", (geo_sales_new_price['StatedArea'] == 0).sum())
print("Valid finite log_sale:", np.isfinite(geo_sales_new_price['log_sales']).sum())
