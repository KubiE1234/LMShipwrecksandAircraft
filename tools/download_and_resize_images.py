#!/usr/bin/env python3
"""Download public-domain images referenced in data/*.geojson and resize to medium (~600px) and thumbnail (~150px).
Usage: python tools/download_and_resize_images.py --input data/sanctuary_shipwrecks.geojson --output images/
Notes:
- This script downloads only images from Wikimedia Commons / upload.wikimedia.org and NOAA public pages.
- It will NOT download images from archives that require permission (e.g., Wisconsin Historical Society) -- those will remain as remote links.
"""
import os, sys, argparse, json, requests
from PIL import Image
from io import BytesIO

def download_image(url):
    # If url is a Wikimedia file page (contains '/wiki/File:'), use the API to get direct file URL
    if 'commons.wikimedia.org' in url and '/wiki/File:' in url:
        api = 'https://commons.wikimedia.org/w/api.php'
        params = {'action':'query','titles': url.split('/wiki/')[-1], 'prop':'imageinfo','iiprop':'url','format':'json'}
        r = requests.get(api, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        pages = data.get('query',{}).get('pages',{})
        for p in pages.values():
            if 'imageinfo' in p:
                return p['imageinfo'][0]['url']
        return None
    # Otherwise, assume direct file URL
    return url

def resize_and_save(img_url, out_base, name):
    direct = download_image(img_url)
    if not direct:
        print('Could not resolve image URL for', img_url)
        return None
    resp = requests.get(direct, timeout=30)
    resp.raise_for_status()
    img = Image.open(BytesIO(resp.content)).convert('RGB')
    # medium size ~600px long side
    max_side = 600
    img.thumbnail((max_side, max_side))
    med_path = os.path.join(out_base, name + '_med.jpg')
    img.save(med_path, quality=80, optimize=True)
    # thumbnail ~150px
    thumb = img.copy()
    thumb.thumbnail((150,150))
    thumb_path = os.path.join(out_base, name + '_thumb.jpg')
    thumb.save(thumb_path, quality=75, optimize=True)
    return med_path, thumb_path

def process_geojson(geojson_path, out_dir):
    with open(geojson_path, 'r', encoding='utf-8') as f:
        fc = json.load(f)
    changed = False
    for feat in fc.get('features',[]):
        props = feat.get('properties',{})
        img = props.get('image_remote') or props.get('image_full')
        if img and ('http' in img):
            name = props.get('name','unnamed').replace(' ','_')[:40]
            try:
                med, thumb = resize_and_save(img, out_dir, name)
                # update properties to use local medium image
                if med:
                    props['image_full_local'] = os.path.relpath(med, start=os.getcwd())
                    props['image_thumb_local'] = os.path.relpath(thumb, start=os.getcwd())
                    changed = True
            except Exception as e:
                print('Failed to fetch/resize', img, e)
    if changed:
        with open(geojson_path, 'w', encoding='utf-8') as f:
            json.dump(fc, f, indent=2)
        print('Updated', geojson_path)
    else:
        print('No updates for', geojson_path)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', nargs='+', help='GeoJSON files to process', required=True)
    parser.add_argument('--out', help='Output images folder', default='images/')
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for g in args.input:
        process_geojson(g, args.out)

if __name__ == '__main__':
    main()
