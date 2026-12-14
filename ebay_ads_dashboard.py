import streamlit as st
import requests
import re
import time
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse
import numpy as np
import pandas as pd
from io import BytesIO

plt.rcParams['axes.unicode_minus'] = False

@st.cache_resource
def _setup_cjk_font():
    """Register a CJK font once per server session."""
    import os, glob
    from matplotlib import font_manager

    # 1. Use system font installed by packages.txt (fonts-noto-cjk on Streamlit Cloud)
    sys_patterns = [
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf',
        '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
    ]
    for p in sys_patterns:
        if os.path.exists(p):
            font_manager.fontManager.addfont(p)
            return ['Noto Sans CJK SC', 'Noto CJK SC', 'DejaVu Sans']

    # 2. Download OTF as fallback (Streamlit Cloud GitHub raw, ~9 MB)
    font_path = '/tmp/NotoSansSC-Regular.otf'
    if not os.path.exists(font_path):
        try:
            _r = requests.get(
                'https://github.com/googlefonts/noto-cjk/raw/main/Sans/OTF/SimplifiedChinese/NotoSansSC-Regular.otf',
                timeout=30)
            if _r.status_code == 200 and len(_r.content) > 500000:
                with open(font_path, 'wb') as _f:
                    _f.write(_r.content)
        except Exception:
            pass
    if os.path.exists(font_path):
        font_manager.fontManager.addfont(font_path)
        return ['Noto Sans SC', 'Microsoft YaHei', 'SimHei', 'DejaVu Sans']

    return ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']

plt.rcParams['font.family'] = _setup_cjk_font()

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
}


def _ebay_get(url: str, timeout: int = 15):
    """Route www.ebay.com page requests through ScraperAPI when key is available."""
    try:
        key = st.secrets.get("SCRAPER_API_KEY", "")
    except Exception:
        key = ""
    if key:
        proxy = (f"http://api.scraperapi.com"
                 f"?api_key={key}&url={requests.utils.quote(url, safe='')}")
        return requests.get(proxy, timeout=timeout + 15)
    return requests.get(url, headers=HEADERS, timeout=timeout)


CATEGORY_KEYWORDS = {
    # Parts & Accessories
    'Auto Parts & Accessories': [
        'car', 'auto', 'truck', 'motor', 'engine', 'engines', 'vehicle', 'automotive',
        'oem', 'bumper', 'headlight', 'brake', 'brakes', 'suspension', 'exhaust', 'obd',
        'oil', 'fuel', 'filter', 'steering', 'gear', 'gearbox', 'transmission', 'differential',
        'radiator', 'gasket', 'alternator', 'starter', 'coolant', 'thermostat', 'wiper',
        'throttle', 'caliper', 'rotor', 'strut', 'axle', 'intake', 'timing', 'spark',
        'valve', 'piston', 'cylinder', 'manifold', 'sensor', 'diesel', 'carburetor',
        'muffler', 'catalytic', 'horsepower', 'rpm',
        'chevrolet', 'chevy', 'ford', 'dodge', 'toyota', 'honda', 'jeep', 'subaru',
        'bmw', 'mercedes', 'audi', 'nissan', 'hyundai', 'kia', 'ram', 'gmc',
        # DE
        'kfz', 'fahrzeug', 'bremsscheibe', 'ersatzteil', 'fahrzeugteil', 'auspuff',
        'kraftstoff', 'lenkung', 'getriebe', 'stoßdämpfer', 'motoröl', 'kühlmittel',
    ],
    'Cycling Parts & Accessories': ['shimano', 'sram', 'derailleur', 'handlebar', 'saddle', 'cassette',
                                     'chainring', 'pedal', 'fork', 'stem', 'crankset',
                                     'fahrrad', 'fahrradteile', 'schaltung', 'sattel', 'lenker'],
    'Electric Bikes': ['electric bike', 'ebike', 'e-bike', 'electric bicycle', 'electric scooter',
                        'elektrofahrrad', 'e-fahrrad', 'pedelec', 'elektroroller'],
    # Home & Garden
    'Home & Garden': ['furniture', 'chair', 'table', 'lamp', 'decor', 'sofa', 'rug', 'curtain',
                       'garden', 'outdoor', 'patio', 'pillow', 'bedding', 'mattress', 'shelf',
                       # DE
                       'möbel', 'stuhl', 'tisch', 'lampe', 'teppich', 'vorhang', 'garten',
                       'terrasse', 'kissen', 'bettwäsche', 'matratze', 'regal', 'deko'],
    'Plants & Succulents': ['succulent', 'cactus', 'aloe', 'echeveria', 'haworthia', 'sedum',
                             'lithops', 'plant', 'live plant', 'bonsai', 'orchid',
                             'pflanze', 'sukkulente', 'kaktus', 'orchidee'],
    # Electronics
    'Electronics': ['phone', 'laptop', 'tablet', 'camera', 'computer', 'monitor', 'keyboard',
                     'gpu', 'cpu', 'motherboard', 'iphone', 'samsung', 'apple', 'gaming', 'console', 'ps5', 'xbox',
                     # DE
                     'handy', 'smartphone', 'kamera', 'drucker', 'fernseher', 'bildschirm',
                     'tastatur', 'maus', 'kopfhörer', 'lautsprecher', 'speicher', 'festplatte'],
    # Business & Industrial
    'Business & Industrial': ['industrial', 'commercial', 'machinery', 'equipment', 'cnc',
                               'pneumatic', 'hydraulic', 'forklift', 'compressor', 'generator', 'welder',
                               'maschine', 'industrie', 'gewerbe', 'kompressor', 'schweißgerät'],
    # Lifestyle — Sports
    'Sports & Outdoors': ['fitness', 'gym', 'treadmill', 'dumbbell', 'yoga', 'running', 'weight',
                           'hiking', 'camping', 'fishing', 'hunting', 'ski', 'golf',
                           # DE
                           'hantel', 'laufband', 'wandern', 'angeln', 'jagd', 'gewichte',
                           'krafttraining', 'fitnessstudio', 'sportgerät'],
    # Lifestyle — Health & Beauty
    'Health & Beauty': ['skincare', 'makeup', 'perfume', 'vitamin', 'supplement', 'hair',
                         'serum', 'moisturizer', 'shampoo', 'nail',
                         # DE
                         'hautpflege', 'kosmetik', 'parfüm', 'nahrungsergänzung',
                         'haarfarbe', 'feuchtigkeitscreme', 'nagel', 'gesichtspflege'],
    # Lifestyle — Toys & Hobbies
    'Toys & Hobbies': ['toy', 'lego', 'diecast', 'model kit', 'hobby', 'puzzle', 'board game',
                        'action figure', 'funko', 'barbie',
                        # DE
                        'spielzeug', 'brettspiel', 'actionfigur', 'puppe', 'modellbausatz'],
    # Fashion
    'Clothing & Shoes': ['shirt', 'dress', 'pants', 'jacket', 'shoes', 'hoodie', 'sneaker',
                          'jeans', 'coat', 'boots', 'sandal', 'nike', 'adidas',
                          # DE
                          'hemd', 'hose', 'jacke', 'kleid', 'schuhe', 'pullover',
                          'mantel', 'stiefel', 'sandalen', 'kleidung', 'mode'],
    'Jewelry & Watches': ['ring', 'necklace', 'bracelet', 'earring', 'gold', 'silver', 'diamond',
                           'watch', 'rolex', 'cartier', 'pendant', 'gemstone',
                           # DE
                           'kette', 'armband', 'ohrringe', 'diamant', 'uhr', 'anhänger', 'edelstein'],
    # Collectibles
    'Trading Cards': ['card', 'cards', 'pokemon', 'psa', 'bgs', 'cgc', 'graded', 'tcg', 'mtg', 'yugioh',
                       'rookie', 'holo', 'booster', 'sealed', 'sports card', 'charizard', 'refractor',
                       'collectable', 'collectables', 'collectible', 'collectibles', 'antique',
                       'railroad', 'vintage card', 'trading',
                       # DE
                       'karte', 'karten', 'sammelkarte', 'sammelkarten', 'spielkarte', 'tauschkarte'],
    'Coins & Paper Money': ['coin', 'silver dollar', 'gold coin', 'bullion', 'numismatic',
                             'pcgs', 'ngc', 'proof', 'mint', 'currency', 'banknote',
                             # DE
                             'münze', 'münzen', 'goldmünze', 'silbermünze', 'banknote', 'numismatik'],
    'Comics & Memorabilia': ['comic', 'marvel', 'dc comics', 'autograph', 'signed', 'memorabilia',
                              'vintage', 'antique', 'stamp', 'collectible',
                              # DE
                              'briefmarke', 'briefmarken', 'autogramm', 'signiert', 'sammlerstück'],
    # Musical Instruments
    'Musical Instruments': ['guitar', 'bass', 'piano', 'keyboard', 'drum', 'violin', 'fender',
                             'gibson', 'marshall', 'amp', 'amplifier', 'saxophone',
                             # DE
                             'gitarre', 'schlagzeug', 'geige', 'klavier', 'saxophon', 'verstärker'],
    # Books & Media
    'Books & Media': ['book', 'dvd', 'blu-ray', 'vinyl', 'record', 'magazine', 'novel', 'textbook',
                       # DE
                       'buch', 'bücher', 'schallplatte', 'zeitschrift', 'roman', 'lehrbuch'],
}

COMPETITOR_MAP = {
    'Electric Bikes': {
        'single': ['Rad Power Bikes', 'Aventon', 'Lectric', 'Himiway', 'Velotric', 'Juiced'],
        'multi': [('Trek', 'electric bike'), ('Yamaha', 'electric bike'), ('Specialized', 'electric bike')],
    },
    'Succulents & Cacti': {
        'single': ['Leaf & Clay', 'Mountain Crest Gardens', 'Succulents Box', 'Planet Desert'],
        'multi': [],
    },
}

QUADRANT_INFO = {
    '右上': {
        'label': '高ASP + 垂直',
        'strategy': 'PLP手动 + PLP自动 + OA',
        'reason': '高利润支撑CPC，垂直品类关键词集中；手动词精准控ROAS，自动词补长尾，OA引外站高价流量',
    },
    '左上': {
        'label': '高ASP + 铺货',
        'strategy': 'PLG + PLP自动(高价品) + OA',
        'reason': 'SKU多品类杂，手动关键词维护成本极高；PLG全覆盖+Smart Targeting托管高价品，OA整店推广',
    },
    '右下': {
        'label': '低ASP + 垂直',
        'strategy': 'PLG → PLP手动(爆款) + PLP自动',
        'reason': '低单价CPC风险高；先用PLG测爆款，有出单记录后对爆款单独开手动词，Smart Targeting补量',
    },
    '左下': {
        'label': '低ASP + 铺货',
        'strategy': 'PLG + OA',
        'reason': 'CPC几乎无利润空间；PLG按出单付费控风险，OA整店维度推广补充站外曝光',
    },
}

QUADRANT_CHECKLIST = {
    '右上': [
        ('开启 PLG，费率设 2-3%', '高单价低费率，绝对出价已具竞争力，先用 CPS 覆盖全店 SKU 保底曝光'),
        ('同步开启 PLP 手动广告组', '高利润空间支撑 CPC，从下方关键词表选 10-15 个核心词直接投放，无需等验证'),
        ('开启 PLP 自动（Smart Targeting）', '补充手动词覆盖不到的长尾搜索，无需选词，系统自动匹配买家意图'),
        ('运行 2 周后优化关键词', '暂停 ROAS < 4x 的词；对 ROAS > 10x 的高效词适当提高出价'),
        ('开启 OA 站外推广', '高单价品类值得引入谷歌/Meta 流量，拉新效果明显，整店或单品维度均可'),
    ],
    '左上': [
        ('开启 PLG，费率设 2-3%', '高单价低费率足够竞争，全量覆盖多品类 SKU，避免手动逐一管理'),
        ('筛选高单价商品，单开 Smart Targeting 广告组', '不适合全量手动选词，让系统自动抢高意向流量，重点放在高单价 SKU'),
        ('观察 2 周，找到出单集中的品类', '确认哪些品类/商品真正有转化，再决定是否追加预算'),
        ('对出单集中品类补充 1-2 个手动关键词组', '不建议大规模手动维词，仅对已验证的高价品类精准补充'),
        ('开启 OA 整店推广', '品类杂难以单品精准，OA 整店维度在谷歌/Meta 提升整体曝光'),
    ],
    '右下': [
        ('先开 PLG，费率设 5-8%', '低单价需要较高费率维持绝对出价竞争力，CPS 零风险先摸底哪些 listing 能卖'),
        ('等 2-3 周，找到出单稳定的爆款（≥3 单）', '不急着开 CPC，有出单数据才知道哪些商品值得花广告费'),
        ('对爆款开 PLP 手动广告组', '只对已验证爆款投放，从关键词表选 5-8 个核心词，控制 ROAS ≥ 5x'),
        ('开启 PLP 自动补充长尾流量', '手动词跑稳后再开 Smart Targeting，避免在验证阶段分散预算'),
        ('持续监控 ROAS，不盈利立刻暂停', '低单价广告容错率极低，ROAS 低于 5x 立刻停词复盘，不要让亏损持续'),
    ],
    '左下': [
        ('只开 PLG，费率设 5-8%', '铺货低价型 CPC 几乎没有利润空间，CPS 按出单付费是唯一可持续的广告模式'),
        ('不建议开启 PLP 手动广告', '低单价 CPC 风险极高，除非有单品 ROAS 历史数据支撑，否则避免开启'),
        ('等 3-4 周，观察哪些商品出单率最高', '用 PLG 数据筛选真正有转化潜力的 SKU，为下一步做准备'),
        ('对出单最好的 listing 单独提高 PLG 费率', '将优质 listing 单独建广告组，适当提高费率抢占更多曝光位'),
        ('开启 OA 整店推广补充站外曝光', '整店维度在谷歌/Meta 引流，弥补站内竞争激烈导致的曝光不足'),
    ],
}

# eBay brand colors: Blue #0064D2 / Green #86B817 / Yellow #F5AF02 / Red #E53238
_EBAY_BLUE   = '#0064D2'
_EBAY_GREEN  = '#86B817'
_EBAY_YELLOW = '#F5AF02'
_EBAY_RED    = '#E53238'

# Quadrant → eBay accent color
QUADRANT_COLOR = {
    '右上': _EBAY_BLUE,
    '左上': _EBAY_GREEN,
    '右下': _EBAY_YELLOW,
    '左下': _EBAY_RED,
}

# (name, pct, hex_color, description_zh)
QUADRANT_ALLOCATION = {
    '右上': [
        ('PLG',    30, _EBAY_BLUE,   '核心流量基础盘——高单价只需 2-3% 低费率，绝对出价已具竞争力，CPS兜底全量SKU'),
        ('PLP手动', 40, _EBAY_GREEN,  '高单价有利润空间支撑CPC，精准关键词直控ROAS，卡位高意向买家'),
        ('PLP自动', 20, _EBAY_YELLOW, 'Smart Targeting补齐手动词覆盖不到的长尾搜索，运营省力'),
        ('OA',     10, _EBAY_RED,    '高客单价值得引站外流量——谷歌/Meta精准触达已在比价的买家'),
    ],
    '左上': [
        ('PLG',    50, _EBAY_BLUE,   '核心流量基础盘——高单价设低费率（2-3%）绝对出价即可竞争，CPS全量覆盖多品类SKU'),
        ('PLP自动', 20, _EBAY_YELLOW, '高单价品专项投放——Smart Targeting自动锁定高意向流量，不用逐一选词'),
        ('OA',     30, _EBAY_RED,    '整店维度站外推广——高ASP品类适合谷歌/Meta引流，拉新ROI可观'),
    ],
    '右下': [
        ('PLG',    60, _EBAY_BLUE,   '核心流量基础盘——低单价CPC利润极薄，CPS按出单付费零风险测爆款'),
        ('PLP手动', 25, _EBAY_GREEN,  '爆款验证后才开手动词——有出单数据支撑再精准卡位，避免盲目烧预算'),
        ('PLP自动', 15, _EBAY_YELLOW, 'Smart Targeting补充垂直长尾流量，运营时间有限的卖家尤其适用'),
    ],
    '左下': [
        ('PLG',    80, _EBAY_BLUE,   '核心流量基础盘——低单价+铺货型，CPC几乎无利润空间，CPS是唯一可持续选择'),
        ('OA',     20, _EBAY_RED,    '站外整店曝光兜底——谷歌/Meta引流弥补站内竞争激烈、曝光不足的问题'),
    ],
}

SEED_MAP = {
    'Electric Bikes': ['electric bike', 'ebike', 'electric bicycle', 'fat tire electric bike', 'electric mountain bike'],
    'Succulents & Cacti': ['succulent plant', 'live succulent', 'cactus plant', 'rare succulent', 'indoor succulent'],
    'Auto Parts': ['auto parts', 'car accessories', 'truck parts'],
    'Electronics': ['electronics', 'gadgets'],
    'Clothing': ['clothing', 'fashion'],
    'Jewelry': ['jewelry', 'accessories'],
    'Home & Garden': ['home decor', 'furniture'],
    'Sports & Fitness': ['fitness equipment', 'sports gear'],
    'Trading Cards': ['tcg booster box', 'trading card hobby box', 'pokemon booster box', 'sports card graded', 'card sealed case'],
}


# ── Scraping ──────────────────────────────────────────────────────────────────

def extract_seller_id(raw_input: str) -> str:
    """Normalize seller input: handle full URLs or plain usernames."""
    raw = raw_input.strip().rstrip('/')
    for prefix in ['https://www.ebay.com/str/', 'https://www.ebay.com/usr/',
                   'ebay.com/str/', 'ebay.com/usr/']:
        if prefix in raw:
            return raw.split(prefix)[-1].split('/')[0].split('?')[0]
    return raw.split('/')[-1]


def fetch_pages_for_sid(sid: str, sold_filter: str, max_pages: int = 2,
                        base_domain: str = 'www.ebay.com') -> list[str]:
    pages = []
    for page in range(1, max_pages + 1):
        stpos = '&_stpos=10001' if base_domain == 'www.ebay.com' else ''
        url = (f"https://{base_domain}/sch/i.html"
               f"?_ssn={sid}&_pgn={page}&_ipg=120{stpos}{sold_filter}")
        try:
            r = _ebay_get(url, timeout=15)
            pages.append(r.text)
        except:
            pass
    return pages


def fetch_listings_html(seller_id: str, base_domain: str = 'www.ebay.com',
                        currency: str = '$') -> tuple[list[str], str]:
    """Fetch sold + current listings. Probe response is reused as first current page."""
    candidates = [seller_id, seller_id.replace('-', ''), seller_id.replace('_', '')]
    candidates = list(dict.fromkeys(candidates))
    stpos = '&_stpos=10001' if base_domain == 'www.ebay.com' else ''

    working_sid = None
    probe_html = None
    for sid in candidates:
        url = f"https://{base_domain}/sch/i.html?_ssn={sid}&_pgn=1&_ipg=120{stpos}"
        try:
            r = _ebay_get(url, timeout=15)
            prices = parse_prices(r.text, currency)
            has_listings = bool(re.search(r'/itm/\d+', r.text))
            if len(prices) >= 1 or has_listings:
                working_sid = sid
                probe_html = r.text
                break
        except:
            pass

    if not working_sid:
        return [], '无数据'

    sold_pages = fetch_pages_for_sid(working_sid, '&LH_Complete=1&LH_Sold=1',
                                     max_pages=2, base_domain=base_domain)
    return sold_pages + [probe_html], '已售出 + 当前在售'


def parse_prices(html: str, currency: str = '$') -> list[float]:
    """Extract listing prices, filtering out UI slider/repeated values."""
    if currency == '€':
        # German format: "129,99 €" — convert comma-decimal to dot
        raw_eur = re.findall(r'([0-9][0-9\.]*,[0-9]{2})\s*€', html)
        raw = [p.replace('.', '').replace(',', '.') for p in raw_eur]
        raw += re.findall(r'€\s*([0-9][0-9,]*\.?[0-9]*)', html)
    elif currency == '£':
        raw = re.findall(r'£([0-9][0-9,]*\.?[0-9]*)', html)
    else:
        raw = re.findall(r'\$([0-9][0-9,]*\.?[0-9]*)', html)
    # JSON extraction is currency-agnostic — works for all sites
    raw += re.findall(r'"(?:convertedCurrentPrice|currentPrice|price|amount)"\s*:\s*\{[^}]*"value"\s*:\s*([0-9]+\.?[0-9]*)', html, re.I)
    raw += re.findall(r'"(?:price|currentPrice)"\s*:\s*"([0-9][0-9,]*\.?[0-9]*)"', html, re.I)
    all_vals = []
    for p in raw:
        try:
            v = float(str(p).replace(',', ''))
            if 0.99 < v < 50000:
                all_vals.append(v)
        except:
            pass
    from collections import Counter
    freq = Counter(all_vals)
    return [v for v in all_vals if freq[v] < 4]


TITLE_NOISE = {'your listing', 'oops', 'something went wrong', 'reach more buyers',
               'your new destination', 'shopping destination', 'free shipping',
               'shop by category', 'filter by category', 'sign in', 'register',
               'find your next', 'daily deals', 'brand outlet'}


def extract_titles(html: str) -> list[str]:
    import html as _html_mod
    raw = []
    # JSON "title" fields (store pages)
    raw += re.findall(r'"title"\s*:\s*"([^"]{15,200})"', html)
    # img alt attributes (search results pages — actual listing titles)
    raw += re.findall(r'<img[^>]+alt="([^"]{15,250})"', html)

    seen = set()
    titles = []
    for t in raw:
        t = _html_mod.unescape(t)
        t_clean = re.sub(r'[^\x00-\x7F]', '', t).strip().lower()
        if t_clean in seen:
            continue
        if any(noise in t_clean for noise in TITLE_NOISE):
            continue
        if 'ebay' in t_clean and len(t_clean) < 50:
            continue
        if len(t_clean.split()) < 3:
            continue
        seen.add(t_clean)
        titles.append(t_clean)
    return titles


