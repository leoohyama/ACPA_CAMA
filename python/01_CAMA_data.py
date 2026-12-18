#this script pulls CAMA data for Alachua county
#it can also be re-run to update the CAMA data

import json
import zipfile
from pathlib import Path
import requests

#set up link to data
CAMA_URL = "https://s3.amazonaws.com/acpa.cama/ACPA_CAMAData.zip"
#set up data
DATA_DIR = Path("data/ACPA_CAMAData")
ZIP_PATH = Path("data/ACPA_CAMAData.zip")
#this json will show when the last date modified was listed for the file
STATE_FILE = Path("data/cama_sync_state.json")


#ok we build a function called 'sync_cama_data'
#the default arg force will be a boolean value of FALSE
#force can be turned to TRUE to overide and download a CAMA file
#regardless of date modified
def sync_cama_data(force: bool = False):
    #make a data directory 
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    #make a list or dict that is empty, we fill it in later
    headers = {}
#if there is a state file (json receipt of data) and force is not TRUE
    if STATE_FILE.exists() and not force:
        #then load the state file into memory
        state = json.loads(STATE_FILE.read_text())

        #grab the etag and last modified values from the state object and assign it to 
        # #headers    
        if state.get('etag'):
            headers["If-None-Match"] = state["etag"]
        if state.get('last_modified'):
            headers["If-Modified-Since"] = state["last_modified"]
    
    #now we assign resp a connection to the CAMA data in Amazon S3
    #and keep the connection open, we are specifically opening a connection to the 
    # same headers that we specified from the state json
    with requests.get(CAMA_URL, stream= True,
     headers=headers, timeout=60) as resp:
        if resp.status_code == 304:
            print("CAMA zip is unchanged on S3. Skipping download.")
            return False
        #now check if resp gave us a 4XX or 5XX code (meaning data there) 
        #and print the message that download will begin
        resp.raise_for_status()
        print(f"New version detected (Last-Modified: {resp.headers.get('Last-Modified')}). Downloading...")

        #now we assign another object as f and open the zipfile directory where
        # we download the data, note a zipfile so it is in binary 
        with open(ZIP_PATH, 'wb') as f:
            #we loop for every chunk that is avaialble and we set the chunk size to 1mb
            # basically for the contents in the zipfile hosted on the S3 we download/write
            # that data to the zipath
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)

        #now we assign zf as the path to the downloaded file object
        with zipfile.ZipFile(ZIP_PATH, 'r') as zf:
            #we extract that into the data directory where data for analyses sit
            zf.extractall(DATA_DIR)
        
        #now we need to create or update the state file
        newstate = {
            'etag' : resp.headers.get('etag'),
            "last_modified": resp.headers.get('Last-Modified'),
            "content_length": resp.headers.get('Content-Length')
        }
        STATE_FILE.write_text(json.dumps(newstate, indent=2))
        print(f"Extracted updated files to {DATA_DIR}")
        return True

if __name__ == "__main__":
    sync_cama_data()

