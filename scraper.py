import uuid
import json, re, os, time, urllib.request, urllib.error, gzip, ssl

import random
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15"
]

from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock

OUT_DIR = os.path.join(os.path.dirname(__file__), 'frontend')
ROOT_DIR = os.path.dirname(__file__)

API = 'https://store-api.shwapno.com/en/api'
# Since 2026-09-16 the API answers 403 to anything that does not send the app's own User-Agent.
# If it breaks again: compare with what the app on the phone sends (GroceryGOD AGENTS.md, "Shwapno app API").
APP_UA = 'shwapno.flutter.android'
HEADERS = {
    "User-Agent": APP_UA,
    "Accept": "application/json",
    "client-type": "App",
    "customer": str(uuid.uuid4()),
    "app-secret": "Ak2T/rk/AcGPU6V7yoYGB6YQDUSg2xrYO+3u7UMY2SI=",
    "accept-encoding": "gzip",
    "device-type": "Mobile",
    "content-type": "application/json",
    "appdevicetoken": str(uuid.uuid4()),
}

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

MAX_WORKERS = 8
MAX_PAGES_PER_CAT = 50
MIN_API_PRODUCTS = 1000   # fewer means the API is blocked or down
seen_ids = set()
seen_lock = Lock()
all_products = []
products_lock = Lock()

def req(path, attempt=1):
    h = dict(HEADERS)
    url = API + path
    r = urllib.request.Request(url, headers=h, method='GET')
    try:
        with urllib.request.urlopen(r, timeout=20, context=SSL_CTX) as resp:
            raw = resp.read()
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)
            return json.loads(raw.decode('utf-8'))
    except urllib.error.HTTPError as e:
        why = f'HTTP {e.code}'
    except Exception as e:
        why = f'{type(e).__name__}: {e}'
    if attempt < 3 and why != 'HTTP 404':
        time.sleep(attempt * 2)
        return req(path, attempt + 1)
    print(f'[WARN] {path}: {why}')
    return None

def parse_unit(name, unit, uom_type, uom_options, price_value):
    t = name.lower()
    unit_lower = (unit or '').lower()

    if uom_type == 20 and uom_options:
        opt = uom_options[0]
        opt_name = opt.get('name', '').lower()
        opt_price = opt.get('price', {})
        actual_price = opt_price.get('unitPriceValue') or opt_price.get('priceValue') or price_value
        m_weight = re.search(r'(\d+(\.\d+)?)\s*(kg|gm|g)', opt_name)
        if m_weight:
            v = float(m_weight.group(1))
            unit_type = m_weight.group(3)
            if unit_type in ('gm', 'g'):
                return 'kg', actual_price / v * 1000, actual_price
            else:
                return 'kg', actual_price / v, actual_price
        if 'pc' in opt_name or 'piece' in opt_name:
            return 'piece', actual_price, actual_price
        return 'kg', actual_price, actual_price

    t_clean = re.sub(r'\(?[+\-\u00b1]\d+\s*(gm|g|kg|ml|ltr|l)?\)?', '', t)

    m = re.search(r'(\d+(\.\d+)?)\s*(kg|gm|gram|g)\b', t_clean)
    if m:
        v = float(m.group(1))
        unit_type = m.group(3)
        if unit_type in ('gm', 'gram', 'g'):
            return 'kg', price_value / v * 1000, price_value
        else:
            return 'kg', price_value / v, price_value

    m = re.search(r'(\d+(\.\d+)?)\s*(ltr|liter|l|ml)\b', t_clean)
    if m:
        v = float(m.group(1))
        if m.group(3) == 'ml':
            return 'liter', price_value / v * 1000, price_value
        else:
            return 'liter', price_value / v, price_value

    if uom_type == 10:
        return 'piece', price_value, price_value

    discrete_keywords = ['pc', 'piece', 'hali', 'dozen', 'pkt', 'pack', 'each', 'bottle', 'can', 'box']
    if any(x in t_clean for x in discrete_keywords):
        return 'piece', price_value, price_value

    if unit_lower in ('kg', 'kilogram'):
        return 'kg', price_value, price_value

    return 'piece', price_value, price_value