def extract_product_images(html: str, n: int = 2) -> list[str]:
    """Extract product thumbnail URLs only from within s-item listing containers."""
    seen_base, urls = set(), []
    # Find each s-item start position, then search for an image in the next 2000 chars
    for item_m in re.finditer(r'class="s-item[\s"]', html):
        chunk = html[item_m.start():item_m.start() + 2000]
        img_m = re.search(r'https://i\.ebayimg\.com/images/g/([^/]+)/s-l\d+\.(?:jpg|webp|png)', chunk)
        if img_m:
            img_hash = img_m.group(1)
            if img_hash not in seen_base:
                seen_base.add(img_hash)
                urls.append(f'https://i.ebayimg.com/images/g/{img_hash}/s-l300.jpg')
        if len(urls) >= n:
            break
    return urls


def fetch_product_images_from_search(seller_id: str, n: int = 2,
                                     base_domain: str = 'www.ebay.com') -> list[str]:
    for sid in [seller_id, seller_id.replace('_', '')]:
        try:
            r = _ebay_get(
                f"https://{base_domain}/sch/i.html?_ssn={sid}&_pgn=1&_ipg=10",
                timeout=10)
            imgs = extract_product_images(r.text, n)
            if imgs:
                return imgs
        except:
            pass
    return []


def fetch_store_titles(seller_id: str, base_domain: str = 'www.ebay.com') -> tuple[list[str], list[str]]:
    for sid in [seller_id, seller_id.replace('-', ''), seller_id.replace('_', '')]:
        try:
            r = _ebay_get(f"https://{base_domain}/str/{sid}", timeout=15)
            titles = extract_titles(r.text)
            imgs = extract_product_images(r.text)
            if len(titles) >= 3:
                return titles, imgs
        except:
            pass
        time.sleep(0.3)
    return [], []


def fetch_total_listing_count(seller_id: str, base_domain: str = 'www.ebay.com') -> str:
    try:
        r = _ebay_get(
            f"https://{base_domain}/sch/i.html?_ssn={seller_id}&_pgn=1&_ipg=1",
            timeout=10)
        text = r.text
        for pattern in [
            r'([\d,]+\+?)\s*results?',
            r'"totalEntries"\s*:\s*(\d+)',
            r'"totalCount"\s*:\s*(\d+)',
            r'srp-controls__count[^>]*>\s*([\d,]+)',
            r'(\d[\d,]*)\s+item[s]?\s+found',
            r'of\s+([\d,]+)\s+results',
        ]:
            m = re.search(pattern, text, re.I)
            if m:
                return m.group(1)
    except:
        pass
    return ''


def scrape_store(raw_input: str, base_domain: str = 'www.ebay.com',
                 currency: str = '$') -> dict:
    seller_id = extract_seller_id(raw_input)
    all_prices = []
    all_titles = []

    pages, data_source = fetch_listings_html(seller_id, base_domain=base_domain, currency=currency)
    image_urls = []
    for html in pages:
        all_prices += parse_prices(html, currency)
        all_titles += extract_titles(html)
        if not image_urls:
            image_urls = extract_product_images(html, n=2)

    total_count_str = fetch_total_listing_count(seller_id, base_domain=base_domain)
    if not total_count_str and '_' in seller_id:
        total_count_str = fetch_total_listing_count(seller_id.replace('_', ''), base_domain=base_domain)

    category = infer_category(all_titles)
    vertical_score = compute_vertical_score(all_titles, category)

    return {
        'seller_id': seller_id,
        'prices': sorted(all_prices),
        'asp_median': float(np.median(all_prices)) if all_prices else 0,
        'listing_count': len(all_prices),
        'total_listing_count': total_count_str,
        'category': category,
        'vertical_score': vertical_score,
        'data_source': data_source,
        'titles': all_titles,
        'image_urls': image_urls,
    }


def infer_category(titles: list) -> str:
    text = ' '.join(titles).lower()
    def count_whole_word(t, kw):
        return len(re.findall(r'\b' + re.escape(kw) + r'\b', t))
    scores = {cat: sum(count_whole_word(text, k) for k in kws) for cat, kws in CATEGORY_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else 'General'


STOP_WORDS = {
    'the', 'a', 'an', 'for', 'with', 'to', 'of', 'in', 'and', 'or', 'by',
    'new', 'used', 'lot', 'set', 'pack', 'bundle', 'piece', 'pc', 'pcs',
    'item', 'free', 'fast', 'ship', 'shipping', 'sale', 'buy', 'get',
    'best', 'great', 'good', 'nice', 'top', 'hot', 'rare', 'vintage',
    'original', 'official', 'authentic', 'genuine', 'oem', 'quality',
    'size', 'color', 'black', 'white', 'red', 'blue', 'green', 'silver',
    'gold', 'us', 'usa', 'seller', 'ebay', '1', '2', '3', '4', '5',
}

def compute_vertical_score(titles: list, category: str) -> float:
    """
    Dual-signal vertical score — takes the max of two complementary signals:
      A) Word concentration: high word overlap across titles (brand-type vertical)
      B) Category keyword coverage: % of titles containing category keywords (category-type vertical)
    No per-seller tuning needed; both signals are adaptive.
    """
    if not titles or len(titles) < 3:
        return 5.0

    from collections import Counter

    title_word_sets = []
    for t in titles:
        words = {w for w in re.sub(r'[^a-z0-9 ]', ' ', t.lower()).split()
                 if len(w) >= 3 and w not in STOP_WORDS}
        if words:
            title_word_sets.append(words)

    if not title_word_sets:
        return 5.0

    n = len(title_word_sets)

    # ── Signal A: top-3 word concentration (brand vertical) ──
    word_doc_freq: Counter = Counter()
    for ws in title_word_sets:
        for w in ws:
            word_doc_freq[w] += 1
    top3_freqs = [freq for _, freq in word_doc_freq.most_common(3)]
    avg_top3 = sum(top3_freqs) / len(top3_freqs) if top3_freqs else 0
    concentration = avg_top3 / n
    # Stepped scoring: ≥80% highly vertical, ≥50% vertical, ≥30% weakly vertical, <30% broad
    if concentration >= 0.80:
        score_a = 10.0
    elif concentration >= 0.50:
        score_a = 8.0
    elif concentration >= 0.30:
        score_a = 5.0
    else:
        score_a = round(1 + 4 * (concentration / 0.30), 1)  # 1–4, clearly broad

    # ── Signal B: category keyword coverage (category vertical) ──
    score_b = score_a  # default: same as A if no category match
    if category != 'General':
        cat_kws = {k for k in CATEGORY_KEYWORDS.get(category, [])
                   if ' ' not in k and len(k) >= 4}
        titles_with_cat_kw = sum(1 for ws in title_word_sets if ws & cat_kws)
        cat_coverage = titles_with_cat_kw / n
        if cat_coverage >= 0.80:
            score_b = 10.0
        elif cat_coverage >= 0.50:
            score_b = 8.0
        elif cat_coverage >= 0.30:
            score_b = 5.0
        else:
            score_b = round(1 + 4 * (cat_coverage / 0.30), 1)

    return round(max(score_a, score_b), 1)


# ── Quadrant ──────────────────────────────────────────────────────────────────

def get_quadrant(asp: float, vertical_score: float) -> str:
    high_asp = asp > 100
    vertical = vertical_score >= 5
    if high_asp and vertical:
        return '右上'
    elif high_asp:
        return '左上'
    elif vertical:
        return '右下'
    else:
        return '左下'


def render_quadrant_chart(store: dict, T: dict = None) -> plt.Figure:
    if T is None:
        T = TRANSLATIONS['zh']
    asp = store['asp_median']
    vs = store['vertical_score']
    quadrant = get_quadrant(asp, vs)

    # eBay brand palette
    _Q_COLORS = {'右上': '#0064D2', '左上': '#86B817', '右下': '#F5AF02', '左下': '#E53238'}
    _Q_POS    = {'左上': (-5, 5),   '右上': (5, 5),   '左下': (-5, -5),  '右下': (5, -5)}
    _active_color = _Q_COLORS[quadrant]

    BG, GRID = '#ffffff', '#d1d5db'

    fig, ax = plt.subplots(figsize=(8, 5.5), facecolor=BG)
    ax.set_facecolor(BG)
    ax.set_xlim(-11, 11)
    ax.set_ylim(-11, 11)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)

    # Quadrant fills: active at 12% opacity, inactive at 4%
    _quad_regions = [('左上', -10, 0, 0, 10), ('右上', 0, 10, 0, 10),
                     ('左下', -10, 0, -10, 0), ('右下', 0, 10, -10, 0)]
    for _qn, x0, x1, y0, y1 in _quad_regions:
        _c = _Q_COLORS[_qn]
        _a = 0.13 if _qn == quadrant else 0.04
        _r, _g, _b = int(_c[1:3], 16)/255, int(_c[3:5], 16)/255, int(_c[5:7], 16)/255
        ax.fill_between([x0, x1], [y0, y0], [y1, y1], color=(_r, _g, _b, _a))

    ax.axhline(0, color=GRID, lw=1.5)
    ax.axvline(0, color=GRID, lw=1.5)

    # Ellipse only for active quadrant
    cx, cy = _Q_POS[quadrant]
    _r, _g, _b = int(_active_color[1:3], 16)/255, int(_active_color[3:5], 16)/255, int(_active_color[5:7], 16)/255
    ax.add_patch(Ellipse((cx, cy), 9, 7, fill=True,
                          facecolor=(_r, _g, _b, 0.15), edgecolor=_active_color, lw=2))

    ax.text(0, 10.8, T['axis_asp_high'], ha='center', color='#111827', fontsize=13, fontweight='bold')
    ax.text(0, -10.8, T['axis_asp_low'], ha='center', color='#111827', fontsize=13, fontweight='bold')
    ax.text(-11.5, 0, T['axis_scatter'], ha='center', va='center', color='#111827', fontsize=13, fontweight='bold')
    ax.text(11.5, 0, T['axis_vertical'], ha='center', va='center', color='#111827', fontsize=13, fontweight='bold')

    # Strategy label sits ABOVE/BELOW ellipse (ellipse top/bottom at ±8.5)
    _qlabels = {
        '左上': (-5,  9.3, 'PLG + PLP Auto + OA'),
        '右上': ( 5,  9.3, 'PLP Manual + PLP Auto + OA'),
        '左下': (-5, -9.3, 'PLG + OA'),
        '右下': ( 5, -9.3, 'PLG → PLP Manual + PLP Auto'),
    }
    if quadrant in _qlabels:
        _lx, _ly, _label = _qlabels[quadrant]
        ax.text(_lx, _ly, _label, ha='center', va='center',
                color=_active_color, fontsize=9, fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                          edgecolor=_active_color, alpha=0.9, lw=1))

    # Seller dot
    dot_x = min(max((vs - 5) * 2, -9), 9)
    raw_y = (np.log10(max(asp, 1)) - 2) * 7
    dot_y = min(max(raw_y, -9), 9)

    ax.scatter([dot_x], [dot_y], s=300, color=_active_color, zorder=10, edgecolors='white', lw=2)
    offset_x = 2.5 if dot_x < 4 else -2.5
    offset_y = 2.5 if dot_y < 4 else -2.5
    ax.annotate(
        f"{store['seller_id']}\nASP: ${asp:.0f}",
        (dot_x, dot_y),
        xytext=(dot_x + offset_x, dot_y + offset_y),
        color='#111827', fontsize=12, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.5', facecolor='white', edgecolor=_active_color, alpha=0.95),
        arrowprops=dict(arrowstyle='->', color=_active_color, lw=1.5),
    )


    ax.set_title(T['chart_title'], color='#111827', fontsize=12, fontweight='bold', pad=12)
    fig.tight_layout()
    return fig


# ── Keywords ──────────────────────────────────────────────────────────────────

SYNONYM_MAP = {
    # Plants & succulents
    'cactus': ['succulent', 'cacti', 'echeveria', 'haworthia', 'aloe'],
    'succulent': ['cactus', 'sedum', 'echeveria', 'stonecrop'],
    'orchid': ['phalaenopsis', 'dendrobium'],
    'bonsai': ['miniature tree', 'dwarf tree'],
    # Vehicles
    'car': ['vehicle', 'auto', 'automobile'],
    'vehicle': ['car', 'auto', 'automobile'],
    'auto': ['car', 'vehicle', 'automobile'],
    'truck': ['pickup', 'van'],
    'motorcycle': ['motorbike', 'moto'],
    'bike': ['bicycle', 'cycle', 'ebike'],
    'bicycle': ['bike', 'cycle', 'ebike'],
    # Electronics
    'phone': ['smartphone', 'mobile', 'cellphone'],
    'laptop': ['notebook', 'computer'],
    'tablet': ['ipad', 'pad'],
    'headphone': ['earphone', 'earbud', 'headset'],
    'headphones': ['earphones', 'earbuds', 'headset'],
    'earphone': ['headphone', 'earbud'],
    'earphones': ['headphones', 'earbuds'],
    # Clothing
    'shirt': ['tee', 'tshirt', 'top'],
    'shoes': ['sneakers', 'footwear', 'trainers'],
    'sneakers': ['shoes', 'trainers', 'kicks'],
    'jacket': ['coat', 'hoodie', 'outerwear'],
    'dress': ['gown', 'frock'],
    # Trading cards
    'pokemon': ['pocket monster', 'tcg'],
    # Jewelry
    'ring': ['band', 'jewelry'],
    'necklace': ['pendant', 'chain'],
    'bracelet': ['bangle', 'wristband'],
    # Home & Garden
    'sofa': ['couch', 'settee', 'loveseat'],
    'lamp': ['light', 'lighting'],
    'rug': ['carpet', 'mat'],
    'mattress': ['bed', 'memory foam'],
    # Tools
    'drill': ['power drill', 'cordless drill'],
    'saw': ['circular saw', 'jigsaw'],
    # Coins
    'coin': ['currency', 'numismatic', 'bullion'],
    # Food
    'coffee': ['espresso', 'java'],
}

def fetch_ebay_suggestions(q: str, autosug_domain: str = 'autosug.ebay.com') -> list:
    try:
        r = requests.get(f"https://{autosug_domain}/autosug?sId=0&kwd={requests.utils.quote(q)}",
                         headers=HEADERS, timeout=8)
        # API returns JSONP: /**/vjo...AutoFill._do({...})
        m = re.search(r'\._do\((.+)\)\s*$', r.text.strip())
        if m:
            import json as _json
            data = _json.loads(m.group(1))
            return data.get('res', {}).get('sug', [])
        # Fallback: try plain JSON
        return r.json().get('res', {}).get('sug', [])
    except:
        return []


def fetch_walmart_suggestions(q: str) -> list:
    urls = [
        f"https://www.walmart.com/search/autocomplete/v1?query={requests.utils.quote(q)}&max_results=10",
        f"https://www.walmart.com/typeahead?query={requests.utils.quote(q)}&max_results=10",
    ]
    for url in urls:
        try:
            r = requests.get(url, headers=HEADERS, timeout=8)
            data = r.json()
            # Try different response shapes
            if isinstance(data, list) and data:
                return [str(x) for x in data[:10] if x]
            terms = (data.get('suggestions') or data.get('items') or
                     data.get('results') or data.get('payload', {}).get('suggestions', []))
            if terms:
                results = []
                for s in terms:
                    if isinstance(s, str):
                        results.append(s)
                    elif isinstance(s, dict):
                        results.append(s.get('term') or s.get('query') or s.get('suggestion') or '')
                results = [r for r in results if r]
                if results:
                    return results
        except:
            pass
    return []


def fetch_amazon_suggestions(q: str) -> list:
    try:
        r = requests.get(
            f"https://completion.amazon.com/api/2017/suggestions"
            f"?limit=10&prefix={requests.utils.quote(q)}&suggestion-type=KEYWORD&mid=ATVPDKIKX0DER",
            headers=HEADERS, timeout=8)
        return [s['value'] for s in r.json().get('suggestions', [])]
    except:
        return []


def get_competitors(category: str) -> list:
    data = COMPETITOR_MAP.get(category, {'single': [], 'multi': []})
    return [b.lower() for b in data['single']] + [b.lower() for b, _ in data.get('multi', [])]


def classify_kw(kw: str, category: str, asp: float, T: dict = None) -> tuple:
    if T is None:
        T = TRANSLATIONS['zh']
    kw_l = kw.lower()
    words = kw_l.split()
    word_count = len(words)
    competitors = get_competitors(category)
    has_spec = bool(re.search(r'\d+\s?(w|v|mph|km|inch|lb|kg|cm|oz|speed)', kw_l))
    is_competitor = any(c in kw_l for c in competitors)
    scenario_words = ['for', 'commut', 'gift', 'adult', 'beginner', 'indoor', 'outdoor',
                      'offroad', 'off road', 'wedding', 'desk', 'office', 'kids', 'women', 'men']
    is_scenario = any(w in kw_l for w in scenario_words)

    # 3+ word keywords are long-tail: search probability too low for Exact match
    is_long_tail = (word_count >= 3)
    # Only 1-2 word keywords with a measurable spec qualify for Exact
    is_specific_product = (word_count <= 2 and has_spec)
    is_exact_competitor = (is_competitor and word_count <= 2)
    is_broad_candidate = (
        word_count <= 2 and not has_spec and not is_competitor
        and (asp < 150 or category in ('Trading Cards', 'Coins & Paper Money', 'Comics & Memorabilia'))
    )

    if is_exact_competitor:
        kw_cat = T['cat_competitor']
        match = 'Exact'
        reason = T['reason_comp_exact']
    elif is_competitor:
        kw_cat = T['cat_competitor']
        match = 'Phrase'
        reason = T['reason_comp_phrase']
    elif is_long_tail:
        # 3+ words: always Phrase (long-tail → too narrow for Exact)
        if is_scenario:
            kw_cat = T['cat_scenario']
            reason = T['reason_scenario']
        elif has_spec:
            kw_cat = T['cat_spec']
            reason = T['reason_has_spec']
        else:
            kw_cat = T['cat_core']
            reason = T['reason_default']
        match = 'Phrase'
    elif is_specific_product:
        kw_cat = T['cat_spec']
        match = 'Exact'
        reason = T['reason_spec_exact']
    elif has_spec:
        kw_cat = T['cat_spec']
        match = 'Phrase'
        reason = T['reason_has_spec']
    elif is_scenario:
        kw_cat = T['cat_scenario']
        match = 'Phrase'
        reason = T['reason_scenario']
    elif is_broad_candidate:
        kw_cat = T['cat_core']
        match = 'Broad'
        reason = T['reason_broad'].replace('${asp}', f'{asp:.0f}')
    else:
        kw_cat = T['cat_core']
        match = 'Phrase'
        reason = T['reason_default']

    return kw_cat, match, reason


# Generic words that are too broad to use as standalone seeds
_GENERIC_SEEDS = {
    'plant', 'plants', 'flower', 'flowers', 'tree', 'trees', 'seed', 'seeds',
    'card', 'cards', 'item', 'items', 'part', 'parts', 'piece', 'pieces',
    'product', 'products', 'thing', 'stuff', 'accessory', 'accessories',
    'tool', 'tools', 'gear', 'supply', 'supplies', 'type', 'style', 'model',
    'black', 'white', 'blue', 'red', 'green', 'pink', 'small', 'large', 'mini',
}


def extract_seeds_from_titles(titles: list, category: str, n: int = 4) -> list[str]:
    """Extract product-specific bigram/trigram seeds from listing titles.
    Brand words (appearing in >60% of titles but not a known category keyword) are
    excluded so seeds reflect what buyers search, not the seller's brand name.
    """
    if not titles:
        return SEED_MAP.get(category, [category.lower()])

    from collections import Counter

    # Detect brand words: high-frequency words that are NOT category keywords
    all_cat_kws = {k for kws in CATEGORY_KEYWORDS.values() for k in kws if ' ' not in k}
    raw_word_freq: Counter = Counter()
    for t in titles:
        for w in re.sub(r'[^a-z0-9 ]', ' ', t.lower()).split():
            if len(w) >= 4 and w not in STOP_WORDS:
                raw_word_freq[w] += 1
    n_titles = len(titles)
    brand_words = {w for w, f in raw_word_freq.items()
                   if f / n_titles > 0.60 and w not in all_cat_kws}

    # Extended stop: exclude brand words so seeds are buyer-intent phrases
    seed_stop = STOP_WORDS | brand_words

    seeds = []

    # Bigrams / trigrams (primary seeds)
    bigram_freq: dict = {}
    trigram_freq: dict = {}
    for t in titles:
        words = [w for w in re.sub(r'[^a-z0-9 ]', ' ', t.lower()).split()
                 if len(w) >= 3 and w not in seed_stop]
        for i in range(len(words) - 1):
            bg = f"{words[i]} {words[i+1]}"
            bigram_freq[bg] = bigram_freq.get(bg, 0) + 1
        for i in range(len(words) - 2):
            tg = f"{words[i]} {words[i+1]} {words[i+2]}"
            trigram_freq[tg] = trigram_freq.get(tg, 0) + 1

    # Prefer trigrams (more specific), then fill with non-redundant bigrams
    top_trigrams = sorted(trigram_freq, key=trigram_freq.get, reverse=True)[:3]
    top_bigrams = sorted(bigram_freq, key=bigram_freq.get, reverse=True)[:5]
    seeds += top_trigrams
    for bg in top_bigrams:
        # Skip bigram if it's a substring of an already-added trigram (redundant)
        if not any(bg in tg for tg in top_trigrams):
            seeds.append(bg)

    # Single-word seeds: specific product words not in brand/stop/generic lists
    word_freq: dict = {}
    for t in titles:
        for w in re.sub(r'[^a-z0-9 ]', ' ', t.lower()).split():
            if len(w) >= 5 and w not in seed_stop and w not in _GENERIC_SEEDS:
                word_freq[w] = word_freq.get(w, 0) + 1
    top_specific = sorted(word_freq, key=word_freq.get, reverse=True)[:2]
    seeds += top_specific

    # Category fallback if we found nothing useful
    if not seeds:
        seeds += SEED_MAP.get(category, [category.lower()])[:2]

    return list(dict.fromkeys(seeds))[:n]


