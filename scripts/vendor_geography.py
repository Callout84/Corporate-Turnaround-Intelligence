"""Optional offline reproducibility for Natural Earth basemap extraction.

The downloaded world source is not part of the project. The committed Brazilian
subset is sufficient for all dashboard builds without internet access.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
from urllib.request import urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.territorial import UF_DATA

COMMIT = 'ca96624a56bd078437bca8184e78163e5039ad19'
SOURCE_URL = ('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/'
              f'{COMMIT}/geojson/ne_10m_admin_1_states_provinces.geojson')
LICENSE_URL = 'https://www.naturalearthdata.com/about/terms-of-use/'


def round_coords(values):
    if isinstance(values, list):
        return [round_coords(v) for v in values]
    return round(values, 4)  # only coordinate precision is changed, not topology simplification


def convert(features):
    attributes = {uf: (name, code, region) for uf, name, code, region in UF_DATA}
    result = []
    for f in features:
        props = f['properties']
        if props['iso_a2'] != 'BR':
            continue
        uf = props['iso_3166_2'].split('-')[-1]
        name, code, region = attributes[uf]
        g = f['geometry']
        result.append({'type':'Feature', 'properties':{'uf':uf, 'name':name, 'code':code,
                                                       'region':region},
                       'geometry': {'type':g['type'], 'coordinates':round_coords(g['coordinates'])}})
    if len(result)!=27 or {f['properties']['uf'] for f in result}!=set(attributes):
        raise ValueError('Expected all 27 Brazilian UFs')
    return {'type':'FeatureCollection', 'metadata': {
        'source':'Natural Earth, Admin 1 – States, Provinces (1:10m)',
        'source_url':SOURCE_URL, 'license':'Public Domain',
        'license_url':LICENSE_URL, 'processing':'Subset Brazil; retained polygon topology; coordinates rounded to 4 decimals; added UF labels and regions.'},
        'features':sorted(result, key=lambda f:f['properties']['code'])}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-file',type=Path,help='Optional locally downloaded world GeoJSON or extracted features array')
    p.add_argument('--output',type=Path,default=Path('assets/brazil_uf.geojson'))
    a=p.parse_args()
    if a.source_file:
        data=json.loads(a.source_file.read_text(encoding='utf-8'))
    else:
        with urlopen(SOURCE_URL, timeout=60) as r:
            data=json.load(r)
    result=convert(data['features'] if isinstance(data,dict) else data)
    a.output.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print(a.output, a.output.stat().st_size,'bytes; 27 UFs')

if __name__=='__main__': main()