def scrape_category(cat_id, cat_name, parent_name):
    page = 1
    local_products = []
    today = datetime.now().strftime('%Y-%m-%d')
    while page <= MAX_PAGES_PER_CAT:
        path = f'/catalog/getcategoryproducts/{cat_id}?PageNumber={page}'
        resp = req(path)
        if resp is None:
            break
        data = resp.get('data')
        if not data:
            break
        products = data.get('products', [])
        if not products:
            break
        for p in products:
            pid = p.get('id', '')
            if not pid:
                continue
            with seen_lock:
                if pid in seen_ids:
                    continue
                seen_ids.add(pid)

            price_obj = p.get('price', {})
            price_value = price_obj.get('priceValue', 0) or 0
            old_price_value = price_obj.get('oldPriceValue')
            if old_price_value == 0:
                old_price_value = None

            unit_str = p.get('unit', '')
            uom_type = p.get('uomType', 10)
            uom_options = p.get('uomOptions', [])

            if not unit_str and uom_type == 20 and uom_options:
                unit_str = uom_options[0].get('name', '')
            if not unit_str:
                unit_str = p.get('sku', '')

            norm_unit, norm_price, display_price = parse_unit(
                p.get('name', ''), unit_str, uom_type, uom_options, price_value
            )

            picture = p.get('picture', {})
            image_url = ''
            if picture:
                large = picture.get('largeDeviceUrl', {})
                image_url = large.get('imageUrl', '')

            discount_text = ''
            if old_price_value and old_price_value > price_value:
                pct = round((old_price_value - price_value) / old_price_value * 100)
                discount_text = f'{pct}% OFF'

            product = {
                'id': pid,
                'name': p.get('name', ''),
                'store': 'shwapno',
                'category': cat_name,
                'category_path': f'{parent_name} > {cat_name}',
                'unit': unit_str or p.get('sku', ''),
                'unit_type': norm_unit,
                'current_price': price_value,
                'normalized_price': round(norm_price, 2),
                'display_price': display_price,
                'old_price': old_price_value,
                'discount_text': discount_text,
                'image': image_url,
                'url': p.get('seName', ''),
                'rating': p.get('ratingAverage', 0),
                'total_reviews': p.get('totalReviews', 0),
                'is_best_seller': p.get('isBestSeller', False),
                'is_new': p.get('isNew', False),
                'uom_type': uom_type,
                'stock': p.get('stock', ''),
                'first_seen': today,
                'last_seen': today,
                'price_history': {today: price_value},
                'hist_count': 1
            }
            local_products.append(product)

        total_pages = data.get('totalPages', 1)
        page += 1
        if page > total_pages:
            break

    return local_products