def title_validates(kw: str, titles: list) -> bool:
    """Hard gate: every meaningful word in kw must appear somewhere in seller's catalog.
    Foreign words (absent from all titles) indicate the keyword is off-topic.
    With <10 titles, falls back to a softer majority check to avoid over-rejection."""
    if not titles:
        return False
    kw_words = [w for w in re.sub(r'[^a-z0-9 ]', ' ', kw.lower()).split()
                if len(w) >= 4 and w not in STOP_WORDS]
    if not kw_words:
        return True

    title_corpus: set = set()
    for t in titles:
        for w in re.sub(r'[^a-z0-9 ]', ' ', t.lower()).split():
            if len(w) >= 4 and w not in STOP_WORDS:
                title_corpus.add(w)

    if len(titles) >= 10:
        # Hard gate: no foreign word allowed (1 allowed for long keywords)
        foreign = [w for w in kw_words if w not in title_corpus]
        max_foreign = 1 if len(kw_words) >= 4 else 0
        return len(foreign) <= max_foreign

    # Soft check for sparse title sets
    hits = sum(1 for w in kw_words if w in title_corpus)
    return hits >= max(1, len(kw_words) // 2)


def is_valid_kw(kw: str) -> bool:
    if re.search(r'=\s*[0-9]', kw):
        return False
    if re.match(r'^[0-9\s.=]+$', kw):
        return False
    if any(u in kw for u in ['kilometer', 'miles', 'celsius', 'fahrenheit', 'pounds to']):
        return False
    if len(kw.split()) < 2 and len(kw) < 6:
        return False
    if len(kw.split()) > 4:  # 超过4个词搜索概率极低，不推荐
        return False
    return True


def _get_synonym_seeds(seeds: list) -> list:
    """Expand seed list with synonyms from SYNONYM_MAP."""
    syn_seeds = []
    for seed in seeds:
        for word in seed.split():
            for syn in SYNONYM_MAP.get(word, []):
                if syn not in seeds and syn not in syn_seeds:
                    syn_seeds.append(syn)
    return syn_seeds[:2]


def _fetch_kw_candidates(seeds: list, titles: list,
                         autosug_domain: str = 'autosug.ebay.com') -> tuple:
    """Network-only step: fetch autocomplete from eBay / Amazon / Walmart.
    Returns (candidates_dict, synonym_kws_set)."""
    all_kws: dict = {}
    _ebay_fn = lambda q: fetch_ebay_suggestions(q, autosug_domain)
    _sources = [('eBay', _ebay_fn),
                ('Amazon', fetch_amazon_suggestions),
                ('Walmart', fetch_walmart_suggestions)]

    for seed in seeds:
        for source, fn in _sources:
            for kw in fn(seed)[:20]:
                kw = kw.strip().lower()
                if not kw or len(kw) < 3:
                    continue
                if kw not in all_kws:
                    all_kws[kw] = set()
                all_kws[kw].add(source)

    synonym_kws: set = set()
    for seed in _get_synonym_seeds(seeds):
        for source, fn in _sources:
            for kw in fn(seed)[:15]:
                kw = kw.strip().lower()
                if not kw or len(kw) < 3:
                    continue
                if kw not in all_kws:
                    all_kws[kw] = set()
                all_kws[kw].add(source)
                synonym_kws.add(kw)

    return all_kws, synonym_kws


def _build_kw_df(candidates: dict, category: str, asp: float,
                 seller_id: str, titles: list, T: dict,
                 synonym_kws: set = None) -> pd.DataFrame:
    """Priority-based selection — no cross-validation required.
    Order: eBay Titles > eBay > Amazon > Walmart. is_valid_kw is the only filter."""
    if synonym_kws is None:
        synonym_kws = set()

    SOURCE_WEIGHT = {T['source_ebay_title']: 4, 'eBay': 3, 'Amazon': 2, 'Walmart': 1}

    # Score every candidate keyword
    has_robust_titles = len(titles) >= 10
    scored = []
    for kw, sources_set in candidates.items():
        if not is_valid_kw(kw):
            continue
        sources = list(sources_set)
        validates = title_validates(kw, titles)
        if validates:
            sources.append(T['source_ebay_title'])
        # Hard gate: sufficient titles available → reject keywords foreign to catalog
        if has_robust_titles and not validates:
            continue
        if not sources:
            continue
        priority_score = sum(SOURCE_WEIGHT.get(s, 0) for s in sources)
        display_sources = sorted(sources, key=lambda s: -SOURCE_WEIGHT.get(s, 0))
        is_syn = (kw in synonym_kws)
        scored.append((kw, display_sources, priority_score, is_syn))

    # Sort by priority score descending (eBay Title > eBay > Amazon > Walmart)
    scored.sort(key=lambda x: -x[2])

    col_kw = T['col_keyword']
    col_cat = T['col_category']
    col_match = T['col_match']
    col_src = T['col_source']
    col_cnt = T['col_count']
    col_note = T['col_note']

    rows = [{col_kw: f'[{seller_id}]', col_cat: T['cat_brand'], col_match: 'Exact',
             col_src: T['source_own'], col_cnt: 4, col_note: T['reason_brand']}]
    for kw, display_sources, score, is_syn in scored[:15]:
        if is_syn:
            kw_cat = T['cat_synonym']
            match = 'Phrase'
            reason = T['reason_synonym']
        else:
            kw_cat, match, reason = classify_kw(kw, category, asp, T)
        rows.append({col_kw: kw, col_cat: kw_cat, col_match: match,
                     col_src: ' / '.join(display_sources),
                     col_cnt: len(display_sources), col_note: reason})
    return pd.DataFrame(rows)


def get_keywords(category: str, asp: float, seller_id: str, titles: list = None, T: dict = None) -> pd.DataFrame:
    if T is None:
        T = TRANSLATIONS['zh']
    titles = titles or []
    seeds = extract_seeds_from_titles(titles, category)
    candidates, synonym_kws = _fetch_kw_candidates(seeds, titles)
    return _build_kw_df(candidates, category, asp, seller_id, titles, T, synonym_kws)


# ── PLG Ad Groups ─────────────────────────────────────────────────────────────

def get_plg_groups(prices: list, seller_id: str, T: dict = None, currency: str = '$') -> pd.DataFrame:
    if T is None:
        T = TRANSLATIONS['zh']
    if not prices:
        return pd.DataFrame()

    max_p = max(prices)
    tiers = (
        [(0, 50, 12), (50, 100, 8), (100, 300, 5), (300, 700, 3), (700, 99999, 2)]
        if max_p > 300
        else [(0, 20, 15), (20, 50, 12), (50, 100, 8), (100, 99999, 5)]
    )

    rows = []
    for lo, hi, rate in tiers:
        count = sum(1 for p in prices if lo < p <= hi)
        if count == 0:
            continue
        hi_str = str(hi) if hi < 99999 else '+'
        name = f"{seller_id}_{currency}{lo}-{hi_str}_{rate}%"
        avg_in_tier = np.mean([p for p in prices if lo < p <= hi])
        abs_bid = avg_in_tier * rate / 100
        if rate >= 10:
            note = T['plg_note_high']
        elif lo >= 300:
            note = T['plg_note_plp']
        else:
            note = T['plg_note_ok']
        rows.append({
            T['plg_col_name']: name,
            T['plg_col_range']: f'{currency}{lo} – {currency}{hi_str}',
            T['plg_col_rate']: f'{rate}%',
            T['plg_col_bid']: f'{currency}{abs_bid:.2f}',
            T['plg_col_listing']: count,
            T['plg_col_note']: note,
        })

    return pd.DataFrame(rows)


EBAY_SITES = {
    'eBay US': {'domain': 'www.ebay.com',    'currency': '$'},
    'eBay UK': {'domain': 'www.ebay.co.uk',  'currency': '£'},
    'eBay DE': {'domain': 'www.ebay.de',     'currency': '€'},
    'eBay AU': {'domain': 'www.ebay.com.au', 'currency': 'A$'},
}

# ── Report Analysis ───────────────────────────────────────────────────────────

def _clean_currency(series):
    return pd.to_numeric(
        series.astype(str).str.replace(r'[\$,\s]', '', regex=True),
        errors='coerce'
    ).fillna(0)


def _detect_report_type(df):
    cols = set(df.columns)
    if 'Search Query' in cols:
        return 'search_query'
    elif 'Title' in cols and 'Item ID' in cols:
        return 'listing'
    elif 'Seller Keyword' in cols:
        return 'keyword'
    return None


def _detect_brand_words(df: pd.DataFrame, query_col: str = 'Search Query',
                        impr_col: str = 'Impressions', top_n: int = 200) -> set:
    from collections import Counter
    _stop = {
        # Articles / prepositions
        'the', 'for', 'and', 'with', 'from', 'into', 'onto', 'over',
        # Condition
        'new', 'used', 'oem', 'original', 'genuine', 'authentic', 'compatible',
        'replacement', 'refurbished', 'aftermarket', 'universal',
        # Colors
        'black', 'white', 'blue', 'red', 'green', 'pink', 'gray', 'grey',
        'purple', 'yellow', 'orange', 'silver', 'gold', 'brown', 'beige',
        # Sizes / quantities
        'small', 'medium', 'large', 'size', 'pack', 'lot', 'set', 'kit',
        'pair', 'piece', 'pcs', 'qty', 'bulk', 'mini', 'plus', 'pro', 'max',
        # Demographics
        'men', 'women', 'kids', 'adult', 'unisex', 'girls', 'boys',
        # Common descriptors
        'fit', 'fits', 'slim', 'thin', 'wide', 'long', 'short', 'flat',
        'sport', 'sports', 'outdoor', 'indoor', 'wireless', 'bluetooth',
        # Product generics (things that are NEVER a brand alone)
        'band', 'strap', 'case', 'cover', 'screen', 'charger', 'cable',
        'holder', 'stand', 'mount', 'clip', 'hook', 'ring', 'clip',
        'watch', 'phone', 'tablet', 'laptop', 'bag', 'pouch', 'wallet',
        'tool', 'part', 'parts', 'accessory', 'accessories',
    }
    top = df.nlargest(top_n, impr_col) if impr_col in df.columns else df.head(top_n)
    word_counts: Counter = Counter()
    for q in top[query_col].dropna().astype(str):
        for w in q.lower().split():
            if len(w) > 2 and w not in _stop and not re.match(r'^[\d\.]+$', w):
                word_counts[w] += 1
    if not word_counts:
        return set()
    # Count how often each word appears as the FIRST word in a query
    first_counts: Counter = Counter()
    for q in top[query_col].dropna().astype(str):
        first = q.lower().split()[0] if q.strip() else ''
        if first and len(first) > 2 and first not in _stop and not re.match(r'^[\d\.]+$', first):
            first_counts[first] += 1
    total_top = len(top)
    brand_words = set()
    for w, cnt in word_counts.items():
        freq_ratio = cnt / total_top          # overall frequency
        first_ratio = first_counts[w] / total_top  # first-position ratio
        # Brand = high overall frequency AND dominates as first word
        if freq_ratio >= 0.20 and first_ratio >= 0.50:
            brand_words.add(w)
    return brand_words


def _classify_query_simple(query: str, brand_words: set = None) -> str:
    q = str(query).lower()
    words = q.split()
    brand_words = brand_words or set()
    has_spec = bool(re.search(r'\d+\s?(w|v|mph|km|inch|lb|kg|cm|oz|speed|mm|gb|tb|mp)', q))
    scenario_words = ['for', 'commut', 'gift', 'adult', 'beginner', 'indoor', 'outdoor',
                      'offroad', 'wedding', 'desk', 'office', 'kids', 'women', 'men',
                      'cheap', 'best', 'review', 'buy']
    is_scenario = any(w in q for w in scenario_words)
    contains_brand = any(bw in words for bw in brand_words)
    if contains_brand:
        return '品牌词'
    elif has_spec:
        return '规格词'
    elif is_scenario:
        return '场景词'
    elif len(words) == 1:
        return '品类核心词'
    else:
        return '核心词'


def _add_action_labels(df: pd.DataFrame) -> pd.DataFrame:
    if 'Impressions' not in df.columns:
        return df
    impr_p75 = df['Impressions'].quantile(0.75)
    click_p75 = df['Clicks'].quantile(0.75) if 'Clicks' in df.columns else 0
    # Reliable ROAS computed from cleaned columns
    if 'Ad fees ($)' in df.columns and 'Sales ($)' in df.columns:
        df['_roas_calc'] = np.where(df['Ad fees ($)'] > 0,
                                    df['Sales ($)'] / df['Ad fees ($)'], 0)
    else:
        df['_roas_calc'] = 0

    def _label(row):
        impr  = row.get('Impressions', 0)
        clicks= row.get('Clicks', 0)
        sold  = row.get('Sold quantity', 0)
        spend = row.get('Ad fees ($)', 0)
        roas  = row.get('_roas_calc', 0)
        if sold > 0 and roas >= 2:
            return '🟢 加大出价'
        if spend > 0.5 and sold == 0:
            return '🔴 建议暂停'
        if clicks >= click_p75 and clicks > 0 and sold == 0:
            return '🟡 检查详情页'
        if impr >= impr_p75 and clicks == 0:
            return '🔵 提升出价'
        return '⚪ 继续观察'

    df['建议'] = df.apply(_label, axis=1)
    df.drop(columns=['_roas_calc'], inplace=True, errors='ignore')
    return df


@st.cache_data(show_spinner=False)
def _parse_report_csv(file_bytes: bytes) -> pd.DataFrame:
    """Parse report CSV bytes — cached so re-runs don't re-read the same file."""
    try:
        df = pd.read_csv(BytesIO(file_bytes), skiprows=2, encoding='utf-8-sig')
    except Exception:
        df = pd.read_csv(BytesIO(file_bytes), skiprows=2, encoding='latin-1')
    df.columns = df.columns.str.strip()
    return df


def _render_report_section(T: dict, key_suffix: str = ''):
    st.subheader(T.get('report_title', '📊 广告报告分析'))
    st.caption(T.get('report_caption', '上传 eBay 广告报告 CSV（Search Query / Keyword / Listing），自动识别类型并高亮关键数据'))

    uploaded = st.file_uploader(
        T.get('report_upload_label', '拖拽或选择 CSV 文件'),
        type=['csv'],
        key=f'report_upload_{key_suffix}',
        label_visibility='collapsed',
    )

    if uploaded is None:
        return

    df = _parse_report_csv(uploaded.getvalue())
    report_type = _detect_report_type(df)

    if report_type is None:
        st.error(T.get('report_error_type', '无法识别报告类型，请确认是 Search Query / Keyword / Listing 报告'))
        return

    # Clean numeric columns
    for orig, alias, is_pct in [
        ('Impressions', 'Impressions', False),
        ('Clicks', 'Clicks', False),
        ('Sold quantity', 'Sold quantity', False),
        ('Ad fees (in billing currency)', 'Ad fees ($)', False),
        ('Sales (in billing currency)', 'Sales ($)', False),
        ('CTR', 'CTR%', True),
        ('Conversion rate (Sold quantity/Clicks)', 'CVR%', True),
        ('Return on Ad spend (Sales/Ad fees)', 'ROAS', False),
        ('Average cost per click (in billing currency)', 'Avg CPC ($)', False),
    ]:
        if orig not in df.columns:
            continue
        raw = df[orig].astype(str).str.replace(r'[\$,\s%]', '', regex=True)
        df[alias] = pd.to_numeric(raw, errors='coerce').fillna(0)

    # Report type badge
    type_labels = {
        'search_query': ('🔍 Search Query Report', '#1a5aab'),
        'keyword':      ('🔑 Keyword Report', '#2d6a4f'),
        'listing':      ('📦 Listing Report', '#7b2d8b'),
    }
    lbl, lbl_color = type_labels[report_type]
    st.markdown(
        f'<span style="background:{lbl_color};color:white;padding:4px 14px;'
        f'border-radius:4px;font-size:0.85em;font-weight:700;">{lbl}</span>',
        unsafe_allow_html=True
    )
    st.markdown('')

    # Summary metrics
    total_impr  = int(df['Impressions'].sum()) if 'Impressions' in df.columns else 0
    total_clicks= int(df['Clicks'].sum())      if 'Clicks' in df.columns else 0
    total_sold  = int(df['Sold quantity'].sum())if 'Sold quantity' in df.columns else 0
    total_spend = df['Ad fees ($)'].sum()      if 'Ad fees ($)' in df.columns else 0
    total_sales = df['Sales ($)'].sum()        if 'Sales ($)' in df.columns else 0
    roas_overall = (total_sales / total_spend) if total_spend > 0 else 0

    _mc = st.columns(6)
    _mc[0].metric(T.get('report_metric_impr', '曝光'), f'{total_impr:,}')
    _mc[1].metric(T.get('report_metric_clicks', '点击'), f'{total_clicks:,}')
    _mc[2].metric(T.get('report_metric_sold', '出单'), f'{total_sold:,}')
    _mc[3].metric(T.get('report_metric_spend', '花费'), f'${total_spend:,.2f}')
    _mc[4].metric(T.get('report_metric_sales', '销售额'), f'${total_sales:,.2f}')
    _mc[5].metric('ROAS', f'{roas_overall:.2f}x')

    # Filter eBay's consolidated placement row
    _consolidated = 'Consolidated data from placements across eBay'
    for _id in ('Search Query', 'Seller Keyword', 'Title'):
        if _id in df.columns:
            df = df[df[_id].astype(str).str.strip() != _consolidated].copy()

    # Add action labels (always in zh internally)
    df = _add_action_labels(df)

    # Translation maps for action labels and word types
    _action_map = {
        '🟢 加大出价': T.get('report_action_boost', '🟢 加大出价'),
        '🔴 建议暂停': T.get('report_action_pause', '🔴 建议暂停'),
        '🟡 检查详情页': T.get('report_action_check', '🟡 检查详情页'),
        '🔵 提升出价': T.get('report_action_raise', '🔵 提升出价'),
        '⚪ 继续观察': T.get('report_action_watch', '⚪ 继续观察'),
    }
    _type_map = {
        '品牌词': T.get('report_type_brand', '品牌词'),
        '规格词': T.get('report_type_spec', '规格词'),
        '场景词': T.get('report_type_scenario', '场景词'),
        '核心词': T.get('report_type_core', '核心词'),
        '品类核心词': T.get('report_type_category', '品类核心词'),
    }
    _col_suggest = T.get('report_col_suggest', '建议')
    _col_word_type = T.get('report_col_word_type', '词类型')

    if '建议' in df.columns:
        df[_col_suggest] = df['建议'].map(_action_map).fillna(df['建议'])
        if _col_suggest != '建议':
            df.drop(columns=['建议'], inplace=True)

    # Identifier + type classification
    if report_type == 'search_query':
        id_col = 'Search Query'
        extra_cols = ['Keyword Match Type', 'Seller Keyword']
        brand_words = _detect_brand_words(df, query_col='Search Query', impr_col='Impressions')
        df[_col_word_type] = df['Search Query'].apply(
            lambda q: _type_map.get(_classify_query_simple(q, brand_words), _classify_query_simple(q, brand_words))
        )
        show_base = [id_col, _col_word_type, _col_suggest] + [c for c in extra_cols if c in df.columns]
    elif report_type == 'keyword':
        id_col = 'Seller Keyword'
        extra_cols = ['Keyword Match Type', 'Bid']
        show_base = [id_col, _col_suggest] + [c for c in extra_cols if c in df.columns]
    else:
        id_col = 'Title'
        extra_cols = ['Item ID', 'Price (Current or Last Price)']
        show_base = [id_col, _col_suggest] + [c for c in extra_cols if c in df.columns]

    display_metrics = [c for c in ['Impressions', 'Clicks', 'Sold quantity',
                                    'Ad fees ($)', 'Sales ($)', 'CVR%', 'ROAS', 'Avg CPC ($)']
                       if c in df.columns]

    # ── Summary insights ──
    insights = []
    if 'Impressions' in df.columns and total_impr > 0:
        cum = df.sort_values('Impressions', ascending=False)['Impressions'].cumsum()
        n80 = int((cum <= total_impr * 0.8).sum()) + 1
        insights.append(T.get('report_insight_top_n', '**前 {n} 个词** 贡献了 80% 的总曝光').format(n=n80))
    if _col_suggest in df.columns:
        _pause_label = T.get('report_action_pause', '🔴 建议暂停')
        waste = int((df[_col_suggest] == _pause_label).sum())
        if waste > 0:
            insights.append(T.get('report_insight_waste', '**{n} 个词** 有花费但 0 出单，建议暂停或降出价').format(n=waste))
    if report_type == 'search_query' and _col_word_type in df.columns and 'Impressions' in df.columns:
        top_type = df.groupby(_col_word_type)['Impressions'].sum().idxmax()
        insights.append(T.get('report_insight_top_type', '曝光主要来自「**{t}**」').format(t=top_type))

    if insights:
        st.info('  ·  '.join(insights))

    # ── 4 sort-view tabs ──
    sort_views = [
        (T.get('report_tab_impr', '📈 曝光最高'), 'Impressions'),
        (T.get('report_tab_click', '🖱️ 点击最多'), 'Clicks'),
        (T.get('report_tab_conv', '✅ 转化最好'), 'Sold quantity'),
        (T.get('report_tab_spend', '💸 花费最多'), 'Ad fees ($)'),
    ]
    valid_views = [(lbl2, col) for lbl2, col in sort_views if col in df.columns]
    tabs = st.tabs([lbl2 for lbl2, _ in valid_views])
    for tab, (_, sort_col) in zip(tabs, valid_views):
        with tab:
            sorted_df = df.sort_values(sort_col, ascending=False).head(20)
            show_cols = show_base + [c for c in display_metrics if c not in show_base]
            show_cols = [c for c in show_cols if c in sorted_df.columns]
            st.dataframe(sorted_df[show_cols].reset_index(drop=True),
                         use_container_width=True, height=420)


# ── PSAM Translations ─────────────────────────────────────────────────────────
_PSAM_LANG = {
    'zh': {
        'section_title': '广告数据分析',
        'upload_caption': '上传 eBay 广告报告（单个 Excel 多 Sheet 或最多 4 个 CSV），自动识别类型',
        'upload_label': '上传报告文件',
        'detected': '已识别', 'missing': '缺少（对应模块留空）',
        'no_data': '无法识别任何报告类型，请确认上传了 eBay 广告报告（PLG / PLP / Search Query）',
        'tab_actions': '✅ 行动清单',
        # KPIs
        'impressions': '曝光量', 'clicks': '点击量', 'sold': '销售量',
        'organic': '自然销售', 'ad_fees': '广告费', 'gmv': 'GMV',
        'rate': '实际费率', 'plg_sold': 'PLG 销售量',
        'impr_s': '曝光', 'click_s': '点击', 'sold_s': '出单',
        'spend': '花费', 'revenue': '销售额',
        # PLG
        'cps_analysis': 'CPS 分析',
        'cps_basis': '分析基础', 'cps_avg': '平均 CPS', 'cps_min': '最低 CPS', 'cps_max': '最高 CPS',
        'cps_ok': 'CPS ≤ $10', 'cps_hi': 'CPS > $10 → 建议迁 PLP',
        'cps_chart_title': 'CPS 分布（绿=健康 ≤$10，红=偏高 >$10）',
        'cps_avg_label': '均值', 'cps_threshold': '$10 阈值',
        'migrate_title': '推荐迁移至 PLP — {n} 条 Listing',
        'listing_detail': 'Listing 明细',
        'plp_campaign': 'PLP Campaign', 'plp_listing': 'PLP Listing 明细',
        # Search terms
        'kw_type': '词类型', 'kw_action': '建议',
        'kw_core': '核心词', 'kw_category': '品类核心词', 'kw_longtail': '长尾词',
        'kw_total': '{n} 条搜索词',
        'tab_impr': '曝光最高', 'tab_click': '点击最多', 'tab_cvr': '转化最好', 'tab_spend': '花费最多',
        'sug_bid_up': '加大出价', 'sug_hold': '维持出价',
        'sug_pause': '建议暂停', 'sug_reduce': '降低出价', 'sug_watch': '观察',
        'insight_top': '前 <b>{n}</b> 个词贡献了 80% 的总曝光',
        'insight_waste': '<b>{n}</b> 个词有花费但 0 出单，建议暂停或降出价',
        'insight_zero': '<b>{n}</b> 个词曝光>100 但无点击，检查相关性',
        # Actions
        'act_plp_title': '🎯 PLP 机会 Listing',
        'act_plp_caption': 'PLG 有成交但 CPS > $10 → 建议转 PLP 精准控价',
        'act_plp_ok': 'PLG 运营健康，暂无高成本 Listing ✅',
        'act_plp_count': '共 **{n}** 条 Listing 符合迁移条件',
        'act_kw_title': '🔑 搜索词关键动作',
        'act_total': '搜索词总数', 'act_converting': '转化词 ✅',
        'act_neg': '否词候选 ⚠️', 'act_irrelevant': '非相关词 🔇',
        'act_neg_help': '点击>10 但无出单', 'act_irrel_help': '曝光>100 但无点击',
        'act_neg_list': '**建议加否定（点击>10 无出单）**',
        'act_expand': '**📝 拓词建议（来自高转化搜索词）**',
        'act_core_kw': '核心词（单词）', 'act_long_kw': '长尾词（多词）',
        'act_budget_title': '💰 预算风险测算',
        'act_est_clicks': '预估日点击量', 'act_risk': '风险等级',
        'risk_hi': '🔴 高风险', 'risk_mid': '🟡 中风险', 'risk_ok': '🟢 正常',
        'budget_chart_title': '各活动预估日点击量 & 风险',
        'cps_dist_xlabel': 'CPS ($)', 'cps_dist_ylabel': 'Listing 数量',
        'no_plg': '未上传 PLG 报告', 'no_plp': '未上传 PLP Campaign / Listing 报告',
        'no_query': '未上传 Search Query 报告', 'no_camp': '未上传 PLP Campaign 报告',
        'no_opp': '暂无符合条件的 Listing',
        'debug_title': '🔍 调试：读取到的列名（前几列）',
        'ovr_no_data': '暂无 PLG / PLP 数据',
        'ovr_gmv_chart': 'GMV 对比', 'ovr_roas_chart': 'ROAS 对比',
        'ovr_target': '目标 10x', 'ovr_warn': '警戒 5x',
        'plg_no_sales': '无有成交 Listing',
    },
    'en': {
        'section_title': 'Ad Data Analysis',
        'upload_caption': 'Upload eBay ad reports (single Excel multi-sheet or up to 4 CSVs) — auto-detected',
        'upload_label': 'Upload Report Files',
        'detected': 'Detected', 'missing': 'Missing (section left blank)',
        'no_data': 'Cannot identify report type. Please upload a valid eBay ad report (PLG / PLP / Search Query).',
        'tab_actions': '✅ Action List',
        'impressions': 'Impressions', 'clicks': 'Clicks', 'sold': 'Sales Qty',
        'organic': 'Organic Sales', 'ad_fees': 'Ad Fees', 'gmv': 'GMV',
        'rate': 'Effective Rate', 'plg_sold': 'PLG Sales',
        'impr_s': 'Impressions', 'click_s': 'Clicks', 'sold_s': 'Orders',
        'spend': 'Ad Spend', 'revenue': 'Revenue',
        'cps_analysis': 'CPS Analysis',
        'cps_basis': 'Analysis Base', 'cps_avg': 'Avg CPS', 'cps_min': 'Min CPS', 'cps_max': 'Max CPS',
        'cps_ok': 'CPS ≤ $10', 'cps_hi': 'CPS > $10 → Migrate to PLP',
        'cps_chart_title': 'CPS Distribution (green=healthy ≤$10, red=high >$10)',
        'cps_avg_label': 'Average', 'cps_threshold': '$10 Threshold',
        'migrate_title': 'Recommended for PLP Migration — {n} Listings',
        'listing_detail': 'Listing Details',
        'plp_campaign': 'PLP Campaign', 'plp_listing': 'PLP Listing Details',
        'kw_type': 'KW Type', 'kw_action': 'Action',
        'kw_core': 'Core KW', 'kw_category': 'Category KW', 'kw_longtail': 'Long-tail KW',
        'kw_total': '{n} Search Terms',
        'tab_impr': 'Most Impressions', 'tab_click': 'Most Clicks', 'tab_cvr': 'Best CVR', 'tab_spend': 'Most Spend',
        'sug_bid_up': 'Increase Bid', 'sug_hold': 'Maintain Bid',
        'sug_pause': 'Pause Recommended', 'sug_reduce': 'Reduce Bid', 'sug_watch': 'Monitor',
        'insight_top': 'Top <b>{n}</b> terms drive 80% of total impressions',
        'insight_waste': '<b>{n}</b> terms have spend but 0 sales — suggest pausing or reducing bid',
        'insight_zero': '<b>{n}</b> terms have 100+ impressions but 0 clicks — check relevance',
        'act_plp_title': '🎯 PLP Opportunity Listings',
        'act_plp_caption': 'PLG has sales but CPS > $10 → Migrate to PLP for cost control',
        'act_plp_ok': 'PLG is healthy — no high-cost listings ✅',
        'act_plp_count': '**{n}** listings qualify for PLP migration',
        'act_kw_title': '🔑 Key Search Term Actions',
        'act_total': 'Total Terms', 'act_converting': 'Converting KW ✅',
        'act_neg': 'Neg Candidates ⚠️', 'act_irrelevant': 'Irrelevant KW 🔇',
        'act_neg_help': 'Clicks>10, 0 sales', 'act_irrel_help': 'Impr>100, 0 clicks',
        'act_neg_list': '**Suggested Negatives (clicks>10, 0 sales)**',
        'act_expand': '**📝 Keyword Expansion (from top converting terms)**',
        'act_core_kw': 'Core KW (1-word)', 'act_long_kw': 'Long-tail KW (multi-word)',
        'act_budget_title': '💰 Budget Risk Analysis',
        'act_est_clicks': 'Est. Daily Clicks', 'act_risk': 'Risk Level',
        'risk_hi': '🔴 High Risk', 'risk_mid': '🟡 Medium Risk', 'risk_ok': '🟢 Normal',
        'budget_chart_title': 'Est. Daily Clicks & Risk per Campaign',
        'cps_dist_xlabel': 'CPS ($)', 'cps_dist_ylabel': 'No. of Listings',
        'no_plg': 'PLG report not uploaded', 'no_plp': 'PLP Campaign / Listing report not uploaded',
        'no_query': 'Search Query report not uploaded', 'no_camp': 'PLP Campaign report not uploaded',
        'no_opp': 'No listings meet the migration criteria',
        'debug_title': '🔍 Debug: columns found (first few)',
        'ovr_no_data': 'No PLG / PLP data available',
        'ovr_gmv_chart': 'GMV Comparison', 'ovr_roas_chart': 'ROAS Comparison',
        'ovr_target': 'Target 10x', 'ovr_warn': 'Warn 5x',
        'plg_no_sales': 'No listings with sales',
    },
    'hi': {
        'section_title': 'विज्ञापन डेटा विश्लेषण',
        'upload_caption': 'eBay विज्ञापन रिपोर्ट अपलोड करें (Excel या CSV) — प्रकार स्वतः पहचाना जाएगा',
        'upload_label': 'रिपोर्ट फ़ाइलें अपलोड करें',
        'detected': 'पहचाने गए', 'missing': 'लापता (अनुभाग खाली)',
        'no_data': 'रिपोर्ट प्रकार पहचाना नहीं जा सका। कृपया eBay विज्ञापन रिपोर्ट अपलोड करें।',
        'tab_actions': '✅ कार्य सूची',
        'impressions': 'इंप्रेशन', 'clicks': 'क्लिक', 'sold': 'बिक्री',
        'organic': 'ऑर्गेनिक बिक्री', 'ad_fees': 'विज्ञापन शुल्क', 'gmv': 'GMV',
        'rate': 'प्रभावी दर', 'plg_sold': 'PLG बिक्री',
        'impr_s': 'इंप्रेशन', 'click_s': 'क्लिक', 'sold_s': 'ऑर्डर',
        'spend': 'व्यय', 'revenue': 'राजस्व',
        'cps_analysis': 'CPS विश्लेषण',
        'cps_basis': 'विश्लेषण आधार', 'cps_avg': 'औसत CPS', 'cps_min': 'न्यूनतम CPS', 'cps_max': 'अधिकतम CPS',
        'cps_ok': 'CPS ≤ $10', 'cps_hi': 'CPS > $10 → PLP में स्थानांतरित करें',
        'cps_chart_title': 'CPS वितरण (हरा=स्वस्थ ≤$10, लाल=अधिक >$10)',
        'cps_avg_label': 'औसत', 'cps_threshold': '$10 सीमा',
        'migrate_title': 'PLP माइग्रेशन के लिए अनुशंसित — {n} लिस्टिंग',
        'listing_detail': 'लिस्टिंग विवरण',
        'plp_campaign': 'PLP अभियान', 'plp_listing': 'PLP लिस्टिंग विवरण',
        'kw_type': 'KW प्रकार', 'kw_action': 'कार्रवाई',
        'kw_core': 'मुख्य KW', 'kw_category': 'श्रेणी KW', 'kw_longtail': 'लॉन्ग-टेल KW',
        'kw_total': '{n} खोज शब्द',
        'tab_impr': 'सर्वाधिक इंप्रेशन', 'tab_click': 'सर्वाधिक क्लिक', 'tab_cvr': 'सर्वश्रेष्ठ CVR', 'tab_spend': 'सर्वाधिक व्यय',
        'sug_bid_up': 'बोली बढ़ाएं', 'sug_hold': 'बोली बनाए रखें',
        'sug_pause': 'रोकने की सिफारिश', 'sug_reduce': 'बोली कम करें', 'sug_watch': 'निगरानी',
        'insight_top': 'शीर्ष <b>{n}</b> शब्द 80% इंप्रेशन देते हैं',
        'insight_waste': '<b>{n}</b> शब्दों पर व्यय है लेकिन 0 बिक्री — रोकने या बोली घटाने की सिफारिश',
        'insight_zero': '<b>{n}</b> शब्दों पर 100+ इंप्रेशन लेकिन 0 क्लिक — प्रासंगिकता जांचें',
        'act_plp_title': '🎯 PLP अवसर लिस्टिंग',
        'act_plp_caption': 'PLG में बिक्री है लेकिन CPS > $10 → PLP में स्थानांतरित करें',
        'act_plp_ok': 'PLG स्वस्थ है — कोई उच्च-लागत लिस्टिंग नहीं ✅',
        'act_plp_count': '**{n}** लिस्टिंग माइग्रेशन के लिए योग्य',
        'act_kw_title': '🔑 मुख्य खोज शब्द कार्रवाई',
        'act_total': 'कुल शब्द', 'act_converting': 'परिवर्तित KW ✅',
        'act_neg': 'नकारात्मक उम्मीदवार ⚠️', 'act_irrelevant': 'असंबंधित KW 🔇',
        'act_neg_help': 'क्लिक>10, 0 बिक्री', 'act_irrel_help': 'इंप्रेशन>100, 0 क्लिक',
        'act_neg_list': '**नकारात्मक के लिए सुझाए गए (क्लिक>10, 0 बिक्री)**',
        'act_expand': '**📝 KW विस्तार (शीर्ष परिवर्तित शब्दों से)**',
        'act_core_kw': 'मुख्य KW (1 शब्द)', 'act_long_kw': 'लॉन्ग-टेल KW (बहु-शब्द)',
        'act_budget_title': '💰 बजट जोखिम विश्लेषण',
        'act_est_clicks': 'अनुमानित दैनिक क्लिक', 'act_risk': 'जोखिम स्तर',
        'risk_hi': '🔴 उच्च जोखिम', 'risk_mid': '🟡 मध्यम जोखिम', 'risk_ok': '🟢 सामान्य',
        'budget_chart_title': 'अनुमानित दैनिक क्लिक और जोखिम',
        'cps_dist_xlabel': 'CPS ($)', 'cps_dist_ylabel': 'लिस्टिंग संख्या',
        'no_plg': 'PLG रिपोर्ट अपलोड नहीं', 'no_plp': 'PLP Campaign / Listing रिपोर्ट अपलोड नहीं',
        'no_query': 'Search Query रिपोर्ट अपलोड नहीं', 'no_camp': 'PLP Campaign रिपोर्ट अपलोड नहीं',
        'no_opp': 'कोई लिस्टिंग मानदंड पूरा नहीं करती',
        'debug_title': '🔍 डीबग: पाए गए कॉलम नाम',
        'ovr_no_data': 'PLG / PLP डेटा उपलब्ध नहीं',
        'ovr_gmv_chart': 'GMV तुलना', 'ovr_roas_chart': 'ROAS तुलना',
        'ovr_target': 'लक्ष्य 10x', 'ovr_warn': 'चेतावनी 5x',
        'plg_no_sales': 'बिक्री के साथ कोई लिस्टिंग नहीं',
    },
}
# ja / ko fall back to English
_PSAM_LANG['ja'] = _PSAM_LANG['en']
_PSAM_LANG['ko'] = _PSAM_LANG['en']


def _pt(PT: dict, key: str, **kwargs) -> str:
    v = PT.get(key, key)
    return v.format(**kwargs) if kwargs else v


# ── PSAM Analysis Module ───────────────────────────────────────────────────────

_PC_PLG = {
    'impressions': 'Promoted Listings Impressions (via eBay Placements)',
    'clicks': 'Total Promoted Listings Clicks',
    'sold': 'Total Promoted Listings Sold quantity',
    'organic_sold': 'Organic Sold Quantity',
    'sales': 'Total Promoted Listings Sales',
    'ad_fees': 'Ad fees',
    'roas': 'Return on Ad spend (Sales/Ad fees)',
    'avg_cps': 'Average cost per sale',
    'cvr': 'Promoted Listings Conversion rate (Promoted Listings Sold quantity/Promoted Listings Clicks)',
    'title': 'Title', 'status': 'Status',
    'price': 'Price (Current or Last Price)', 'campaign': 'Campaign name', 'item_id': 'Item ID',
}
_PC_CAMP = {
    'campaign': 'Campaign name', 'status': 'Status', 'targeting': 'Targeting strategy',
    'budget': 'Daily budget', 'max_cpc': 'Max CPC',
    'impressions': 'Impressions', 'clicks': 'Clicks', 'ctr': 'CTR', 'sold': 'Sold quantity',
    'ad_fees': 'Ad fees (in billing currency)', 'sales': 'Sales (in billing currency)',
    'roas': 'Return on Ad spend (Sales/Ad fees)',
    'avg_cps': 'Average cost per sale (in billing currency)',
    'avg_cpc': 'Average cost per click (in billing currency)',
}
_PC_LIST = {
    'campaign': 'Campaign name', 'item_id': 'Item ID', 'title': 'Title',
    'status': 'Status', 'price': 'Price (Current or Last Price)',
    'impressions': 'Impressions', 'clicks': 'Clicks', 'ctr': 'CTR', 'sold': 'Sold quantity',
    'ad_fees': 'Ad fees', 'sales': 'Sales', 'roas': 'Return on Ad spend',
    'avg_cps': 'Average cost per sale', 'avg_cpc': 'Average cost per click',
}
_PC_QUERY = {
    'campaign': 'Campaign name', 'keyword': 'Seller Keyword', 'query': 'Search Query',
    'impressions': 'Impressions', 'clicks': 'Clicks', 'ctr': 'CTR', 'sold': 'Sold quantity',
    'ad_fees': 'Ad fees', 'sales': 'Sales', 'roas': 'Return on Ad spend',
    'avg_cps': 'Average cost per sale', 'avg_cpc': 'Average cost per click',
}


def _psam_detect(df: pd.DataFrame):
    cols_lower = {c.lower().strip() for c in df.columns}
    has = lambda s: any(s in c for c in cols_lower)
    if has('search query'): return 'query'
    if has('promoted listings impressions'): return 'plg'
    if has('max cpc') and not has('item id'): return 'campaign'
    if has('item id') and has('average cost per click'): return 'listing'
    return None


def _find_col(df: pd.DataFrame, target: str):
    if target in df.columns: return target
    tl = target.lower()
    for c in df.columns:
        if c.lower().strip() == tl: return c
    for c in df.columns:
        if tl in c.lower() or c.lower() in tl: return c
    return None


def _pn(df, cm, k):
    target = cm.get(k, '')
    c = _find_col(df, target) if target else None
    if c:
        return pd.to_numeric(df[c].astype(str).str.replace(r'[$,%]', '', regex=True), errors='coerce').fillna(0)
    return pd.Series([0.0] * len(df), index=df.index)


def _ps(df, cm, k):
    return float(_pn(df, cm, k).sum()) if df is not None and not df.empty else 0.0


def _pc(df, cm, k):
    target = cm.get(k, '')
    c = _find_col(df, target) if target else None
    return df[c].fillna('').astype(str) if c else pd.Series([''] * len(df))


def _fm(v): return f'${v:,.2f}' if v else '—'
def _fp(v):
    if not v: return '—'
    return f'{v*100:.2f}%' if v < 1 else f'{v:.2f}%'
def _fn(v): return f'{int(v):,}' if v else '0'
def _fr(v): return f'{v:.2f}x' if v else '—'
def _rc(v): return '#2DB97C' if v >= 10 else '#E8A83E' if v >= 5 else '#E56F6F'


def _kpi_html(cards):
    n = len(cards)
    inner = ''
    for c in cards:
        col = c.get('color', '#0A2540')
        inner += (
            f'<div style="background:#fff;border:1px solid #E3E8EF;border-radius:10px;padding:14px 12px;">'
            f'<div style="font-size:10px;color:#8898AA;text-transform:uppercase;letter-spacing:.6px;font-weight:600">{c["label"]}</div>'
            f'<div style="font-size:20px;font-weight:800;line-height:1.2;color:{col};margin:6px 0 2px">{c["value"]}</div>'
            f'<div style="font-size:11px;color:#8898AA">{c.get("sub","")}</div>'
            f'</div>'
        )
    return (f'<div style="display:grid;grid-template-columns:repeat({n},1fr);gap:10px;margin-bottom:14px">'
            f'{inner}</div>')


@st.cache_data(show_spinner=False)
def _parse_psam(file_bytes: bytes, filename: str) -> dict:
    D = {'plg': None, 'campaign': None, 'listing': None, 'query': None}
    debug_cols = []

    def _try(df):
        df.columns = df.columns.str.strip()
        debug_cols.extend(list(df.columns[:8]))
        t = _psam_detect(df)
        if t and D[t] is None:
            D[t] = df
            return True
        return False

    if filename.lower().endswith('.xlsx'):
        try:
            xls = pd.ExcelFile(BytesIO(file_bytes))
            for sheet in xls.sheet_names:
                for skip in (0, 1, 2, 3):
                    try:
                        df = pd.read_excel(xls, sheet_name=sheet, skiprows=skip)
                        if _try(df): break
                    except Exception: pass
        except Exception: pass
    else:
        for enc in ('utf-8-sig', 'latin-1'):
            for skip in (0, 1, 2, 3):
                try:
                    df = pd.read_csv(BytesIO(file_bytes), encoding=enc, skiprows=skip)
                    if _try(df):
                        return D
                except Exception: continue
    D['_debug_cols'] = debug_cols[:16]
    return D


def _overview_card_html(label: str, color: str, metrics: list) -> str:
    rows_html = ''
    for m in metrics:
        val_color = m.get('color', '#0A2540')
        rows_html += (
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;'
            f'padding:7px 0;border-bottom:1px solid #F0F4F8;">'
            f'<span style="font-size:12px;color:#8898AA">{m["label"]}</span>'
            f'<span style="font-size:14px;font-weight:800;color:{val_color}">{m["value"]}</span>'
            f'</div>'
        )
    return (
        f'<div style="background:#fff;border:2px solid {color};border-radius:12px;overflow:hidden;">'
        f'<div style="background:{color};padding:8px 14px;">'
        f'<span style="color:#fff;font-size:12px;font-weight:800;letter-spacing:.5px">{label}</span>'
        f'</div>'
        f'<div style="padding:4px 14px 10px">{rows_html}</div>'
        f'</div>'
    )


def _psam_overview(D, PT: dict = None):
    PT = PT or _PSAM_LANG['zh']
    plg, camp = D['plg'], D['campaign']
    if plg is None and camp is None:
        q = D.get('query')
        if q is not None and not q.empty:
            # Only Search Query uploaded — show its summary KPIs here
            imp  = _ps(q, _PC_QUERY, 'impressions'); clk = _ps(q, _PC_QUERY, 'clicks')
            sold = _ps(q, _PC_QUERY, 'sold');        fee = _ps(q, _PC_QUERY, 'ad_fees')
            sal  = _ps(q, _PC_QUERY, 'sales')
            roas = sal / fee if fee > 0 else 0
            ctr  = clk / imp if imp > 0 else 0
            cvr  = sold / clk if clk > 0 else 0
            n_terms = len(q)
            st.markdown(_kpi_html([
                {'label': PT.get('impr_s','曝光'),   'value': _fn(imp)},
                {'label': PT.get('click_s','点击'),  'value': _fn(clk)},
                {'label': 'CTR',                     'value': _fp(ctr)},
                {'label': PT.get('sold_s','出单'),   'value': _fn(sold)},
                {'label': 'CVR',                     'value': _fp(cvr)},
                {'label': PT.get('spend','花费'),    'value': _fm(fee)},
                {'label': PT.get('revenue','销售额'),'value': _fm(sal)},
                {'label': 'ROAS',                    'value': _fr(roas), 'color': _rc(roas)},
            ]), unsafe_allow_html=True)
            st.caption(PT.get('ovr_query_hint', f'共 {n_terms} 条搜索词 · 点击 🔍 Search Terms 查看详细分析'))
        else:
            st.info(PT.get('ovr_no_data','暂无 PLG / PLP 数据'))
        return

    # Collect per-product stats
    sections = []
    if plg is not None and not plg.empty:
        imp  = _ps(plg, _PC_PLG, 'impressions'); clk = _ps(plg, _PC_PLG, 'clicks')
        sold = _ps(plg, _PC_PLG, 'sold');        org = _ps(plg, _PC_PLG, 'organic_sold')
        sales= _ps(plg, _PC_PLG, 'sales');       fees= _ps(plg, _PC_PLG, 'ad_fees')
        roas = sales / fees if fees > 0 else 0
        ctr  = clk / imp if imp > 0 else 0
        cvr  = sold / clk if clk > 0 else 0
        sections.append((PT.get('ovr_plg','PLG') + ' (Pay per Sale)', '#635BFF', [
            {'label': PT['impressions'], 'value': _fn(imp)},
            {'label': PT['clicks'],      'value': _fn(clk)},
            {'label': 'CTR',             'value': _fp(ctr)},
            {'label': PT['plg_sold'],    'value': _fn(sold)},
            {'label': PT['organic'],     'value': _fn(org)},
            {'label': 'CVR',             'value': _fp(cvr)},
            {'label': PT['ad_fees'],     'value': _fm(fees)},
            {'label': PT['gmv'],         'value': _fm(sales)},
            {'label': 'ROAS',            'value': _fr(roas), 'color': _rc(roas)},
        ]))

    if camp is not None and not camp.empty:
        for label, color, pat in [('PLP · Smart Targeting', '#2DB97C', 'smart'), ('PLP · Manual Targeting', '#E8A83E', 'manual')]:
            sub = camp[_pc(camp, _PC_CAMP, 'targeting').str.contains(pat, case=False, na=False)]
            if sub.empty: continue
            imp  = _ps(sub, _PC_CAMP, 'impressions'); clk = _ps(sub, _PC_CAMP, 'clicks')
            sold = _ps(sub, _PC_CAMP, 'sold')
            sales= _ps(sub, _PC_CAMP, 'sales');       fees= _ps(sub, _PC_CAMP, 'ad_fees')
            roas = sales / fees if fees > 0 else 0
            ctr  = clk / imp if imp > 0 else 0
            cvr  = sold / clk if clk > 0 else 0
            sections.append((label, color, [
                {'label': PT['impressions'], 'value': _fn(imp)},
                {'label': PT['clicks'],      'value': _fn(clk)},
                {'label': 'CTR',             'value': _fp(ctr)},
                {'label': PT['sold'],        'value': _fn(sold)},
                {'label': 'CVR',             'value': _fp(cvr)},
                {'label': PT['ad_fees'],     'value': _fm(fees)},
                {'label': PT['gmv'],         'value': _fm(sales)},
                {'label': 'ROAS',            'value': _fr(roas), 'color': _rc(roas)},
            ]))
        if len([s for s in sections if 'PLP' in s[0]]) == 0:
            imp  = _ps(camp, _PC_CAMP, 'impressions'); clk = _ps(camp, _PC_CAMP, 'clicks')
            sold = _ps(camp, _PC_CAMP, 'sold')
            sales= _ps(camp, _PC_CAMP, 'sales');       fees= _ps(camp, _PC_CAMP, 'ad_fees')
            roas = sales / fees if fees > 0 else 0
            sections.append(('PLP', '#E8A83E', [
                {'label': PT['impressions'], 'value': _fn(imp)},
                {'label': PT['clicks'],      'value': _fn(clk)},
                {'label': PT['sold'],        'value': _fn(sold)},
                {'label': PT['ad_fees'],     'value': _fm(fees)},
                {'label': PT['gmv'],         'value': _fm(sales)},
                {'label': 'ROAS',            'value': _fr(roas), 'color': _rc(roas)},
            ]))

    n = len(sections)
    if n == 0: st.info(PT.get('ovr_no_data','暂无数据')); return
    cols = st.columns(n)
    gmv_vals = []; roas_vals = []; labels = []; colors = []
    for col, (label, color, metrics) in zip(cols, sections):
        with col:
            st.markdown(_overview_card_html(label, color, metrics), unsafe_allow_html=True)
        labels.append(label); colors.append(color)
        for m in metrics:
            if m['label'] == 'GMV':
                gmv_vals.append(float(m['value'].replace('$','').replace(',','').replace('—','0') or 0))
            if m['label'] == 'ROAS':
                roas_vals.append(float(m['value'].replace('x','').replace('—','0') or 0))

    # Bar charts
    if n >= 2 and gmv_vals and roas_vals:
        st.markdown('---')
        import matplotlib.pyplot as plt
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.2))
        short_labels = [l.split(' ')[0] + (' ' + l.split(' ')[1] if len(l.split(' ')) > 1 else '') for l in labels]
        ax1.bar(short_labels, gmv_vals, color=colors, width=0.45, edgecolor='none', zorder=3)
        ax1.set_title(PT.get('ovr_gmv_chart','GMV'), fontweight='bold', pad=8)
        ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f'${x/1000:.1f}K' if x >= 1000 else f'${x:.0f}'))
        for i, v in enumerate(gmv_vals):
            ax1.text(i, v + max(gmv_vals) * 0.01, f'${v:,.0f}', ha='center', va='bottom', fontsize=8, fontweight='bold')
        ax1.spines[['top', 'right']].set_visible(False); ax1.set_facecolor('#fafafa')
        ax2.bar(short_labels, roas_vals, color=colors, width=0.45, edgecolor='none', zorder=3)
        ax2.set_title(PT.get('ovr_roas_chart','ROAS'), fontweight='bold', pad=8)
        ax2.axhline(y=10, color='#2DB97C', linestyle='--', linewidth=1, alpha=0.6, label=PT.get('ovr_target','10x'))
        ax2.axhline(y=5,  color='#E8A83E', linestyle='--', linewidth=1, alpha=0.6, label=PT.get('ovr_warn','5x'))
        for i, v in enumerate(roas_vals):
            ax2.text(i, v + max(roas_vals) * 0.01, f'{v:.1f}x', ha='center', va='bottom', fontsize=8, fontweight='bold')
        ax2.spines[['top', 'right']].set_visible(False); ax2.set_facecolor('#fafafa')
        ax2.legend(fontsize=8)
        fig.patch.set_facecolor('#fafafa'); plt.tight_layout()
        st.pyplot(fig); plt.close(fig)


def _psam_plg(D, PT: dict = None):
    PT = PT or _PSAM_LANG['zh']
    plg = D['plg']
    if plg is None or plg.empty: st.info(PT.get('no_plg','未上传 PLG 报告')); return
    sales = _ps(plg, _PC_PLG, 'sales'); fees = _ps(plg, _PC_PLG, 'ad_fees')
    clicks = _ps(plg, _PC_PLG, 'clicks'); sold = _ps(plg, _PC_PLG, 'sold')
    rate = fees / sales if sales > 0 else 0; cvr = sold / clicks if clicks > 0 else 0
    roas = sales / fees if fees > 0 else 0
    st.markdown(_kpi_html([
        {'label': PT['impressions'], 'value': _fn(_ps(plg, _PC_PLG, 'impressions'))},
        {'label': PT['clicks'],      'value': _fn(clicks)},
        {'label': PT['plg_sold'],   'value': _fn(sold)},
        {'label': PT['organic'],    'value': _fn(_ps(plg, _PC_PLG, 'organic_sold'))},
        {'label': PT['gmv'],        'value': _fm(sales)},
        {'label': PT['ad_fees'],    'value': _fm(fees)},
        {'label': PT['rate'],       'value': _fp(rate)},
        {'label': 'ROAS',           'value': _fr(roas), 'color': _rc(roas)},
        {'label': 'CVR',            'value': _fp(cvr)},
    ]), unsafe_allow_html=True)
    sold_col = _pn(plg, _PC_PLG, 'sold')
    has_sales = plg[sold_col > 0].copy()
    if not has_sales.empty:
        cv = _pn(has_sales, _PC_PLG, 'avg_cps')
        cv_valid = cv[cv > 0]
        avg_c = float(cv_valid.mean()) if not cv_valid.empty else 0
        hi = int((cv_valid > 10).sum()); ok = int((cv_valid <= 10).sum())
        st.markdown(f'**💰 {PT.get("cps_analysis","CPS 分析")}**')
        st.markdown(_kpi_html([
            {'label': 'Listing', 'value': str(len(has_sales)), 'sub': PT.get('cps_basis','分析基础')},
            {'label': PT['cps_avg'], 'value': _fm(avg_c), 'color': '#E56F6F' if avg_c > 10 else '#E8A83E' if avg_c > 5 else '#2DB97C'},
            {'label': PT['cps_min'], 'value': _fm(float(cv_valid.min())) if not cv_valid.empty else '—', 'color': '#2DB97C'},
            {'label': PT['cps_max'], 'value': _fm(float(cv_valid.max())) if not cv_valid.empty else '—', 'color': '#E56F6F' if (not cv_valid.empty and cv_valid.max() > 10) else '#0A2540'},
            {'label': PT['cps_ok'],  'value': str(ok), 'color': '#2DB97C'},
            {'label': PT['cps_hi'],  'value': str(hi), 'color': '#E56F6F' if hi > 0 else '#2DB97C'},
        ]), unsafe_allow_html=True)

        if not cv_valid.empty and len(cv_valid) >= 3:
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(8, 2.8))
            bins = np.arange(0, min(cv_valid.max() + 5, 60), 2)
            clrs = ['#E56F6F' if b >= 10 else '#2DB97C' for b in bins[:-1]]
            n_arr, edges, patches = ax.hist(cv_valid, bins=bins, edgecolor='white', linewidth=0.5)
            for patch, clr in zip(patches, clrs): patch.set_facecolor(clr)
            ax.axvline(x=10, color='#E56F6F', linestyle='--', linewidth=1.5, label=PT.get('cps_threshold','$10'))
            ax.axvline(x=avg_c, color='#635BFF', linestyle=':', linewidth=1.5, label=f'{PT.get("cps_avg_label","Avg")} {_fm(avg_c)}')
            ax.set_xlabel(PT.get('cps_dist_xlabel','CPS ($)')); ax.set_ylabel(PT.get('cps_dist_ylabel','Listings'))
            ax.set_title(PT.get('cps_chart_title','CPS Distribution'), fontsize=10)
            ax.spines[['top','right']].set_visible(False)
            ax.legend(fontsize=8); fig.patch.set_facecolor('#fafafa'); plt.tight_layout()
            st.pyplot(fig); plt.close(fig)

        migrate = has_sales[_pn(has_sales, _PC_PLG, 'avg_cps') > 10].copy()
        if not migrate.empty:
            cps_actual = _find_col(migrate, _PC_PLG.get('avg_cps',''))
            migrate = migrate.sort_values(by=cps_actual, ascending=False) if cps_actual else migrate
            st.markdown(f'**🚀 {_pt(PT, "migrate_title", n=len(migrate))}**')
            show = [_find_col(migrate, _PC_PLG[k]) for k in ('status','title','price','sold','ad_fees','avg_cps') if _find_col(migrate, _PC_PLG.get(k,''))]
            st.dataframe(migrate[show], use_container_width=True, hide_index=True)

    st.markdown(f'**{PT.get("listing_detail","Listing Detail")}**')
    s_actual = _find_col(plg, _PC_PLG.get('sales',''))
    srt = plg.sort_values(by=s_actual, ascending=False) if s_actual else plg
    show = [_find_col(srt, _PC_PLG[k]) for k in ('status','title','price','impressions','clicks','sold','organic_sold','sales','ad_fees','avg_cps') if _find_col(srt, _PC_PLG.get(k,''))]
    st.dataframe(srt[show], use_container_width=True, hide_index=True)