def build_category_list():
    script_dir = os.path.dirname(__file__)
    ids_path = os.path.join(script_dir, 'category_ids.json')
    with open(ids_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    cats = []
    for r in data.get('results', []):
        leaf = r.get('leaf', {})
        cid = r.get('id')
        cname = leaf.get('title', '')
        pname = leaf.get('parent', '')
        if cid and cname:
            cats.append((cid, cname, pname))

    # Categories the app added since category_ids.json was made
    known = {r.get('leaf', {}).get('url', '').lower() for r in data.get('results', [])}

    def leaves(items, parent=''):
        for i in items:
            if i.get('childMenuItems'):
                yield from leaves(i['childMenuItems'], i['title'])
            elif i['url'].lower() not in known:
                yield i['url'], i['title'], parent
    for slug, title, parent in leaves((req('/common/megamenutree') or {}).get('data') or []):
        cid = ((req('/' + slug) or {}).get('data') or {}).get('id')
        print(f'  new category {parent} > {title}: {cid or "no id, skipped"}')
        if cid:
            cats.append((cid, title, parent))
    return cats

def generate_manifest(products):
    parent_sub_map = {}
    for p in products:
        path = p.get('category_path', '')
        if ' > ' in path:
            parts = path.split(' > ')
            parent = parts[0].strip() if parts[0].strip() else (parts[1].strip() if len(parts) > 1 else 'Other')
            child = parts[1].strip() if len(parts) > 1 else p.get('category', 'Other')
        else:
            parent = p.get('category', 'Other')
            child = p.get('category', 'Other')

        if parent not in parent_sub_map:
            parent_sub_map[parent] = set()
        parent_sub_map[parent].add(child)

    tree = []
    for parent, subs in sorted(parent_sub_map.items()):
        sub_list = [{'name': s, 'seName': s.lower().replace(' ', '-')} for s in sorted(subs)]
        tree.append({
            'name': parent,
            'subCategories': sub_list
        })

    manifest = {
        'store': 'Shwapno',
        'app_id': 'com.shwapno',
        'api_base': 'https://store-api.shwapno.com/en/api',
        'headers': {
            'User-Agent': APP_UA,
            'Accept': 'application/json',
            'client-type': 'App',
            'app-secret': 'Ak2T/rk/AcGPU6V7yoYGB6YQDUSg2xrYO+3u7UMY2SI='
        },
        'pagination': {'PageNumber': '{n}', 'PageSize': 50},
        'category_tree': tree,
        'total_categories': len(tree),
        'total_products': len(products),
        'captured_at': datetime.now().isoformat()
    }
    return manifest

def merge_historical_data(new_products):
    today = datetime.now().strftime('%Y-%m-%d')
    json_path = os.path.join(OUT_DIR, 'shwapno_products.json')

    id_by_url = {p['url']: p['id'] for p in new_products if p.get('url')}
    existing_products = {}
    if os.path.exists(json_path):
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                old_list = json.load(f)
                for item in old_list:
                    if isinstance(item, dict) and 'id' in item:
                        # Website prices carry ids like sh_<app id> or sh_<name>: the same products under another id
                        if item['id'].startswith('sh_'):
                            item['id'] = id_by_url.get(item.get('url')) or re.sub(r'^sh_(?=[0-9a-f]{24}$)', '', item['id'])
                        twin = existing_products.get(item['id'])
                        if twin:
                            hist = {**(twin.get('price_history') or {}), **(item.get('price_history') or {})}
                            item = max(twin, item, key=lambda i: i.get('last_seen') or '')
                            item['price_history'] = dict(sorted(hist.items()))
                            item['first_seen'] = min(hist, default=item.get('first_seen'))
                        existing_products[item['id']] = item
        except Exception as e:
            print(f'Warning: could not read existing dataset for historical merge: {e}')

    if not new_products:
        print('[WARN] 0 new products scraped. Retaining existing master dataset to prevent data loss.')
        return list(existing_products.values())

    merged = []
    scraped_ids = set()

    for p in new_products:
        pid = p['id']
        scraped_ids.add(pid)
        curr_price = p['current_price']

        if pid in existing_products:
            old_item = existing_products[pid]
            price_hist = old_item.get('price_history') or {}
            if not isinstance(price_hist, dict):
                price_hist = {}

            # Append/update today's price point
            price_hist[today] = curr_price

            first_seen = old_item.get('first_seen') or today

            old_item.update(p)
            old_item['first_seen'] = first_seen
            old_item['last_seen'] = today
            old_item['price_history'] = price_hist
            old_item['hist_count'] = len(price_hist)
            prices = list(price_hist.values())
            old_item['min_price'] = min(prices)
            old_item['max_price'] = max(prices)
            old_item['avg_price'] = round(sum(prices) / len(prices), 2)
            merged.append(old_item)
        else:
            p['first_seen'] = today
            p['last_seen'] = today
            p['price_history'] = {today: curr_price}
            p['hist_count'] = 1
            p['min_price'] = curr_price
            p['max_price'] = curr_price
            p['avg_price'] = curr_price
            merged.append(p)

    # Retain items seen previously that weren't in today's scrape
    for pid, old_item in existing_products.items():
        if pid not in scraped_ids:
            price_hist = old_item.get('price_history') or {}
            old_item['hist_count'] = len(price_hist)
            merged.append(old_item)

    # Save daily snapshot to history directory (only when valid data exists)
    if new_products:
        hist_dir = os.path.join(OUT_DIR, 'history')
        os.makedirs(hist_dir, exist_ok=True)
        snapshot_path = os.path.join(hist_dir, f'shwapno_products_{today}.json')
        with open(snapshot_path, 'w', encoding='utf-8') as f:
            json.dump(new_products, f, indent=2, ensure_ascii=False)
        print(f'Saved daily snapshot: {snapshot_path} ({len(new_products)} products)')

    return merged

def load_snapshot(path):
    """Products already scraped elsewhere, as {name, category, unit, unit_type, price, normalized_price, image, url}.

    Fallback for when the app API is blocked (2026-09-16 to 2026-12-25): the orchestrator passes in the
    prices its website scrape collected. Known products keep their id, so their history continues.
    """
    def key(name):
        return re.sub(r'[^a-z0-9]', '', name.lower())
    def slug(url):
        return re.sub(r'^https?://www\.shwapno\.com/|\?.*$', '', url or '')
    known, by_url = {}, {}
    try:
        with open(os.path.join(OUT_DIR, 'shwapno_products.json'), encoding='utf-8') as f:
            items = json.load(f)
        known = {key(i['name']): i for i in items}
        by_url = {i['url']: i for i in items if i.get('url')}
    except Exception as e:
        print(f'[WARN] no existing dataset to match against: {e}')
    with open(path, encoding='utf-8') as f:
        rows = json.load(f)
    out, used = [], set()
    for r in rows:
        old = by_url.get(slug(r['url'])) or known.get(key(r['name']), {})
        pid = old.get('id') or re.sub(r'^sh_', '', r['id'])
        if pid in used:
            continue
        used.add(pid)
        out.append({
            'id': pid, 'name': r['name'], 'store': 'shwapno',
            'category': old.get('category') or r['category'],
            'category_path': old.get('category_path') or r['category'],
            'unit': r['unit'], 'unit_type': r['unit_type'],
            'current_price': r['price'], 'normalized_price': r['normalized_price'], 'display_price': r['price'],
            'old_price': None, 'discount_text': '', 'image': r['image'],
            'url': slug(r['url']) or old.get('url', ''),
            'rating': old.get('rating', 0), 'total_reviews': old.get('total_reviews', 0),
            'is_best_seller': old.get('is_best_seller', False), 'is_new': not old,
            'uom_type': old.get('uom_type'), 'stock': 'InStock',
        })
    print(f'Snapshot: {len(out)} products, {sum(1 for p in out if not p["is_new"])} matched to existing ids')
    return out

def scrape_api():
    cat_list = build_category_list()
    print(f'Scraping {len(cat_list)} subcategories with {MAX_WORKERS} workers...')

    futures = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for cid, cname, pname in cat_list:
            f = ex.submit(scrape_category, cid, cname, pname)
            futures[f] = (cname, pname)

        for f in as_completed(futures):
            cname, pname = futures[f]
            try:
                result = f.result()
                with products_lock:
                    all_products.extend(result)
                print(f'  {pname} > {cname}: {len(result)} products')
            except Exception as e:
                print(f'  {pname} > {cname}: ERROR - {e}')

def main():
    start = time.time()
    snapshot = os.environ.get('SHWAPNO_SNAPSHOT')
    scrape_api()
    if len(all_products) < MIN_API_PRODUCTS and snapshot and os.path.exists(snapshot):
        print(f'[WARN] the app API gave only {len(all_products)} products; using the website prices instead')
        all_products[:] = load_snapshot(snapshot)
    if not all_products:
        # Leave every file alone: a rewritten manifest used to look like a successful run
        raise SystemExit('[FAIL] 0 products scraped (store-api.shwapno.com blocked?). Dataset unchanged.')

    elapsed = time.time() - start
    print(f'\nScraped {len(all_products)} unique products in {elapsed:.1f}s')

    os.makedirs(OUT_DIR, exist_ok=True)

    # Merge daily scraped products with accumulated historical data
    final_products = merge_historical_data(all_products)

    if not final_products:
        print('[ERROR] Master product list is empty. Aborting save.')
        return

    # Save shwapno_data.js
    data_js_path = os.path.join(OUT_DIR, 'shwapno_data.js')
    with open(data_js_path, 'w', encoding='utf-8') as f:
        f.write('window.shwapno_data = ')
        json.dump(final_products, f, indent=2, ensure_ascii=False)
        f.write(';\n')
    print(f'Saved: {data_js_path}')

    # Save shwapno_products.json
    data_json_path = os.path.join(OUT_DIR, 'shwapno_products.json')
    with open(data_json_path, 'w', encoding='utf-8') as f:
        json.dump(final_products, f, indent=2, ensure_ascii=False)
    print(f'Saved master products dataset ({len(final_products)} total products): {data_json_path}')

    # Save shwapno_manifest.js
    manifest = generate_manifest(final_products)
    js_manifest = 'window.shwapno_manifest = ' + json.dumps(manifest, indent=2, ensure_ascii=False) + ';\n'
    with open(os.path.join(OUT_DIR, 'shwapno_manifest.js'), 'w', encoding='utf-8') as f:
        f.write(js_manifest)
    with open(os.path.join(ROOT_DIR, 'shwapno_manifest.js'), 'w', encoding='utf-8') as f:
        f.write(js_manifest)
    print(f'Saved: shwapno_manifest.js')

if __name__ == '__main__':
    main()