def _psam_plp(D, PT: dict = None):
    PT = PT or _PSAM_LANG['zh']
    camp, lst = D['campaign'], D['listing']
    if (camp is None or camp.empty) and (lst is None or lst.empty):
        st.info(PT.get('no_plp','未上传 PLP Campaign / Listing 报告')); return
    if camp is not None and not camp.empty:
        st.markdown(f'**{PT.get("plp_campaign","PLP Campaign")}**')
        show = [_PC_CAMP[k] for k in ('campaign','status','targeting','budget','max_cpc','impressions','clicks','ctr','sold','ad_fees','sales','roas','avg_cps','avg_cpc') if _PC_CAMP.get(k,'') in camp.columns]
        st.dataframe(camp[show], use_container_width=True, hide_index=True)
    if lst is not None and not lst.empty:
        st.markdown(f'**{PT.get("plp_listing","PLP Listing 明细")}**')
        s_c = _PC_LIST.get('sales','')
        srt = lst.sort_values(by=s_c, ascending=False) if s_c in lst.columns else lst
        show = [_PC_LIST[k] for k in ('campaign','title','status','price','impressions','clicks','ctr','sold','ad_fees','sales','roas','avg_cps') if _PC_LIST.get(k,'') in srt.columns]
        st.dataframe(srt[show], use_container_width=True, hide_index=True)


def _kw_type(term: str, PT: dict = None) -> str:
    PT = PT or _PSAM_LANG['zh']
    t = str(term).strip(); words = t.split()
    if len(words) == 1: return PT.get('kw_core', '核心词')
    if len(words) == 2: return PT.get('kw_category', '品类核心词')
    return PT.get('kw_longtail', '长尾词')


def _kw_suggest(sold, clicks, fees, roas, PT: dict = None) -> tuple:
    PT = PT or _PSAM_LANG['zh']
    if sold > 0 and roas >= 5: return (PT.get('sug_bid_up','加大出价'), '🟢')
    if sold > 0 and roas >= 2: return (PT.get('sug_hold','维持出价'), '🟡')
    if sold > 0: return (PT.get('sug_watch','观察'), '🟡')
    if fees > 0 and clicks > 10: return (PT.get('sug_pause','建议暂停'), '🔴')
    if fees > 0 and clicks > 0: return (PT.get('sug_reduce','降低出价'), '🟠')
    return (PT.get('sug_watch','观察'), '⚪')


def _psam_keywords(D, PT: dict = None):
    PT = PT or _PSAM_LANG['zh']
    q = D['query']
    if q is None or q.empty: st.info(PT.get('no_query','未上传 Search Query 报告')); return

    q_c   = _find_col(q, _PC_QUERY.get('query',''))
    imp_c = _find_col(q, _PC_QUERY.get('impressions',''))
    clk_c = _find_col(q, _PC_QUERY.get('clicks',''))
    sld_c = _find_col(q, _PC_QUERY.get('sold',''))
    fee_c = _find_col(q, _PC_QUERY.get('ad_fees',''))
    sal_c = _find_col(q, _PC_QUERY.get('sales',''))
    roas_c= _find_col(q, _PC_QUERY.get('roas',''))
    ctr_c = _find_col(q, _PC_QUERY.get('ctr',''))
    cpc_c = _find_col(q, _PC_QUERY.get('avg_cpc',''))
    kw_c  = _find_col(q, _PC_QUERY.get('keyword',''))
    camp_c= _find_col(q, _PC_QUERY.get('campaign',''))

    rows = q[~q[q_c].astype(str).str.match(r'(?i)consolidated data from placements')].copy() if q_c else q.copy()

    imp_n  = _pn(rows, _PC_QUERY, 'impressions')
    clk_n  = _pn(rows, _PC_QUERY, 'clicks')
    sld_n  = _pn(rows, _PC_QUERY, 'sold')
    fee_n  = _pn(rows, _PC_QUERY, 'ad_fees')
    sal_n  = _pn(rows, _PC_QUERY, 'sales')
    roas_n = _pn(rows, _PC_QUERY, 'roas')

    # ── KPI bar ─────────────────────────────────────────────────────────────────
    total_imp = imp_n.sum(); total_clk = clk_n.sum()
    total_sld = sld_n.sum(); total_fee = fee_n.sum()
    total_sal = sal_n.sum()
    total_roas = total_sal / total_fee if total_fee > 0 else 0
    st.markdown(_kpi_html([
        {'label': PT.get('impr_s','曝光'),   'value': _fn(total_imp)},
        {'label': PT.get('click_s','点击'),  'value': _fn(total_clk)},
        {'label': PT.get('sold_s','出单'),   'value': _fn(total_sld)},
        {'label': PT.get('spend','花费'),    'value': _fm(total_fee)},
        {'label': PT.get('revenue','销售额'),'value': _fm(total_sal)},
        {'label': 'ROAS', 'value': _fr(total_roas), 'color': _rc(total_roas)},
    ]), unsafe_allow_html=True)

    # ── Insight box ──────────────────────────────────────────────────────────────
    if imp_n.sum() > 0:
        sorted_imp = imp_n.sort_values(ascending=False)
        cum = sorted_imp.cumsum() / sorted_imp.sum()
        n80 = int((cum < 0.8).sum()) + 1
        waste_kws = int(((fee_n > 0) & (sld_n == 0)).sum())
        zero_clk  = int(((imp_n > 100) & (clk_n == 0)).sum())
        parts = [_pt(PT, 'insight_top', n=n80)]
        if waste_kws > 0: parts.append(_pt(PT, 'insight_waste', n=waste_kws))
        if zero_clk > 0:  parts.append(_pt(PT, 'insight_zero', n=zero_clk))
        st.markdown(
            f'<div style="background:#EEF2FF;border-left:4px solid #635BFF;padding:10px 14px;border-radius:6px;'
            f'font-size:13px;color:#3730A3;margin-bottom:14px">{"　·　".join(parts)}</div>',
            unsafe_allow_html=True
        )

    # ── Add derived columns ──────────────────────────────────────────────────────
    rows = rows.copy()
    if q_c: rows[PT.get('kw_type','词类型')] = rows[q_c].apply(lambda t: _kw_type(t, PT))
    suggest_labels = []; suggest_icons = []
    for s, c, f, r in zip(sld_n, clk_n, fee_n, roas_n):
        lbl, ico = _kw_suggest(s, c, f, r, PT)
        suggest_labels.append(lbl); suggest_icons.append(ico)
    rows[PT.get('kw_action','建议')] = [f'{i} {l}' for i, l in zip(suggest_icons, suggest_labels)]

    # ── Build display columns ───────────────────────────────────────────────────
    kw_type_col = PT.get('kw_type','词类型'); kw_act_col = PT.get('kw_action','建议')
    show_base = [c for c in [q_c, kw_type_col, kw_act_col, kw_c, camp_c, imp_c, clk_c, ctr_c, sld_c, fee_c, sal_c, roas_c, cpc_c] if c and c in rows.columns]

    # ── 4 sort tabs ─────────────────────────────────────────────────────────────
    st.markdown(f'**{_pt(PT, "kw_total", n=len(rows))}**')
    tab_imp, tab_clk, tab_cvr, tab_fee = st.tabs([PT.get('tab_impr','曝光最高'), PT.get('tab_click','点击最多'), PT.get('tab_cvr','转化最好'), PT.get('tab_spend','花费最多')])

    def _show(sort_col):
        df_s = rows.sort_values(by=sort_col, ascending=False) if sort_col and sort_col in rows.columns else rows
        st.dataframe(df_s[show_base].reset_index(drop=True), use_container_width=True, height=460)

    with tab_imp: _show(imp_c)
    with tab_clk: _show(clk_c)
    with tab_cvr: _show(sld_c)
    with tab_fee: _show(fee_c)


def _psam_actions(D, PT: dict = None):
    PT = PT or _PSAM_LANG['zh']
    import matplotlib.pyplot as plt
    plg, q, camp = D['plg'], D['query'], D['campaign']

    # ── Section 1: PLP Opportunity ───────────────────────────────────────────────
    st.markdown(f'#### {PT.get("act_plp_title","🎯 PLP 机会 Listing")}')
    st.caption(PT.get('act_plp_caption','PLG 有成交但 CPS > $10 → 建议转 PLP 精准控价'))
    if plg is not None and not plg.empty:
        sold_n = _pn(plg, _PC_PLG, 'sold'); cps_n = _pn(plg, _PC_PLG, 'avg_cps')
        opp = plg[(sold_n > 0) & (cps_n > 10)].copy()
        if not opp.empty:
            cps_actual = _find_col(opp, _PC_PLG.get('avg_cps',''))
            opp = opp.sort_values(by=cps_actual, ascending=False) if cps_actual else opp
            show = [_find_col(opp, _PC_PLG[k]) for k in ('title','price','sold','sales','ad_fees','avg_cps') if _find_col(opp, _PC_PLG.get(k,''))]
            st.markdown(_pt(PT, 'act_plp_count', n=len(opp)))
            st.dataframe(opp[show], use_container_width=True, hide_index=True)
        else:
            st.success(PT.get('act_plp_ok','PLG 运营健康 ✅'))
    else:
        st.info(PT.get('no_plg','未上传 PLG 报告'))

    st.markdown('---')

    # ── Section 2: Keyword analysis ──────────────────────────────────────────────
    st.markdown(f'#### {PT.get("act_kw_title","🔑 搜索词关键动作")}')
    if q is not None and not q.empty:
        q_c   = _find_col(q, _PC_QUERY.get('query',''))
        rows  = q[~q[q_c].astype(str).str.match(r'(?i)consolidated data from placements')].copy() if q_c else q.copy()
        sld_n = _pn(rows, _PC_QUERY, 'sold')
        clk_n = _pn(rows, _PC_QUERY, 'clicks')
        imp_n = _pn(rows, _PC_QUERY, 'impressions')
        fee_n = _pn(rows, _PC_QUERY, 'ad_fees')
        roas_n= _pn(rows, _PC_QUERY, 'roas')
        ctr_n = _pn(rows, _PC_QUERY, 'ctr')

        converting = rows[sld_n > 0]
        negative   = rows[(clk_n > 10) & (sld_n == 0)]
        irrelevant = rows[(imp_n > 100) & (clk_n == 0)]

        col1, col2, col3, col4 = st.columns(4)
        col1.metric(PT.get('act_total','搜索词总数'), len(rows))
        col2.metric(PT.get('act_converting','转化词 ✅'), len(converting))
        col3.metric(PT.get('act_neg','否词候选 ⚠️'), len(negative), help=PT.get('act_neg_help',''))
        col4.metric(PT.get('act_irrelevant','非相关词 🔇'), len(irrelevant), help=PT.get('act_irrel_help',''))

        if q_c and len(rows) > 0:
            type_counts = rows[q_c].apply(lambda t: _kw_type(t, PT)).value_counts()
            fig, ax = plt.subplots(figsize=(4, 3))
            ax.pie(type_counts.values, labels=type_counts.index, autopct='%1.0f%%',
                   colors=['#635BFF','#2DB97C','#E8A83E','#8898AA'][:len(type_counts)],
                   startangle=90, pctdistance=0.75)
            ax.set_title(PT.get('kw_type','词类型'), fontsize=10, fontweight='bold')
            fig.patch.set_facecolor('#fafafa')
            c_pie, c_neg = st.columns([1, 2])
            with c_pie: st.pyplot(fig); plt.close(fig)

            with c_neg:
                if not negative.empty:
                    st.markdown(PT.get('act_neg_list','**建议加否定（点击>10 无出单）**'))
                    neg_col = _find_col(negative, _PC_QUERY.get('query',''))
                    fee_col = _find_col(negative, _PC_QUERY.get('ad_fees',''))
                    neg_sorted = negative.sort_values(by=fee_col, ascending=False) if fee_col else negative
                    neg_terms = neg_sorted[neg_col].head(20).tolist() if neg_col else []
                    st.markdown(' '.join([f'`{t}`' for t in neg_terms]))

        st.markdown(PT.get('act_expand','**📝 拓词建议**'))
        if q_c and not converting.empty:
            sld_col = _find_col(converting, _PC_QUERY.get('sold',''))
            top_conv = converting.nlargest(30, sld_col) if sld_col else converting.head(30)
            core = [t for t in top_conv[q_c].tolist() if len(str(t).split()) == 1][:10]
            long = [t for t in top_conv[q_c].tolist() if len(str(t).split()) >= 2][:10]
            ec, el = st.columns(2)
            with ec:
                st.caption(PT.get('act_core_kw','核心词（单词）'))
                st.markdown(' '.join([f'`{t}`' for t in core]) if core else '—')
            with el:
                st.caption(PT.get('act_long_kw','长尾词（多词）'))
                st.markdown(' '.join([f'`{t}`' for t in long]) if long else '—')
    else:
        st.info(PT.get('no_query','未上传 Search Query 报告'))

    st.markdown('---')

    # ── Section 3: Budget risk ───────────────────────────────────────────────────
    st.markdown(f'#### {PT.get("act_budget_title","💰 预算风险测算")}')
    if camp is not None and not camp.empty:
        budget_n = _pn(camp, _PC_CAMP, 'budget'); cpc_n = _pn(camp, _PC_CAMP, 'avg_cpc')
        camp2 = camp.copy()
        est_clicks = (budget_n / cpc_n.replace(0, np.nan)).fillna(0).round(0)
        est_col = PT.get('act_est_clicks','预估日点击量')
        risk_col = PT.get('act_risk','风险等级')
        camp2[est_col] = est_clicks.astype(int)
        def _risk_label(b, c):
            if c <= 0 or b <= 0: return '—'
            ec = b / c
            return PT.get('risk_hi','🔴 高风险') if ec < 20 else PT.get('risk_mid','🟡 中风险') if ec < 50 else PT.get('risk_ok','🟢 正常')
        camp2[risk_col] = [_risk_label(b, c) for b, c in zip(budget_n, cpc_n)]

        camp_c_col  = _find_col(camp2, _PC_CAMP.get('campaign',''))
        budget_col  = _find_col(camp2, _PC_CAMP.get('budget',''))
        maxcpc_col  = _find_col(camp2, _PC_CAMP.get('max_cpc',''))
        avgcpc_col  = _find_col(camp2, _PC_CAMP.get('avg_cpc',''))
        base = [c for c in [camp_c_col, budget_col, maxcpc_col, avgcpc_col] if c]
        st.dataframe(camp2[base + [est_col, risk_col]], use_container_width=True, hide_index=True)

        if camp_c_col and len(camp2) > 1:
            names = camp2[camp_c_col].astype(str).str[:20].tolist()
            ec_vals = est_clicks.tolist()
            bar_colors = ['#E56F6F' if v < 20 else '#E8A83E' if v < 50 else '#2DB97C' for v in ec_vals]
            fig2, ax2 = plt.subplots(figsize=(8, max(2.5, len(names) * 0.35)))
            ax2.barh(names, ec_vals, color=bar_colors, edgecolor='none')
            ax2.axvline(x=20, color='#E56F6F', linestyle='--', linewidth=1, label=PT.get('risk_hi','🔴 High'))
            ax2.axvline(x=50, color='#E8A83E', linestyle='--', linewidth=1, label=PT.get('risk_mid','🟡 Mid'))
            ax2.set_xlabel(PT.get('act_est_clicks','预估日点击量')); ax2.set_title(PT.get('budget_chart_title','Budget Risk'), fontsize=10, fontweight='bold')
            ax2.spines[['top','right']].set_visible(False); ax2.legend(fontsize=8)
            fig2.patch.set_facecolor('#fafafa'); plt.tight_layout()
            st.pyplot(fig2); plt.close(fig2)
    else:
        st.info(PT.get('no_camp','未上传 PLP Campaign 报告'))


def _render_psam_section(key_suffix: str = '', lang: str = 'zh'):
    PT = _PSAM_LANG.get(lang, _PSAM_LANG['zh'])
    st.markdown('---')
    st.subheader(f'📊 {PT.get("section_title","广告数据分析")}')
    st.caption(PT.get('upload_caption',''))
    uploaded = st.file_uploader(
        PT.get('upload_label','上传报告文件'), type=['xlsx', 'csv'],
        accept_multiple_files=True, key=f'psam_upload_{key_suffix}',
    )
    if not uploaded: return
    D = {'plg': None, 'campaign': None, 'listing': None, 'query': None}
    all_debug_cols = []
    for f in uploaded:
        d = _parse_psam(f.getvalue(), f.name)
        debug = d.pop('_debug_cols', [])
        all_debug_cols.extend(debug)
        for k, v in d.items():
            if v is not None and D[k] is None: D[k] = v
    if all(v is None for v in D.values()):
        st.error(PT.get('no_data','无法识别任何报告类型'))
        if all_debug_cols:
            with st.expander(PT.get('debug_title','🔍 调试：读取到的列名')):
                st.write(all_debug_cols)
        return
    _nm = {'plg': 'PLG', 'campaign': 'PLP Campaign', 'listing': 'PLP Listing', 'query': 'Search Query'}
    found = [_nm[k] for k, v in D.items() if v is not None]
    missing = [_nm[k] for k, v in D.items() if v is None]
    msg = f'✅ {PT.get("detected","已识别")}：{" · ".join(found)}'
    if missing: msg += f'　　⚪ {PT.get("missing","缺少")}：{" · ".join(missing)}'
    st.success(msg)
    t1, t2, t3, t4, t5 = st.tabs(['📈 Overview', '📦 PLG', '🎯 PLP', '🔍 Search Terms', PT.get('tab_actions','✅ 行动清单')])
    with t1: _psam_overview(D, PT)
    with t2: _psam_plg(D, PT)
    with t3: _psam_plp(D, PT)
    with t4: _psam_keywords(D, PT)
    with t5: _psam_actions(D, PT)


# ── Streamlit UI ──────────────────────────────────────────────────────────────

LANG_OPTIONS = {'🇨🇳 中文': 'zh', '🇺🇸 English': 'en', '🇮🇳 हिंदी': 'hi', '🇯🇵 日本語': 'ja', '🇰🇷 한국어': 'ko'}

TRANSLATIONS = {
    'zh': {
        # Page
        'page_title': 'eBay 广告策略看板',
        'title': 'eBay 广告策略看板',
        'subtitle': '输入卖家账号，分析店铺并生成专属广告策略建议',
        'input_placeholder': '输入 eBay 卖家账号，例如 XXXX',
        'analyze_btn': '开始分析',
        'spinner_analyze': '正在分析 {sid} 的店铺...',
        'error_no_data': '未能获取店铺数据，请检查账号是否正确。',
        # Overview panel
        'store_overview': '店铺概况',
        'asp_label': 'ASP 中位',
        'listing_count': '总 Listing 数',
        'vertical_score': '垂直度',
        'main_category': '**主要品类**：',
        'quadrant_label': '**所在象限**：',
        'data_source': '数据来源：',
        'rec_combo': '推荐广告组合',
        'ds_sold_current': '已售出 + 当前在售',
        'ds_no_data': '无数据',
        # KW section
        'kw_section': 'PLP 广告关键词推荐',
        'kw_caption': '四源优先级排序（标题 > eBay > Amazon > Walmart），按相关性从高到低推荐',
        'spinner_kw': '正在抓取关键词数据...',
        'col_keyword': '关键词',
        'col_category': '分类',
        'col_match': '匹配方式',
        'col_source': '验证来源',
        'col_count': '验证数',
        'col_note': '推荐原因',
        # KW cell values
        'cat_brand': '品牌词',
        'cat_competitor': '竞品词',
        'cat_spec': '规格词',
        'cat_scenario': '场景词',
        'cat_core': '产品核心词',
        'cat_synonym': '同义词',
        'source_own': '自有品牌',
        'source_ebay_title': 'eBay标题',
        'reason_brand': '防御自有品牌，避免被竞品截流',
        'reason_comp_exact': '竞品品牌词Exact，精准截流，避免浪费在无关变体',
        'reason_comp_phrase': '竞品词Phrase，覆盖买家加词搜索（如"品牌+type"）',
        'reason_spec_exact': '含具体规格参数，买家意图极明确，Exact控制精准度',
        'reason_branded_long': '4词以上具体产品词，搜索量小但转化高，Exact避免浪费',
        'reason_has_spec': '含规格Phrase保持词序，过滤无关流量',
        'reason_scenario': '场景词Phrase，精准匹配使用意图',
        'reason_broad': '短泛词，ASP ${asp} 或小众品类需Broad补充曝光，配否定词',
        'reason_default': '默认Phrase，平衡覆盖与精准，适合弱运营卖家',
        'reason_synonym': '同义词扩展，覆盖买家使用不同词汇搜索同类产品的场景',
        # PLG section
        'plg_section': 'PLG 广告组设置',
        'plg_caption': '按价格区间分组 — 低单价高费率、高单价低费率，保证各区间绝对出价有竞争力',
        'plg_no_data': '价格数据不足，无法自动生成广告组建议',
        'plg_col_name': '广告组名称',
        'plg_col_range': '价格区间',
        'plg_col_rate': '出价费率',
        'plg_col_bid': '预计平均绝对出价',
        'plg_col_listing': 'Listing数量',
        'plg_col_note': '备注',
        'plg_note_high': '高费率补低单价竞争力',
        'plg_note_ok': '绝对出价已足够竞争',
        'plg_note_plp': '低费率节省预算，配合 PLP 关键词广告投放',
        # KW section — quadrant-based gating
        'kw_no_kw_msg': '该卖家属于低单价铺货类型，CPC 成本易侵蚀利润。\n\n**推荐策略：** 优先开启 **PLS（Promoted Listings Standard）** 测爆款，再通过 **Smart Targeting** 自动匹配买家意图，无需手动关键词。',
        'kw_highval_note': '⚠️ 铺货卖家建议仅对高单价商品（≥ $${asp}）开启 PLP 关键词投放，其余商品走 Smart Targeting。',
        'kw_copy_expander': '📋 点击展开 — 一键复制关键词',
        # Chart
        'chart_title': 'eBay 广告策略象限图',
        'axis_asp_high': 'ASP 高 (>$100)',
        'axis_asp_low': 'ASP 低 (≤$100)',
        'axis_scatter': '铺货',
        'axis_vertical': '垂直',
        'quadrant_labels': {'右上': '高ASP + 垂直', '左上': '高ASP + 铺货', '右下': '低ASP + 垂直', '左下': '低ASP + 铺货'},
        'quadrant_reasons': {
            '右上': '高利润支撑CPC，垂直品类关键词集中；手动词精准控ROAS，自动词补长尾，OA引外站高价流量',
            '左上': 'SKU多品类杂，手动关键词维护成本极高；PLG全覆盖+Smart Targeting托管高价品，OA整店推广',
            '右下': '低单价CPC风险高；先用PLG测爆款，有出单记录后对爆款单独开手动词，Smart Targeting补量',
            '左下': 'CPC几乎无利润空间；PLG按出单付费控风险，OA整店维度推广补充站外曝光',
        },
        # Report analysis section
        'report_title': '📊 广告报告分析',
        'report_caption': '上传 eBay 广告报告 CSV（Search Query / Keyword / Listing），自动识别类型并高亮关键数据',
        'report_upload_label': '拖拽或选择 CSV 文件',
        'report_error_type': '无法识别报告类型，请确认是 Search Query / Keyword / Listing 报告',
        'report_metric_impr': '曝光',
        'report_metric_clicks': '点击',
        'report_metric_sold': '出单',
        'report_metric_spend': '花费',
        'report_metric_sales': '销售额',
        'report_col_word_type': '词类型',
        'report_col_suggest': '建议',
        'report_tab_impr': '📈 曝光最高',
        'report_tab_click': '🖱️ 点击最多',
        'report_tab_conv': '✅ 转化最好',
        'report_tab_spend': '💸 花费最多',
        'report_action_boost': '🟢 加大出价',
        'report_action_pause': '🔴 建议暂停',
        'report_action_check': '🟡 检查详情页',
        'report_action_raise': '🔵 提升出价',
        'report_action_watch': '⚪ 继续观察',
        'report_type_brand': '品牌词',
        'report_type_spec': '规格词',
        'report_type_scenario': '场景词',
        'report_type_core': '核心词',
        'report_type_category': '品类核心词',
        'report_insight_top_n': '**前 {n} 个词** 贡献了 80% 的总曝光',
        'report_insight_waste': '**{n} 个词** 有花费但 0 出单，建议暂停或降出价',
        'report_insight_top_type': '曝光主要来自「**{t}**」',
        # Budget allocation & checklist
        'alloc_title': '广告投入占比建议',
        'alloc_footnote': '* PLP手动：精准控ROAS，适合高单价高利润 &nbsp;·&nbsp; PLP自动：Smart Targeting免维词，运营省力 &nbsp;·&nbsp; PLG：按出单付费（CPS），零日预算压力 &nbsp;·&nbsp; OA：引入谷歌/Meta站外流量，已向全体卖家开放',
        'checklist_title': '📋 落地行动清单 — 第一个月怎么做',
        'stage_section_title': '广告阶段选择',
        'stage_caption': '根据你目前的运营情况，选择所处阶段，查看对应的广告策略建议',
        'stage1_name': '🚫 完全不做广告', 'stage1_desc': '观望期，暂不投入广告预算',
        'stage2_name': '📦 只做 PLG',    'stage2_desc': '按出单付费（CPS），零风险测市场',
        'stage3_name': '🚀 PLG + PLP',   'stage3_desc': '组合投放，主动获取关键词流量',
        'stage_wip': '方案内容建设中，敬请期待。',
        'name_map': {},
    },
    'en': {
        # Page
        'page_title': 'eBay Ads Strategy Dashboard',
        'title': 'eBay Ads Strategy Dashboard',
        'subtitle': 'Enter a seller ID to analyze the store and generate personalized ad strategy recommendations',
        'input_placeholder': 'Enter eBay seller ID, e.g. XXXX',
        'analyze_btn': 'Analyze',
        'spinner_analyze': 'Analyzing store: {sid}...',
        'error_no_data': 'Could not fetch store data. Please check if the seller ID is correct.',
        # Overview panel
        'store_overview': 'Store Overview',
        'asp_label': 'Median ASP',
        'listing_count': 'Total Listings',
        'vertical_score': 'Vertical Score',
        'main_category': '**Category**: ',
        'quadrant_label': '**Quadrant**: ',
        'data_source': 'Data source: ',
        'rec_combo': 'Recommended Ad Mix',
        'ds_sold_current': 'Sold + Active Listings',
        'ds_no_data': 'No Data',
        # KW section
        'kw_section': 'PLP Keyword Recommendations',
        'kw_caption': '4-source priority ranking (Titles > eBay > Amazon > Walmart), ordered by relevance',
        'spinner_kw': 'Fetching keyword data...',
        'col_keyword': 'Keyword',
        'col_category': 'Category',
        'col_match': 'Match Type',
        'col_source': 'Validated By',
        'col_count': 'Sources',
        'col_note': 'Notes',
        # KW cell values
        'cat_brand': 'Brand',
        'cat_competitor': 'Competitor',
        'cat_spec': 'Spec',
        'cat_scenario': 'Scenario',
        'cat_core': 'Core Product',
        'cat_synonym': 'Synonym',
        'source_own': 'Own Brand',
        'source_ebay_title': 'eBay Titles',
        'reason_brand': 'Defend own brand — prevent competitors from intercepting traffic',
        'reason_comp_exact': 'Competitor brand Exact — precise interception, no wasted spend on variants',
        'reason_comp_phrase': 'Competitor Phrase — covers buyer searches like "brand + type"',
        'reason_spec_exact': 'Specific spec/model — very clear buyer intent, Exact maximises precision',
        'reason_branded_long': '4+ word specific product term — low volume but high conversion, Exact avoids waste',
        'reason_has_spec': 'Contains spec — Phrase preserves word order and filters irrelevant traffic',
        'reason_scenario': 'Use-case term — Phrase matches buyer intent precisely',
        'reason_broad': 'Short generic term — ASP ${asp} or niche category needs Broad for reach; add negatives',
        'reason_default': 'Default Phrase — balances reach and precision for lean operations',
        'reason_synonym': 'Synonym expansion — captures buyers who search with different words for the same product',
        # PLG section
        'plg_section': 'PLG Ad Group Settings',
        'plg_caption': 'Grouped by price range — lower ASP = higher rate, higher ASP = lower rate',
        'plg_no_data': 'Not enough price data to generate ad group recommendations',
        'plg_col_name': 'Ad Group Name',
        'plg_col_range': 'Price Range',
        'plg_col_rate': 'Ad Rate',
        'plg_col_bid': 'Est. Avg Absolute Bid',
        'plg_col_listing': 'Listing Count',
        'plg_col_note': 'Notes',
        'plg_note_high': 'Higher rate compensates for low unit price',
        'plg_note_ok': 'Absolute bid already competitive',
        'plg_note_plp': 'Low rate saves budget — pair with PLP keyword ads',
        # KW section — quadrant-based gating
        'kw_no_kw_msg': 'This seller is a low-ASP broad catalog type — CPC costs can easily erode margins.\n\n**Recommended Strategy:** Start with **PLG (Promoted Listings General)** to find winners, then use **Smart Targeting** to automatically match buyer intent — no manual keywords needed.',
        'kw_highval_note': '⚠️ For broad catalog sellers, only run PLP keyword ads on high-value items (≥ $${asp}). Use Smart Targeting for everything else.',
        'kw_copy_expander': '📋 Click to expand — copy all keywords',
        # Chart (ASCII only — matplotlib cannot render Devanagari or CJK without extra fonts)
        'chart_title': 'eBay Ads Strategy Quadrant',
        'axis_asp_high': 'High ASP (>$100)',
        'axis_asp_low': 'Low ASP (≤$100)',
        'axis_scatter': 'Broad',
        'axis_vertical': 'Vertical',
        'quadrant_labels': {
            '右上': 'High ASP + Vertical', '左上': 'High ASP + Broad',
            '右下': 'Low ASP + Vertical', '左下': 'Low ASP + Broad',
        },
        'quadrant_reasons': {
            '右上': 'High margin supports CPC bids; concentrated vertical keywords make precise targeting worthwhile',
            '左上': 'Too many SKUs for manual management; algorithm automation + OA for offsite traffic',
            '右下': 'CPC risk is high; build sales history with PLS first, add Smart Targeting for model/category terms',
            '左下': 'CPC hurts margin; broad catalog is hard to target precisely — use PLS to find winners',
        },
        # Report analysis section
        'report_title': '📊 Ad Report Analysis',
        'report_caption': 'Upload eBay ad report CSV (Search Query / Keyword / Listing) — auto-detects type and highlights key data',
        'report_upload_label': 'Drag or select a CSV file',
        'report_error_type': 'Unable to identify report type. Please confirm it is a Search Query / Keyword / Listing report.',
        'report_metric_impr': 'Impressions',
        'report_metric_clicks': 'Clicks',
        'report_metric_sold': 'Orders',
        'report_metric_spend': 'Spend',
        'report_metric_sales': 'Sales',
        'report_col_word_type': 'Word Type',
        'report_col_suggest': 'Suggestion',
        'report_tab_impr': '📈 Top Impressions',
        'report_tab_click': '🖱️ Top Clicks',
        'report_tab_conv': '✅ Top Conversions',
        'report_tab_spend': '💸 Top Spend',
        'report_action_boost': '🟢 Increase Bid',
        'report_action_pause': '🔴 Pause',
        'report_action_check': '🟡 Check Listing',
        'report_action_raise': '🔵 Raise Bid',
        'report_action_watch': '⚪ Monitor',
        'report_type_brand': 'Brand',
        'report_type_spec': 'Spec',
        'report_type_scenario': 'Use Case',
        'report_type_core': 'Core Product',
        'report_type_category': 'Category',
        'report_insight_top_n': '**Top {n} term(s)** account for 80% of total impressions',
        'report_insight_waste': '**{n} term(s)** have spend but 0 sales — consider pausing or lowering bids',
        'report_insight_top_type': 'Most impressions from 「**{t}**」',
        # Budget allocation & checklist
        'alloc_title': 'Budget Allocation Guide',
        'alloc_footnote': '* PLP Manual: precise ROAS control, best for high-ASP high-margin &nbsp;·&nbsp; PLP Auto: Smart Targeting, no keyword maintenance &nbsp;·&nbsp; PLG: pay-per-sale (CPS), zero daily budget risk &nbsp;·&nbsp; OA: Google/Meta offsite traffic, open to all sellers',
        'checklist_title': '📋 Action Checklist — First Month',
        'stage_section_title': 'Ad Stage Selection',
        'stage_caption': 'Select your current stage to view the recommended ad strategy',
        'stage1_name': '🚫 No Ads',     'stage1_desc': 'Wait and see — no ad spend yet',
        'stage2_name': '📦 PLG Only',   'stage2_desc': 'Pay-per-sale (CPS), zero-risk market test',
        'stage3_name': '🚀 PLG + PLP',  'stage3_desc': 'Combined campaigns, actively capture keyword traffic',
        'stage_wip': 'Content coming soon.',
        'name_map': {'PLP手动': 'PLP Manual', 'PLP自动': 'PLP Auto'},
        'alloc_descs': {
            '右上': {
                'PLG':    'Core traffic base — high ASP needs only 2-3% rate, already competitive; CPS covers all SKUs',
                'PLP手动': 'High ASP margin supports CPC; precise keywords for direct ROAS control, capture high-intent buyers',
                'PLP自动': 'Smart Targeting fills long-tail gaps manual keywords miss — zero keyword maintenance',
                'OA':     'High unit price justifies offsite — Google/Meta reaches buyers already comparing prices',
            },
            '左上': {
                'PLG':    'Core traffic base — high ASP, low rate (2-3%) is competitive; CPS covers the full multi-category catalog',
                'PLP自动': 'High-value SKU focus — Smart Targeting auto-locks high-intent traffic, no manual keyword work',
                'OA':     'Whole-store offsite promotion — high ASP justifies Google/Meta; strong new-buyer acquisition ROI',
            },
            '右下': {
                'PLG':    'Core traffic base — thin CPC margin at low ASP; CPS pay-per-sale is zero-risk to find winners',
                'PLP手动': 'Manual keywords only after a winner is confirmed — sales data before committing CPC spend',
                'PLP自动': 'Smart Targeting for vertical long-tail — ideal when ad management time is limited',
            },
            '左下': {
                'PLG':    'Core traffic base — low ASP + broad catalog leaves almost no CPC room; CPS is the only sustainable option',
                'OA':     'Whole-store offsite exposure — Google/Meta offsets fierce on-site competition and low impressions',
            },
        },
        'checklist_steps': {
            '右上': [
                ('Launch PLG at 2-3% rate', 'High ASP + low rate = competitive absolute bid; CPS covers all SKUs with zero daily spend risk'),
                ('Launch PLP Manual Ad Group simultaneously', 'High margin supports CPC; pick 10-15 core keywords and activate immediately — no validation wait needed'),
                ('Enable PLP Auto (Smart Targeting)', 'Fills long-tail searches manual keywords miss; system automatically matches buyer intent'),
                ('Optimise keywords after 2 weeks', 'Pause terms with ROAS < 4x; increase bids on terms with ROAS > 10x'),
                ('Launch OA offsite', 'High-ASP categories benefit from Google/Meta traffic; strong new-buyer acquisition at store or item level'),
            ],
            '左上': [
                ('Launch PLG at 2-3% rate', 'High ASP + low rate is competitive; broad catalog makes CPS the safest full-store coverage'),
                ('Select high-value SKUs for Smart Targeting', 'Too many SKUs for manual keywords; let the algorithm capture high-intent traffic on premium items'),
                ('Observe 2 weeks to find top-converting categories', 'Identify which categories/items actually convert before committing more budget'),
                ('Add 1-2 manual keyword groups for top categories', 'Avoid large-scale keyword management; only add precise manual groups for verified high-value categories'),
                ('Launch OA whole-store campaign', 'Mixed catalog is hard to target at item level; OA at store level lifts overall Google/Meta visibility'),
            ],
            '右下': [
                ('Start PLG at 5-8% rate', 'Low ASP needs a higher rate to keep absolute bid competitive; CPS zero-risk to probe which listings sell'),
                ('Wait 2-3 weeks for stable winners (≥3 sales)', 'No rush to open CPC — sales data tells you which items are worth advertising spend'),
                ('Open PLP Manual for winners', 'Only bid on verified winners; pick 5-8 core keywords, target ROAS ≥ 5x'),
                ('Enable PLP Auto for long-tail', 'Add Smart Targeting once manual terms are stable — avoids splitting budget during validation'),
                ('Monitor ROAS continuously — pause if unprofitable', 'Low ASP leaves very little room for error; ROAS below 5x → pause and review immediately'),
            ],
            '左下': [
                ('PLG only, at 5-8% rate', 'Low ASP + broad catalog leaves almost no CPC margin; CPS pay-per-sale is the only sustainable ad model'),
                ('Do not open PLP Manual ads', 'CPC risk is extremely high at low unit price — only if backed by per-item ROAS history'),
                ('Wait 3-4 weeks to find top-selling listings', 'Use PLG data to identify SKUs with real conversion potential before investing further'),
                ('Raise PLG rate for top sellers', 'Build a separate ad group for best-converting listings; slightly higher rate captures more impressions'),
                ('Launch OA whole-store for offsite traffic', 'Store-level Google/Meta promotion offsets heavy on-site competition and low organic impressions'),
            ],
        },
    },
    'hi': {
        # Page
        'page_title': 'eBay विज्ञापन रणनीति डैशबोर्ड',
        'title': 'eBay विज्ञापन रणनीति डैशबोर्ड',
        'subtitle': 'विक्रेता ID दर्ज करें — स्टोर विश्लेषण और विशेष विज्ञापन रणनीति सुझाव प्राप्त करें',
        'input_placeholder': 'eBay विक्रेता ID दर्ज करें, जैसे XXXX',
        'analyze_btn': 'विश्लेषण करें',
        'spinner_analyze': '{sid} का स्टोर विश्लेषण हो रहा है...',
        'error_no_data': 'स्टोर डेटा प्राप्त नहीं हो सका। कृपया विक्रेता ID जांचें।',
        # Overview panel
        'store_overview': 'स्टोर सारांश',
        'asp_label': 'औसत ASP',
        'listing_count': 'कुल लिस्टिंग',
        'vertical_score': 'वर्टिकल स्कोर',
        'main_category': '**मुख्य श्रेणी**: ',
        'quadrant_label': '**चतुर्थांश**: ',
        'data_source': 'डेटा स्रोत: ',
        'rec_combo': 'अनुशंसित विज्ञापन संयोजन',
        'ds_sold_current': 'बिके + सक्रिय लिस्टिंग',
        'ds_no_data': 'डेटा नहीं',
        # KW section
        'kw_section': 'PLP कीवर्ड सुझाव',
        'kw_caption': '4-स्रोत प्राथमिकता (शीर्षक > eBay > Amazon > Walmart), प्रासंगिकता के अनुसार क्रमबद्ध',
        'spinner_kw': 'कीवर्ड डेटा प्राप्त हो रहा है...',
        'col_keyword': 'कीवर्ड',
        'col_category': 'श्रेणी',
        'col_match': 'मिलान प्रकार',
        'col_source': 'सत्यापन स्रोत',
        'col_count': 'स्रोत संख्या',
        'col_note': 'टिप्पणी',
        # KW cell values
        'cat_brand': 'ब्रांड',
        'cat_competitor': 'प्रतिस्पर्धी',
        'cat_spec': 'विनिर्देश',
        'cat_scenario': 'परिदृश्य',
        'cat_core': 'मुख्य उत्पाद',
        'cat_synonym': 'पर्यायवाची',
        'source_own': 'स्वयं का ब्रांड',
        'source_ebay_title': 'eBay शीर्षक',
        'reason_brand': 'अपने ब्रांड की रक्षा करें — प्रतिस्पर्धियों को ट्रैफ़िक छीनने से रोकें',
        'reason_comp_exact': 'प्रतिस्पर्धी Exact — सटीक अवरोधन, बर्बादी नहीं',
        'reason_comp_phrase': 'प्रतिस्पर्धी Phrase — "ब्रांड + प्रकार" जैसी खोजों को कवर करता है',
        'reason_spec_exact': 'विशिष्ट विनिर्देश — स्पष्ट खरीदार इरादा, Exact सटीकता बढ़ाता है',
        'reason_branded_long': '4+ शब्द उत्पाद — कम खोज लेकिन उच्च रूपांतरण, Exact बर्बादी कम करता है',
        'reason_has_spec': 'विनिर्देश युक्त — Phrase शब्द क्रम बनाए रखता है',
        'reason_scenario': 'उपयोग परिदृश्य — Phrase खरीदार इरादे से मेल खाता है',
        'reason_broad': 'छोटा सामान्य शब्द — ASP ${asp} या niche श्रेणी के लिए Broad; नकारात्मक शब्द जोड़ें',
        'reason_default': 'डिफ़ॉल्ट Phrase — कवरेज और सटीकता का संतुलन',
        'reason_synonym': 'पर्यायवाची विस्तार — अलग शब्दों से खोजने वाले खरीदारों को कवर करता है',
        # PLG section
        'plg_section': 'PLG विज्ञापन समूह सेटिंग',
        'plg_caption': 'मूल्य सीमा के अनुसार समूहीकृत — कम ASP = अधिक दर, अधिक ASP = कम दर',
        'plg_no_data': 'पर्याप्त मूल्य डेटा नहीं — विज्ञापन समूह सुझाव उत्पन्न नहीं हो सके',
        'plg_col_name': 'विज्ञापन समूह',
        'plg_col_range': 'मूल्य सीमा',
        'plg_col_rate': 'विज्ञापन दर',
        'plg_col_bid': 'अनुमानित बोली',
        'plg_col_listing': 'लिस्टिंग संख्या',
        'plg_col_note': 'टिप्पणी',
        'plg_note_high': 'उच्च दर कम मूल्य की भरपाई करती है',
        'plg_note_ok': 'बोली पहले से प्रतिस्पर्धी है',
        'plg_note_plp': 'कम दर बजट बचाती है — PLP कीवर्ड विज्ञापन के साथ उपयोग करें',
        # KW section — quadrant-based gating
        'kw_no_kw_msg': 'यह विक्रेता कम ASP वाला broad catalog प्रकार है — CPC लागत मुनाफे को नुकसान पहुंचा सकती है।\n\n**अनुशंसित रणनीति:** पहले **PLG** से विजेता लिस्टिंग खोजें, फिर **Smart Targeting** से खरीदार इरादे से स्वचालित मिलान करें — मैनुअल कीवर्ड की जरूरत नहीं।',
        'kw_highval_note': '⚠️ Broad catalog विक्रेताओं के लिए केवल उच्च मूल्य उत्पादों (≥ $${asp}) पर PLP कीवर्ड विज्ञापन चलाएं। बाकी के लिए Smart Targeting उपयोग करें।',
        'kw_copy_expander': '📋 क्लिक करके खोलें — सभी कीवर्ड कॉपी करें',
        # Chart — use ASCII/English to avoid font rendering issues in matplotlib
        'chart_title': 'eBay Ads Strategy Quadrant',
        'axis_asp_high': 'High ASP (>$100)',
        'axis_asp_low': 'Low ASP (≤$100)',
        'axis_scatter': 'Broad',
        'axis_vertical': 'Vertical',
        'quadrant_labels': {
            '右上': 'High ASP + Vertical', '左上': 'High ASP + Broad',
            '右下': 'Low ASP + Vertical', '左下': 'Low ASP + Broad',
        },
        'quadrant_reasons': {
            '右上': 'उच्च मार्जिन CPC बोली का समर्थन करता है; वर्टिकल कीवर्ड केंद्रित हैं',
            '左上': 'बहुत अधिक SKU — एल्गोरिदम स्वचालन + OA बेहतर',
            '右下': 'CPC जोखिम अधिक; पहले PLS से बिक्री बनाएं, फिर Smart Targeting',
            '左下': 'CPC मार्जिन को नुकसान पहुंचाता है; PLS से विजेता खोजें',
        },
        # Report analysis section
        'report_title': '📊 विज्ञापन रिपोर्ट विश्लेषण',
        'report_caption': 'eBay विज्ञापन रिपोर्ट CSV अपलोड करें (Search Query / Keyword / Listing) — प्रकार स्वत: पहचाने और प्रमुख डेटा हाइलाइट करें',
        'report_upload_label': 'CSV फ़ाइल खींचें या चुनें',
        'report_error_type': 'रिपोर्ट प्रकार पहचानने में विफल। कृपया पुष्टि करें कि यह Search Query / Keyword / Listing रिपोर्ट है।',
        'report_metric_impr': 'इंप्रेशन',
        'report_metric_clicks': 'क्लिक',
        'report_metric_sold': 'ऑर्डर',
        'report_metric_spend': 'खर्च',
        'report_metric_sales': 'बिक्री',
        'report_col_word_type': 'शब्द प्रकार',
        'report_col_suggest': 'सुझाव',
        'report_tab_impr': '📈 सर्वाधिक इंप्रेशन',
        'report_tab_click': '🖱️ सर्वाधिक क्लिक',
        'report_tab_conv': '✅ सर्वाधिक रूपांतरण',
        'report_tab_spend': '💸 सर्वाधिक खर्च',
        'report_action_boost': '🟢 बोली बढ़ाएं',
        'report_action_pause': '🔴 रोकें',
        'report_action_check': '🟡 लिस्टिंग जांचें',
        'report_action_raise': '🔵 बोली उठाएं',
        'report_action_watch': '⚪ नजर रखें',
        'report_type_brand': 'ब्रांड',
        'report_type_spec': 'विनिर्देश',
        'report_type_scenario': 'उपयोग परिदृश्य',
        'report_type_core': 'मुख्य उत्पाद',
        'report_type_category': 'श्रेणी',
        'report_insight_top_n': '**शीर्ष {n} शब्द** कुल इंप्रेशन का 80% योगदान देते हैं',
        'report_insight_waste': '**{n} शब्द** में खर्च है लेकिन 0 बिक्री — रोकने या बोली घटाने पर विचार करें',
        'report_insight_top_type': 'इंप्रेशन मुख्यतः 「**{t}**」 से',
        # Budget allocation & checklist
        'alloc_title': 'विज्ञापन बजट आवंटन सुझाव',
        'alloc_footnote': '* PLP मैनुअल: ROAS नियंत्रण, उच्च ASP के लिए &nbsp;·&nbsp; PLP ऑटो: Smart Targeting, कोई कीवर्ड रखरखाव नहीं &nbsp;·&nbsp; PLG: प्रति बिक्री भुगतान (CPS) &nbsp;·&nbsp; OA: Google/Meta ऑफसाइट ट्रैफ़िक, सभी विक्रेताओं के लिए',
        'checklist_title': '📋 कार्य चेकलिस्ट — पहला महीना',
        'stage_section_title': 'विज्ञापन चरण चयन',
        'stage_caption': 'अपनी वर्तमान स्थिति के अनुसार चरण चुनें और अनुशंसित रणनीति देखें',
        'stage1_name': '🚫 कोई विज्ञापन नहीं', 'stage1_desc': 'प्रतीक्षा करें — अभी कोई विज्ञापन खर्च नहीं',
        'stage2_name': '📦 केवल PLG',           'stage2_desc': 'प्रति बिक्री भुगतान (CPS), जोखिम-मुक्त परीक्षण',
        'stage3_name': '🚀 PLG + PLP',           'stage3_desc': 'संयुक्त अभियान, कीवर्ड ट्रैफ़िक सक्रिय रूप से प्राप्त करें',
        'stage_wip': 'सामग्री जल्द आएगी।',
        'name_map': {'PLP手动': 'PLP मैनुअल', 'PLP自动': 'PLP ऑटो'},
        'alloc_descs': {
            '右上': {
                'PLG':    'मुख्य ट्रैफ़िक आधार — उच्च ASP पर 2-3% दर पर्याप्त, CPS पूर्ण SKU कवरेज',
                'PLP手动': 'उच्च ASP CPC का समर्थन करता है; सटीक ROAS नियंत्रण, उच्च इरादे वाले खरीदार',
                'PLP自动': 'Smart Targeting लंबी-पूंछ खोज भरता है — कोई कीवर्ड रखरखाव नहीं',
                'OA':     'उच्च ASP ऑफसाइट को उचित ठहराता है — Google/Meta से तुलना कर रहे खरीदार',
            },
            '左上': {
                'PLG':    'मुख्य ट्रैफ़िक आधार — उच्च ASP, कम दर (2-3%) प्रतिस्पर्धी; CPS बहु-श्रेणी कवरेज',
                'PLP自动': 'उच्च-मूल्य SKU फोकस — Smart Targeting स्वतः उच्च इरादे ट्रैफ़िक लॉक करता है',
                'OA':     'पूर्ण-स्टोर ऑफसाइट — उच्च ASP Google/Meta को उचित ठहराता है, नए खरीदार',
            },
            '右下': {
                'PLG':    'मुख्य ट्रैफ़िक आधार — कम ASP पर CPC जोखिम; CPS प्रति बिक्री शून्य जोखिम',
                'PLP手动': 'केवल विजेता पुष्टि के बाद मैनुअल कीवर्ड — बिक्री डेटा के बाद CPC',
                'PLP自动': 'वर्टिकल लंबी-पूंछ के लिए Smart Targeting — सीमित समय वाले विक्रेताओं के लिए',
            },
            '左下': {
                'PLG':    'मुख्य ट्रैफ़िक आधार — कम ASP + व्यापक कैटलॉग में CPC की कोई गुंजाइश नहीं; CPS एकमात्र विकल्प',
                'OA':     'पूर्ण-स्टोर ऑफसाइट — Google/Meta ऑन-साइट प्रतिस्पर्धा की भरपाई करता है',
            },
        },
        'checklist_steps': {
            '右上': [
                ('PLG 2-3% दर पर शुरू करें', 'उच्च ASP + कम दर = प्रतिस्पर्धी बोली; CPS सभी SKU बिना दैनिक खर्च जोखिम के कवर करता है'),
                ('PLP मैनुअल विज्ञापन समूह एक साथ शुरू करें', 'उच्च मार्जिन CPC का समर्थन करता है; नीचे से 10-15 मुख्य कीवर्ड चुनें और तुरंत लॉन्च करें'),
                ('PLP ऑटो (Smart Targeting) सक्षम करें', 'मैनुअल कीवर्ड से छूटी लंबी-पूंछ खोजें भरता है; सिस्टम खरीदार इरादे से मिलाता है'),
                ('2 सप्ताह बाद कीवर्ड अनुकूलित करें', 'ROAS < 4x वाले शब्द रोकें; ROAS > 10x वाले की बोली बढ़ाएं'),
                ('OA ऑफसाइट लॉन्च करें', 'उच्च ASP श्रेणियां Google/Meta ट्रैफ़िक से लाभ उठाती हैं; स्टोर या आइटम स्तर पर'),
            ],
            '左上': [
                ('PLG 2-3% दर पर शुरू करें', 'उच्च ASP + कम दर प्रतिस्पर्धी; CPS पूर्ण बहु-श्रेणी कवरेज के लिए सुरक्षित'),
                ('उच्च-मूल्य SKU के लिए Smart Targeting', 'बहुत अधिक SKU — एल्गोरिदम को प्रीमियम आइटम पर उच्च-इरादे ट्रैफ़िक पकड़ने दें'),
                ('2 सप्ताह शीर्ष-रूपांतरण श्रेणियां खोजें', 'अधिक बजट लगाने से पहले पहचानें कि कौन सी श्रेणियां वास्तव में रूपांतरित होती हैं'),
                ('शीर्ष श्रेणियों के लिए 1-2 मैनुअल कीवर्ड समूह', 'केवल सत्यापित उच्च-मूल्य श्रेणियों के लिए मैनुअल समूह जोड़ें'),
                ('OA पूर्ण-स्टोर अभियान शुरू करें', 'मिश्रित कैटलॉग आइटम स्तर पर लक्षित करना कठिन; OA स्टोर स्तर पर Google/Meta दृश्यता बढ़ाता है'),
            ],
            '右下': [
                ('PLG 5-8% दर से शुरू करें', 'कम ASP को बोली प्रतिस्पर्धी रखने के लिए उच्च दर चाहिए; CPS विजेता खोजने के लिए शून्य जोखिम'),
                ('2-3 सप्ताह स्थिर विजेता खोजें (≥3 बिक्री)', 'CPC जल्दी नहीं खोलें — बिक्री डेटा बताता है कि कौन से आइटम विज्ञापन के लायक हैं'),
                ('विजेताओं के लिए PLP मैनुअल खोलें', 'केवल सत्यापित विजेताओं पर बोली; 5-8 मुख्य कीवर्ड, ROAS ≥ 5x का लक्ष्य'),
                ('लंबी-पूंछ के लिए PLP ऑटो सक्षम करें', 'मैनुअल शब्द स्थिर होने के बाद Smart Targeting जोड़ें — सत्यापन चरण में बजट विभाजन से बचें'),
                ('ROAS निरंतर मॉनिटर करें — अलाभकारी होने पर रोकें', 'कम ASP में बहुत कम गुंजाइश; ROAS 5x से नीचे जाए तो तुरंत रोकें और समीक्षा करें'),
            ],
            '左下': [
                ('केवल PLG, 5-8% दर पर', 'कम ASP + व्यापक कैटलॉग में CPC के लिए लगभग कोई मार्जिन नहीं; CPS एकमात्र टिकाऊ मॉडल'),
                ('PLP मैनुअल विज्ञापन न खोलें', 'कम ASP पर CPC जोखिम बहुत अधिक — प्रति-आइटम ROAS इतिहास के बिना नहीं'),
                ('3-4 सप्ताह शीर्ष-बिक्री लिस्टिंग खोजें', 'PLG डेटा से असली रूपांतरण क्षमता वाले SKU पहचानें'),
                ('शीर्ष विक्रेताओं के लिए PLG दर बढ़ाएं', 'बेस्ट-कन्वर्टिंग लिस्टिंग का अलग विज्ञापन समूह बनाएं, थोड़ी अधिक दर से अधिक इंप्रेशन'),
                ('ऑफसाइट ट्रैफ़िक के लिए OA पूर्ण-स्टोर', 'स्टोर-स्तर Google/Meta भारी ऑन-साइट प्रतिस्पर्धा की भरपाई करता है'),
            ],
        },
    },
}

st.set_page_config(page_title="eBay 广告策略看板", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
/* ── Desktop ── */
.block-container { padding: 2rem 3rem 3rem; }
h1, h2, h3 { color: #0064D2 !important; }
.stButton > button {
    background-color: #0064D2; color: white; border: none;
    border-radius: 24px; padding: 0.55rem 2rem; font-size: 1rem; font-weight: 600;
}
.stButton > button:hover { background-color: #0050a8; }
div[data-testid="metric-container"] {
    background: #f8f9fa; border-radius: 8px; padding: 1rem;
    border: 1px solid #e5e7eb;
}

/* ── Mobile ── */
@media (max-width: 768px) {
    .block-container { padding: 1rem 1rem 2rem !important; }
    h1 { font-size: 1.6rem !important; }
    h2 { font-size: 1.2rem !important; }
    h3 { font-size: 1rem !important; }
    /* 搜索框全宽 */
    .stTextInput input { font-size: 1rem !important; }
    .stButton > button { width: 100% !important; border-radius: 12px !important; }
    /* 指标卡片缩小内边距 */
    div[data-testid="metric-container"] { padding: 0.6rem !important; }
    div[data-testid="metric-container"] [data-testid="stMetricValue"] {
        font-size: 1.2rem !important;
    }
    /* 分割线间距 */
    hr { margin: 0.8rem 0 !important; }
}
</style>
""", unsafe_allow_html=True)

# ── Language selector (always top-right) ──
if 'lang_label' not in st.session_state:
    st.session_state.lang_label = '🇨🇳 中文'
if 'site_label' not in st.session_state:
    st.session_state.site_label = 'eBay US'

_, _site_col, _lang_col = st.columns([5, 1, 1])

with _site_col:
    st.session_state.site_label = st.selectbox(
        '🌍', list(EBAY_SITES.keys()),
        index=list(EBAY_SITES.keys()).index(st.session_state.site_label),
        label_visibility='collapsed',
    )

with _lang_col:
    st.session_state.lang_label = st.selectbox(
        '🌐', list(LANG_OPTIONS.keys()),
        index=list(LANG_OPTIONS.keys()).index(st.session_state.lang_label),
        label_visibility='collapsed',
    )

T = TRANSLATIONS[LANG_OPTIONS[st.session_state.lang_label]]

_has_results = bool(st.session_state.get('cached_sid'))

if not _has_results:
    # ── Google-style landing page ──
    st.markdown("<div style='height:8vh'></div>", unsafe_allow_html=True)
    _, _center, _ = st.columns([0.2, 3, 0.2])
    with _center:
        st.markdown(
            f"<h1 style='text-align:center;color:#0064D2;font-size:2.6rem;margin-bottom:4px;'>{T['title']}</h1>",
            unsafe_allow_html=True)
        st.markdown(
            f"<p style='text-align:center;color:#6b7280;margin-bottom:24px;'>{T['subtitle']}</p>",
            unsafe_allow_html=True)
        with st.form("search_form"):
            seller_id_input = st.text_input(
                "seller_id", placeholder=T['input_placeholder'], label_visibility='collapsed')
            analyze = st.form_submit_button(
                T['analyze_btn'], use_container_width=True)
else:
    # ── Compact top bar after search ──
    _t_col, _s_col = st.columns([2, 5])
    with _t_col:
        st.markdown(f"<h2 style='margin-bottom:0;'>{T['title']}</h2>", unsafe_allow_html=True)
    with _s_col:
        with st.form("search_form"):
            _in_c, _btn_c, _ = st.columns([4, 1, 1])
            with _in_c:
                seller_id_input = st.text_input(
                    "seller_id", placeholder=T['input_placeholder'], label_visibility='collapsed')
            with _btn_c:
                analyze = st.form_submit_button(T['analyze_btn'], use_container_width=True)

# New search or site change → fetch data and cache it; language change → use cache
_site_info = EBAY_SITES[st.session_state.site_label]

if analyze and seller_id_input.strip():
    new_sid = seller_id_input.strip()
    new_key = f"{new_sid}@{st.session_state.site_label}"
    if new_key != st.session_state.get('cached_key'):
        st.session_state['cached_sid'] = new_sid
        st.session_state['cached_key'] = new_key
        st.session_state.pop('cached_store', None)
        st.session_state.pop('cached_kw_candidates', None)

# Site changed without new search → clear store cache
if st.session_state.get('cached_sid'):
    _expected_key = f"{st.session_state['cached_sid']}@{st.session_state.site_label}"
    if _expected_key != st.session_state.get('cached_key'):
        st.session_state['cached_key'] = _expected_key
        st.session_state.pop('cached_store', None)
        st.session_state.pop('cached_kw_candidates', None)

# Nothing cached yet and no new search → show PSAM report analysis then stop
if 'cached_sid' not in st.session_state:
    st.markdown('---')
    _render_psam_section(key_suffix='main', lang=LANG_OPTIONS[st.session_state.lang_label])
    st.stop()

seller_id = st.session_state['cached_sid']

# Fetch & cache store (slow: HTTP requests)
if 'cached_store' not in st.session_state:
    with st.spinner(T['spinner_analyze'].format(sid=seller_id)):
        st.session_state['cached_store'] = scrape_store(
            seller_id,
            base_domain=_site_info['domain'],
            currency=_site_info['currency'],
        )

store = st.session_state['cached_store']

if store['listing_count'] == 0 and not store.get('total_listing_count'):
    st.error(T['error_no_data'])
    st.stop()

quadrant = get_quadrant(store['asp_median'], store['vertical_score'])
qinfo = QUADRANT_INFO[quadrant]

st.markdown("---")

# ── Store Overview ──
st.subheader(T['store_overview'])
_ov1, _ov2, _ov3 = st.columns(3)
_ov1.metric(T['asp_label'], f"{_site_info['currency']}{store['asp_median']:.0f}")
_total = store.get('total_listing_count', '')
_total_valid = _total if (_total and _total.strip('0+,') != '') else ''
_ov2.metric(T['listing_count'], _total_valid if _total_valid else store['listing_count'])
_ov3.metric(T['vertical_score'], f"{store['vertical_score']}/10")
st.markdown(f"{T['main_category']}{store['category']}")
_ds_raw = store['data_source']
_ds_map = {'已售出 + 当前在售': T['ds_sold_current'], '无数据': T['ds_no_data']}
st.caption(f"{T['data_source']}{_ds_map.get(_ds_raw, _ds_raw)}")

_img_urls = store.get('image_urls', [])
if _img_urls:
    _ic = st.columns(len(_img_urls))
    for _i, _url in enumerate(_img_urls):
        with _ic[_i]:
            st.image(_url, use_container_width=True)

st.markdown("---")

# ── Stage Selector ──
st.subheader(T.get('stage_section_title', '广告阶段选择'))
st.caption(T.get('stage_caption', '根据你目前的运营情况，选择所处阶段，查看对应的广告策略建议'))

_STAGES = [
    ('stage1', T.get('stage1_name', '🚫 完全不做广告'), T.get('stage1_desc', '观望期，暂不投入广告预算')),
    ('stage2', T.get('stage2_name', '📦 只做 PLG'),    T.get('stage2_desc', '按出单付费（CPS），零风险测市场')),
    ('stage3', T.get('stage3_name', '🚀 PLG + PLP'),   T.get('stage3_desc', '组合投放，主动获取关键词流量')),
]

if 'ad_stage' not in st.session_state:
    st.session_state['ad_stage'] = None

_stage_cols = st.columns(3)
for _si, (_skey, _sname, _sdesc) in enumerate(_STAGES):
    with _stage_cols[_si]:
        _is_sel = st.session_state.get('ad_stage') == _skey
        if st.button(
            _sname,
            key=f'stage_btn_{_skey}',
            use_container_width=True,
            type='primary' if _is_sel else 'secondary',
        ):
            st.session_state['ad_stage'] = _skey
            st.rerun()
        st.caption(_sdesc)

_STAGE_CONTENT_LANG = {
    'zh': {
        'stage1': {
            'goal': '投放目标：建立 PLG 广告覆盖，积累基础广告投放经验。',
            'points': [
                ('全量广告覆盖', '利用 PLG 按成交收费的特点，建议将所有符合广告投放条件的在线刊登纳入广告活动，充分拓展广告曝光及成交机会。'),
                ('广告成本测算', '根据可接受的单笔广告费用，测算合理的广告费率上限，为初始投放提供参考。'),
                ('初始费率设置', '固定费率能确保支出固定，动态费率会自动更新为每日推荐费率，无需更改即可保持竞争力。'),
                ('持续广告覆盖', '对于频繁上架新刊登的卖家，可使用基于规则的刊登选择功能，将符合规则的新增刊登自动纳入广告活动，减少日常广告维护工作。'),
                ('广告效果追踪', '定期查看广告曝光量、点击量、广告销售额及广告费用，积累投放数据，为后续费率优化提供依据。'),
            ],
        },
        'stage2': {
            'goal': '投放目标：优化现有 PLG 广告表现，通过 PLP 进一步拓展广告曝光及成交机会。',
            'points': [
                ('PLG 覆盖优化', '定期检查广告覆盖率，及时将尚未参与广告投放且符合条件的刊登纳入广告活动。'),
                ('PLG 费率优化', '结合历史广告表现及平台建议费率，对曝光不足但转化表现良好的刊登，可尝试适当提高费率；对广告成本偏高的刊登，可评估降低费率，并观察调整后的广告表现。'),
                ('PLP 广告选品', '优先选择历史转化表现良好、流量仍有拓展空间的刊登，以及有重点推广需求的刊登，开启 PLP Smart Targeting 广告活动。'),
                ('PLP 预算设置', '结合平台建议预算、投放刊登数量及可接受的测试成本，设置合理的日预算，避免过多刊登共用较低的预算。'),
                ('PLP 初始竞价设置', '投放初期建议暂不设置 Max CPC，定期关注实际 CPC、广告转化率及 ROAS，待积累充分的广告数据后，再评估设置 Max CPC。'),
            ],
        },
        'stage3': {
            'goal': '投放目标：优化广告组合及预算分配，探索整体广告投入产出效率的提升空间。',
            'points': [
                ('组合投放评估', '对比同一刊登在 PLG 与 PLP 中的广告表现，综合评估广告销售额、广告费用及 ROAS，关注组合投放下可能产生的广告费用叠加。'),
                ('广告策略取舍', '根据不同刊登的广告表现及推广目标，评估单独投放 PLG、单独投放 PLP 或继续组合投放的合理性，并持续观察调整后的广告表现及整体销售变化。'),
                ('PLG 费率优化', '结合历史广告表现及平台建议费率，实施差异化费率管理。对于已有较丰富投放经验的卖家，可尝试使用设置费率上限的动态费率。'),
                ('PLP 竞价优化', '对已设置 Max CPC 且流量不足的广告活动，可评估适当提高或取消竞价上限；对点击成本持续偏高且 ROAS 未达到预期的广告活动，可结合历史 CPC 及转化表现，评估设置或调整 Max CPC 的必要性。'),
                ('PLP 预算分配', '对 ROAS 达到预期且频繁耗尽预算的广告活动，可尝试逐步提高目标日预算；对积累充分数据后仍未达到预期的广告活动，可评估减少预算或暂停投放，将预算向表现较好的广告活动倾斜。'),
            ],
        },
    },
    'en': {
        'stage1': {
            'goal': 'Goal: Build PLG ad coverage and accumulate foundational advertising experience.',
            'points': [
                ('Full Listing Coverage', 'Leveraging PLG\'s pay-per-sale model, enroll all eligible active listings into an ad campaign to maximize impressions and sales opportunities.'),
                ('Ad Cost Estimation', 'Based on your acceptable cost per sale, calculate a reasonable ad rate cap as a reference for initial setup.'),
                ('Initial Rate Setting', 'A fixed rate ensures predictable spend; a dynamic rate auto-updates to the daily recommended rate, keeping you competitive without manual changes.'),
                ('Ongoing Ad Coverage', 'For sellers who frequently add new listings, use rule-based listing selection to automatically enroll qualifying new items, reducing daily ad maintenance.'),
                ('Performance Tracking', 'Regularly review impressions, clicks, ad sales, and ad fees to build a data foundation for future rate optimization.'),
            ],
        },
        'stage2': {
            'goal': 'Goal: Optimize existing PLG performance and expand ad reach through PLP.',
            'points': [
                ('PLG Coverage Review', 'Regularly check ad coverage and promptly enroll eligible listings not yet participating in advertising.'),
                ('PLG Rate Optimization', 'Based on historical performance and platform-suggested rates, consider raising the rate for low-impression but high-converting listings; evaluate lowering the rate for high-cost listings and monitor results.'),
                ('PLP Listing Selection', 'Prioritize listings with strong historical conversion, untapped traffic potential, or key promotional needs to launch PLP Smart Targeting campaigns.'),
                ('PLP Budget Setting', 'Set a reasonable daily budget based on platform recommendations, number of enrolled listings, and acceptable test spend — avoid spreading too many listings across a low budget.'),
                ('PLP Initial Bid Setting', 'Avoid setting a Max CPC initially. Regularly monitor actual CPC, conversion rate, and ROAS; evaluate setting a Max CPC only after sufficient data is accumulated.'),
            ],
        },
        'stage3': {
            'goal': 'Goal: Optimize the ad mix and budget allocation to improve overall return on ad spend.',
            'points': [
                ('Combined Performance Review', 'Compare the same listing\'s performance across PLG and PLP — evaluate ad sales, fees, and ROAS, and watch for potential ad fee overlap in combined placements.'),
                ('Strategy Trade-off', 'Based on each listing\'s performance and promotion goals, evaluate whether PLG-only, PLP-only, or combined placement makes the most sense; monitor overall sales changes after adjustment.'),
                ('PLG Rate Optimization', 'Apply differentiated rate management based on historical performance. Experienced sellers may consider dynamic rates with an upper rate cap.'),
                ('PLP Bid Optimization', 'For campaigns with a Max CPC set but insufficient traffic, consider raising or removing the bid cap; for high-CPC, below-target-ROAS campaigns, evaluate adjusting Max CPC based on historical data.'),
                ('PLP Budget Allocation', 'Gradually increase daily budget for campaigns meeting ROAS targets that frequently exhaust their budget; reduce or pause underperformers and redirect spend toward better-performing campaigns.'),
            ],
        },
    },
    'hi': {
        'stage1': {
            'goal': 'लक्ष्य: PLG विज्ञापन कवरेज स्थापित करें और बुनियादी विज्ञापन अनुभव अर्जित करें।',
            'points': [
                ('पूर्ण लिस्टिंग कवरेज', 'PLG के प्रति-बिक्री भुगतान मॉडल का लाभ उठाकर सभी पात्र लिस्टिंग को विज्ञापन अभियान में शामिल करें — अधिकतम इंप्रेशन और बिक्री के अवसर पाएं।'),
                ('विज्ञापन लागत आकलन', 'स्वीकार्य प्रति-बिक्री लागत के आधार पर उचित विज्ञापन दर सीमा की गणना करें।'),
                ('प्रारंभिक दर सेटिंग', 'निश्चित दर स्थिर खर्च सुनिश्चित करती है; गतिशील दर स्वतः दैनिक अनुशंसित दर पर अपडेट होती है — बिना बदलाव के प्रतिस्पर्धी बने रहें।'),
                ('निरंतर विज्ञापन कवरेज', 'बार-बार नई लिस्टिंग जोड़ने वाले विक्रेता नियम-आधारित स्वचालन का उपयोग करके योग्य लिस्टिंग को अभियान में स्वतः शामिल कर सकते हैं।'),
                ('प्रदर्शन ट्रैकिंग', 'इंप्रेशन, क्लिक, विज्ञापन बिक्री और विज्ञापन शुल्क नियमित रूप से जांचें और भविष्य की दर अनुकूलन के लिए डेटा संचित करें।'),
            ],
        },
        'stage2': {
            'goal': 'लक्ष्य: मौजूदा PLG प्रदर्शन को बेहतर बनाएं और PLP के ज़रिए विज्ञापन कवरेज बढ़ाएं।',
            'points': [
                ('PLG कवरेज समीक्षा', 'विज्ञापन कवरेज नियमित रूप से जांचें और सभी योग्य लिस्टिंग को समय पर अभियान में शामिल करें।'),
                ('PLG दर अनुकूलन', 'ऐतिहासिक प्रदर्शन के आधार पर कम इंप्रेशन वाली अच्छी लिस्टिंग की दर बढ़ाएं; उच्च लागत वाली लिस्टिंग की दर घटाएं और परिणाम देखें।'),
                ('PLP लिस्टिंग चयन', 'अच्छे रूपांतरण और विस्तार की गुंजाइश वाली लिस्टिंग के लिए PLP Smart Targeting अभियान शुरू करें।'),
                ('PLP बजट सेटिंग', 'लिस्टिंग संख्या और परीक्षण लागत के आधार पर उचित दैनिक बजट निर्धारित करें — कम बजट में बहुत अधिक लिस्टिंग न डालें।'),
                ('PLP प्रारंभिक बोली सेटिंग', 'शुरुआत में Max CPC न लगाएं; CPC, रूपांतरण दर और ROAS नियमित देखें — पर्याप्त डेटा के बाद ही Max CPC का मूल्यांकन करें।'),
            ],
        },
        'stage3': {
            'goal': 'लक्ष्य: विज्ञापन संयोजन और बजट आवंटन को अनुकूलित करें और समग्र ROAS सुधारें।',
            'points': [
                ('संयुक्त प्रदर्शन समीक्षा', 'PLG और PLP में एक ही लिस्टिंग का प्रदर्शन तुलना करें — बिक्री, शुल्क और ROAS का मूल्यांकन करें और लागत दोहराव पर ध्यान दें।'),
                ('रणनीति चयन', 'लिस्टिंग प्रदर्शन और प्रमोशन लक्ष्य के आधार पर PLG-मात्र, PLP-मात्र या संयुक्त निवेश की उचितता का मूल्यांकन करें।'),
                ('PLG दर अनुकूलन', 'ऐतिहासिक प्रदर्शन के आधार पर विभेदित दर प्रबंधन लागू करें; अनुभवी विक्रेता दर की ऊपरी सीमा के साथ गतिशील दर आजमाएं।'),
                ('PLP बोली अनुकूलन', 'कम ट्रैफिक वाले Max CPC अभियानों में बोली बढ़ाएं या हटाएं; लगातार उच्च CPC और कम ROAS वाले अभियानों में Max CPC समायोजित करें।'),
                ('PLP बजट आवंटन', 'अच्छे ROAS और बजट खत्म होने वाले अभियानों का बजट बढ़ाएं; अंडरपरफॉर्मिंग अभियान रोकें और बजट बेहतर की ओर मोड़ें।'),
            ],
        },
    },
}
_STAGE_CONTENT_LANG['ja'] = _STAGE_CONTENT_LANG['en']
_STAGE_CONTENT_LANG['ko'] = _STAGE_CONTENT_LANG['en']

_STAGE_COLORS = {'stage1': '#8898AA', 'stage2': '#635BFF', 'stage3': '#2DB97C'}

def _render_stage_content(stage_key: str, lang: str = 'zh'):
    sc_lang = _STAGE_CONTENT_LANG.get(lang, _STAGE_CONTENT_LANG['zh'])
    sc = sc_lang.get(stage_key, {})
    if not sc:
        return
    color = _STAGE_COLORS.get(stage_key, '#635BFF')
    bg = {'#8898AA': '#F4F6F8', '#635BFF': '#F0EFFF', '#2DB97C': '#E8F8F1'}[color]
    # Goal banner
    st.markdown(
        f'<div style="background:{bg};border-left:4px solid {color};border-radius:0 8px 8px 0;'
        f'padding:12px 18px;margin-bottom:16px;font-size:14px;font-weight:600;color:#0A2540">'
        f'{sc["goal"]}</div>',
        unsafe_allow_html=True,
    )
    # Points — vertical list, screenshot style
    rows_html = ''
    for i, (title, desc) in enumerate(sc['points'], 1):
        border = '' if i == len(sc['points']) else 'border-bottom:1px solid #F0F4F8;'
        rows_html += (
            f'<div style="display:flex;align-items:flex-start;gap:16px;padding:18px 20px;{border}">'
            f'<div style="background:#E8A83E;color:#fff;font-size:13px;font-weight:800;border-radius:50%;'
            f'min-width:32px;height:32px;display:flex;align-items:center;justify-content:center;margin-top:1px">'
            f'{i}</div>'
            f'<div>'
            f'<div style="font-size:15px;font-weight:700;color:#0A2540;margin-bottom:5px">{title}</div>'
            f'<div style="font-size:13px;color:#425466;line-height:1.7">{desc}</div>'
            f'</div>'
            f'</div>'
        )
    st.markdown(
        f'<div style="background:#fff;border:1px solid #E3E8EF;border-radius:12px;overflow:hidden;'
        f'box-shadow:0 1px 4px rgba(10,37,64,.06)">{rows_html}</div>',
        unsafe_allow_html=True,
    )

# ── Stage Content ──
_cur_stage = st.session_state.get('ad_stage')
if _cur_stage:
    st.markdown("---")
    _stage_titles = {
        'stage1': T.get('stage1_name', '🚫 完全不做广告'),
        'stage2': T.get('stage2_name', '📦 只做 PLG'),
        'stage3': T.get('stage3_name', '🚀 PLG + PLP'),
    }
    st.subheader(_stage_titles[_cur_stage])
    _render_stage_content(_cur_stage, lang=LANG_OPTIONS[st.session_state.lang_label])

# ── Row 4: PSAM Report Analysis ──
_render_psam_section(key_suffix='results', lang=LANG_OPTIONS[st.session_state.lang_label])
