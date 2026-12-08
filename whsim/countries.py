"""Country normalisation for BCP data.

BCP returns the `country` field inconsistently: an ISO code ("CZ"), an English name
("Czechia"), a local name ("Česko", "España", "Россия"), etc. This module maps it to
an ISO 3166-1 alpha-2 code, a Czech and an English name, and a continent.
"""
import collections
import math
import re
import statistics
import unicodedata

CONTINENTS = {  # code -> (Czech, English)
    "EU": ("Evropa", "Europe"),
    "NA": ("Severní Amerika", "North America"),
    "SA": ("Jižní Amerika", "South America"),
    "AS": ("Asie", "Asia"),
    "OC": ("Oceánie", "Oceania"),
    "AF": ("Afrika", "Africa"),
    "ON": ("Online", "Online"),
    "XX": ("Neznámé", "Unknown"),
}

# ISO2 | Czech name | continent | English name; other names (local…) separated by ";"
_TABLE = """
AD|Andorra|EU|Andorra
AE|Spojené arabské emiráty|AS|United Arab Emirates;UAE
AL|Albánie|EU|Albania;Shqipëria
AM|Arménie|AS|Armenia
AR|Argentina|SA|Argentina;Argentine;Argentinien
AT|Rakousko|EU|Austria;Österreich;Austria;Autriche
AU|Austrálie|OC|Australia;Australie;Australien
AZ|Ázerbájdžán|AS|Azerbaijan
BA|Bosna a Hercegovina|EU|Bosnia and Herzegovina;Bosna i Hercegovina
BD|Bangladéš|AS|Bangladesh
BE|Belgie|EU|Belgium;België;Belgique;Belgien;Belgio;Bélgica
BG|Bulharsko|EU|Bulgaria;България
BH|Bahrajn|AS|Bahrain
BO|Bolívie|SA|Bolivia
BR|Brazílie|SA|Brazil;Brasil;Brasile;Brésil;Brasilien
BY|Bělorusko|EU|Belarus;Беларусь
CA|Kanada|NA|Canada;Canadá
CH|Švýcarsko|EU|Switzerland;Schweiz;Suisse;Svizzera;Suiza
CL|Chile|SA|Chile;Cile
CN|Čína|AS|China;中国;Chine;Cina;Китай
CO|Kolumbie|SA|Colombia
CR|Kostarika|NA|Costa Rica
CU|Kuba|NA|Cuba
CY|Kypr|EU|Cyprus;Κύπρος
CZ|Česko|EU|Czechia;Czech Republic;Česká republika;Ceska republika;Tschechien;República Checa;Repubblica Ceca;Tchéquie
DE|Německo|EU|Germany;Deutschland;Allemagne;Germania;Alemania;Niemcy;Duitsland
DK|Dánsko|EU|Denmark;Danmark;Dinamarca;Danimarca;Dänemark
DO|Dominikánská republika|NA|Dominican Republic;República Dominicana
DZ|Alžírsko|AF|Algeria
EC|Ekvádor|SA|Ecuador
EE|Estonsko|EU|Estonia;Eesti;Эстония
EG|Egypt|AF|Egypt
ES|Španělsko|EU|Spain;España;Espanya;Espagne;Spagna;Spanien;Hiszpania;Espainia
FI|Finsko|EU|Finland;Suomi;Finlandia;Finnland
FK|Falklandy|SA|Falkland Islands;Falkland Islands (Islas Malvinas);Islas Malvinas
FO|Faerské ostrovy|EU|Faroe Islands;Føroyar
FR|Francie|EU|France;Francia;Frankreich;Francja;Francie;Frankrijk;Франция
GB|Spojené království|EU|United Kingdom;UK;Great Britain;England;Scotland;Wales;Northern Ireland;Reino Unido;Regno Unito;Royaume-Uni;Inglaterra;Inghilterra
GE|Gruzie|AS|Georgia;Грузия
GG|Guernsey|EU|Guernsey
GI|Gibraltar|EU|Gibraltar
GL|Grónsko|NA|Greenland;Groenlandia;Grønland;Kalaallit Nunaat
GR|Řecko|EU|Greece;Ελλάδα;Hellas;Grecia;Griechenland
GT|Guatemala|NA|Guatemala
HK|Hongkong|AS|Hong Kong;香港
HN|Honduras|NA|Honduras
HR|Chorvatsko|EU|Croatia;Hrvatska
HU|Maďarsko|EU|Hungary;Magyarország;Hungría;Ungheria;Ungarn
ID|Indonésie|AS|Indonesia
IE|Irsko|EU|Ireland;Éire;Irlanda;Irland
IL|Izrael|AS|Israel;Израиль;ישראל
IM|Ostrov Man|EU|Isle of Man
IN|Indie|AS|India
IS|Island|EU|Iceland;Ísland
IT|Itálie|EU|Italy;Italia;Italie;Italien;Włochy
JE|Jersey|EU|Jersey
JP|Japonsko|AS|Japan;日本;Japón;Giappone;Japon
KE|Keňa|AF|Kenya
KR|Jižní Korea|AS|South Korea;Korea;Republic of Korea;대한민국
KW|Kuvajt|AS|Kuwait
KZ|Kazachstán|AS|Kazakhstan;Казахстан;Қазақстан
LB|Libanon|AS|Lebanon
LI|Lichtenštejnsko|EU|Liechtenstein
LT|Litva|EU|Lithuania;Lietuva;Litwa
LU|Lucembursko|EU|Luxembourg;Luxemburg
LV|Lotyšsko|EU|Latvia;Latvija;Латвия
MA|Maroko|AF|Morocco
MC|Monako|EU|Monaco
MD|Moldavsko|EU|Moldova;Молдова
ME|Černá Hora|EU|Montenegro;Crna Gora
MK|Severní Makedonie|EU|North Macedonia;Macedonia
MT|Malta|EU|Malta
MX|Mexiko|NA|Mexico;México;Messico;Mexique
MY|Malajsie|AS|Malaysia;马来西亚
NG|Nigérie|AF|Nigeria
NI|Nikaragua|NA|Nicaragua
NL|Nizozemsko|EU|Netherlands;Nederland;Holland;The Netherlands;Países Bajos;Paesi Bassi;Pays-Bas;Niederlande
NO|Norsko|EU|Norway;Norge;Noruega;Norvegia;Norwegen;Норвегія
NZ|Nový Zéland|OC|New Zealand;Aotearoa;Nueva Zelanda
OM|Omán|AS|Oman
PA|Panama|NA|Panama;Panamá
PE|Peru|SA|Peru;Perú
PH|Filipíny|AS|Philippines;Pilipinas
PK|Pákistán|AS|Pakistan
PL|Polsko|EU|Poland;Polska;Polonia;Pologne;Polen
PR|Portoriko|NA|Puerto Rico
PT|Portugalsko|EU|Portugal;Portogallo
PY|Paraguay|SA|Paraguay
QA|Katar|AS|Qatar
RO|Rumunsko|EU|Romania;România
RS|Srbsko|EU|Serbia;Srbija;Србија;Сербия
RU|Rusko|EU|Russia;Russian Federation;Россия
SA|Saúdská Arábie|AS|Saudi Arabia
SE|Švédsko|EU|Sweden;Sverige;Suecia;Svezia;Schweden
SG|Singapur|AS|Singapore
SI|Slovinsko|EU|Slovenia;Slovenija
SK|Slovensko|EU|Slovakia;Slovensko
SM|San Marino|EU|San Marino
SV|Salvador|NA|El Salvador
TH|Thajsko|AS|Thailand;ประเทศไทย;泰国;Tailandia
TN|Tunisko|AF|Tunisia
TR|Turecko|EU|Turkey;Türkiye
TT|Trinidad a Tobago|NA|Trinidad and Tobago
TW|Tchaj-wan|AS|Taiwan;臺灣;台灣;台湾
UA|Ukrajina|EU|Ukraine;Україна;Украина
US|Spojené státy|NA|United States;USA;United States of America;America;Estados Unidos;Stati Uniti;États-Unis;EEUU;Stany Zjednoczone;アメリカ合衆国;สหรัฐอเมริกา;Соединенные Штаты Америки
UY|Uruguay|SA|Uruguay
UZ|Uzbekistán|AS|Uzbekistan;Oʻzbekiston;Узбекистан
VA|Vatikán|EU|Vatican City;Holy See;Vatican City (Holy See);Città del Vaticano
VE|Venezuela|SA|Venezuela
VN|Vietnam|AS|Vietnam;Viet Nam
ZA|Jihoafrická republika|AF|South Africa
"""


def _norm(s):
    s = unicodedata.normalize("NFKD", s.strip().casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.replace(".", "").replace(",", " ").split())


COUNTRIES = {}  # ISO2 -> (Czech name, English name, continent)
_ALIASES = {}   # normalised name -> ISO2
for _line in _TABLE.strip().splitlines():
    _iso, _cs, _cont, _other = _line.split("|")
    COUNTRIES[_iso] = (_cs, _other.split(";")[0], _cont)
    for _name in [_iso, _cs] + _other.split(";"):
        _ALIASES[_norm(_name)] = _iso


# Three-letter codes: ISO 3166-1 alpha-3, and Olympic (IOC) codes where they differ (DEN, GER, NED…).
_CODES3 = """
AD AND|AE ARE UAE|AL ALB|AM ARM|AR ARG|AT AUT|AU AUS|AZ AZE|BA BIH|BD BGD BAN|BE BEL|BG BGR BUL|BH BHR BRN|BO BOL|
BR BRA|BY BLR|CA CAN|CH CHE SUI|CL CHL CHI|CN CHN|CO COL|CR CRI CRC|CU CUB|CY CYP|CZ CZE|DE DEU GER|DK DNK DEN|
DO DOM|DZ DZA ALG|EC ECU|EE EST|EG EGY|ES ESP|FI FIN|FO FRO|FR FRA|GB GBR ENG SCO WAL|GE GEO|GI GIB|GR GRC GRE|
GT GTM GUA|HK HKG|HN HND HON|HR HRV CRO|HU HUN|ID IDN INA|IE IRL|IL ISR|IM IMN|IN IND|IS ISL|IT ITA|JE JEY|JP JPN|
KE KEN|KR KOR|KW KWT KUW|KZ KAZ|LB LBN LIB|LI LIE|LT LTU|LU LUX|LV LVA LAT|MA MAR|MC MCO MON|MD MDA|ME MNE|MK MKD|
MT MLT|MX MEX|MY MYS MAS|NG NGA|NI NIC|NL NLD NED|NO NOR|NZ NZL|OM OMN|PA PAN|PE PER|PH PHL PHI|PK PAK|PL POL|
PR PRI PUR|PT PRT POR|PY PRY PAR|QA QAT|RO ROU|RS SRB|RU RUS|SA SAU KSA|SE SWE|SG SGP|SI SVN SLO|SK SVK|SM SMR RSM|
SV SLV ESA|TH THA|TN TUN|TR TUR|TT TTO|TW TWN TPE|UA UKR|US USA|UY URY URU|UZ UZB|VE VEN|VN VNM VIE|ZA ZAF RSA
"""
for _entry in "".join(_CODES3.split("\n")).split("|"):
    _iso, *_codes = _entry.split()
    for _c in _codes:
        _ALIASES.setdefault(_norm(_c), _iso)


def lookup(raw):
    """Return the ISO2 code for a BCP value, or None if it is unknown."""
    if not raw:
        return None
    return _ALIASES.get(_norm(raw))


def km(a, b):
    """Distance of two (lat, lon) points in kilometres."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


# country values that mean an online event (Shadeglass "International")
ONLINE_COUNTRIES = {"international"}


def resolve_all(events):
    """events: list of dicts with keys raw_country, lat, lon, online.

    Adds an `iso` key to each one. An unknown country name is inferred from the
    nearest event with a known country (within 300 km). Returns the set of
    unrecognised values (for a warning).
    """
    unknown = set()
    known = []
    for e in events:
        if _norm(e["raw_country"] or "") in ONLINE_COUNTRIES:
            e["online"] = True
        e["iso"] = "ONLINE" if e["online"] else lookup(e["raw_country"])
        if e["iso"] and e["iso"] != "ONLINE" and e["lat"] is not None:
            known.append(((e["lat"], e["lon"]), e["iso"]))
    for e in events:
        if e["iso"]:
            continue
        unknown.add(e["raw_country"] or "(empty)")
        best = None
        if e["lat"] is not None and known:
            d, iso = min((km((e["lat"], e["lon"]), p), iso) for p, iso in known)
            if d <= 300:
                best = iso
        e["iso"] = best or "XX"
    return unknown


# Population in millions (2024 estimates, rounded) – the dashboard's "events per million inhabitants".
POPULATION = {
    "AD": 0.08, "AE": 10.5, "AL": 2.4, "AM": 2.8, "AR": 45.7, "AT": 9.1, "AU": 27.2, "AZ": 10.2, "BA": 3.2,
    "BD": 173.6, "BE": 11.8, "BG": 6.4, "BH": 1.6, "BO": 12.4, "BR": 211.9, "BY": 9.1, "CA": 41.3, "CH": 9.0,
    "CL": 19.8, "CN": 1409, "CO": 52.9, "CR": 5.1, "CU": 11.0, "CY": 1.3, "CZ": 10.9, "DE": 83.5, "DK": 6.0,
    "DO": 11.4, "DZ": 46.8, "EC": 18.1, "EE": 1.4, "EG": 116.5, "ES": 48.8, "FI": 5.6, "FO": 0.055, "FR": 68.4,
    "GB": 69.1, "GE": 3.7, "GG": 0.064, "GI": 0.033, "GR": 10.4, "GT": 18.4, "HK": 7.5, "HN": 10.8, "HR": 3.9, "HU": 9.6,
    "ID": 283.5, "IE": 5.3, "IL": 9.9, "IM": 0.084, "IN": 1451, "IS": 0.39, "IT": 59.0, "JE": 0.104, "JP": 123.8,
    "KE": 56.4, "KR": 51.7, "KW": 4.9, "KZ": 20.6, "LB": 5.8, "LI": 0.04, "LT": 2.9, "LU": 0.67, "LV": 1.9,
    "MA": 38.1, "MC": 0.039, "MD": 2.4, "ME": 0.62, "MK": 1.8, "MT": 0.56, "MX": 130.9, "MY": 35.6, "NG": 232.7,
    "NI": 7.0, "NL": 18.0, "NO": 5.6, "NZ": 5.3, "OM": 5.3, "PA": 4.5, "PE": 34.2, "PH": 115.8, "PK": 251.3,
    "PL": 36.6, "PR": 3.2, "PT": 10.6, "PY": 6.9, "QA": 3.0, "RO": 19.0, "RS": 6.6, "RU": 144.8, "SA": 33.9,
    "SE": 10.6, "SG": 5.9, "SI": 2.1, "SK": 5.4, "SM": 0.034, "SV": 6.3, "TH": 71.7, "TN": 12.3, "TR": 85.5,
    "TT": 1.5, "TW": 23.4, "UA": 37.9, "US": 340.1, "UY": 3.4, "UZ": 36.4, "VE": 28.4, "VN": 101.0, "ZA": 64.0,
}


def describe(iso):
    """ISO2 -> (Czech name, English name, continent code)."""
    if iso == "ONLINE":
        return ("Online", "Online", "ON")
    if iso in COUNTRIES:
        return COUNTRIES[iso]
    return ("Neznámá země", "Unknown country", "XX")


# ---------------------------------------------------------------- UK towns from postcodes

# UK postcode area (the letters at the start of a postcode) → its main post town. Used only when
# an address has a postcode but no town; a district may belong to another town (KT15 = Addlestone,
# area KT = Kingston upon Thames), so the town written in the address always wins.
UK_POSTCODE_AREAS = {
    "AB": "Aberdeen", "AL": "St Albans", "B": "Birmingham", "BA": "Bath", "BB": "Blackburn", "BD": "Bradford",
    "BH": "Bournemouth", "BL": "Bolton", "BN": "Brighton", "BR": "Bromley", "BS": "Bristol", "BT": "Belfast",
    "CA": "Carlisle", "CB": "Cambridge", "CF": "Cardiff", "CH": "Chester", "CM": "Chelmsford", "CO": "Colchester",
    "CR": "Croydon", "CT": "Canterbury", "CV": "Coventry", "CW": "Crewe", "DA": "Dartford", "DD": "Dundee",
    "DE": "Derby", "DG": "Dumfries", "DH": "Durham", "DL": "Darlington", "DN": "Doncaster", "DT": "Dorchester",
    "DY": "Dudley", "E": "London", "EC": "London", "EH": "Edinburgh", "EN": "Enfield", "EX": "Exeter",
    "FK": "Falkirk", "FY": "Blackpool", "G": "Glasgow", "GL": "Gloucester", "GU": "Guildford", "HA": "Harrow",
    "HD": "Huddersfield", "HG": "Harrogate", "HP": "Hemel Hempstead", "HR": "Hereford", "HS": "Stornoway",
    "HU": "Hull", "HX": "Halifax", "IG": "Ilford", "IP": "Ipswich", "IV": "Inverness", "KA": "Kilmarnock",
    "KT": "Kingston upon Thames", "KW": "Kirkwall", "KY": "Kirkcaldy", "L": "Liverpool", "LA": "Lancaster",
    "LD": "Llandrindod Wells", "LE": "Leicester", "LL": "Llandudno", "LN": "Lincoln", "LS": "Leeds", "LU": "Luton",
    "M": "Manchester", "ME": "Rochester", "MK": "Milton Keynes", "ML": "Motherwell", "N": "London",
    "NE": "Newcastle upon Tyne", "NG": "Nottingham", "NN": "Northampton", "NP": "Newport", "NR": "Norwich",
    "NW": "London", "OL": "Oldham", "OX": "Oxford", "PA": "Paisley", "PE": "Peterborough", "PH": "Perth",
    "PL": "Plymouth", "PO": "Portsmouth", "PR": "Preston", "RG": "Reading", "RH": "Redhill", "RM": "Romford",
    "S": "Sheffield", "SA": "Swansea", "SE": "London", "SG": "Stevenage", "SK": "Stockport", "SL": "Slough",
    "SM": "Sutton", "SN": "Swindon", "SO": "Southampton", "SP": "Salisbury", "SR": "Sunderland",
    "SS": "Southend-on-Sea", "ST": "Stoke-on-Trent", "SW": "London", "SY": "Shrewsbury", "TA": "Taunton",
    "TD": "Galashiels", "TF": "Telford", "TN": "Tonbridge", "TQ": "Torquay", "TR": "Truro", "TS": "Middlesbrough",
    "TW": "Twickenham", "UB": "Southall", "W": "London", "WA": "Warrington", "WC": "London", "WD": "Watford",
    "WF": "Wakefield", "WN": "Wigan", "WR": "Worcester", "WS": "Walsall", "WV": "Wolverhampton", "YO": "York",
    "ZE": "Lerwick",
}
# a full postcode ("NG7 2WS") or only its outward part ("CF11")
_UK_POSTCODE = re.compile(r"\b([A-Z]{1,2})\d[A-Z\d]?(?:\s*\d[A-Z]{2})?\b", re.I)
_UK_COUNTRY = {"uk", "united kingdom", "gb", "great britain", "england", "scotland", "wales", "northern ireland"}


def uk_town(address, postcode=None):
    """Town of a UK address that has a postcode but no town field: the address part just before the
    country with the postcode removed ("…, Addlestone KT15 2GB, UK" → Addlestone; "NG7 2WS, Nottingham,
    UK" → Nottingham), otherwise the post town of the postcode area (NG → Nottingham). None without a postcode."""
    def codes(text):
        return [m for m in _UK_POSTCODE.finditer(text or "") if m.group(1).upper() in UK_POSTCODE_AREAS]
    found = codes(address) + codes(postcode)
    if not found:
        return None
    parts = [p.strip() for p in (address or "").split(",") if p.strip() and p.strip().lower() not in _UK_COUNTRY]
    if parts and codes(address):
        town = _UK_POSTCODE.sub("", parts[-1]).strip(" -")
        if town and not re.search(r"\d", town):
            return town
    return UK_POSTCODE_AREAS[found[0].group(1).upper()]


# ---------------------------------------------------------------- towns from addresses

# Regions (BCP `state`) that are a single city – used when an event has neither a town nor an address.
CITY_REGIONS = {
    "hlavni mesto praha": "Praha", "prague": "Praha", "oslo": "Oslo", "wien": "Wien", "berlin": "Berlin", "hamburg": "Hamburg",
    "bremen": "Bremen", "krung thep maha nakhon": "Bangkok", "seoul": "Seoul", "上海市": "Shanghai",
    "北京市": "Beijing", "thanh pho ho chi minh": "Ho Chi Minh City", "daerah khusus ibukota jakarta": "Jakarta",
}


# English or transliterated names of towns that have their own local name – only in that country ("Pilsen" is also
# a part of Chicago); applied to every event's town (generate.address_towns): one town on the map, not three Moscows
LOCAL_TOWNS = {("CZ", "pilsen"): "Plzeň", ("CZ", "prague"): "Praha",
               ("RU", "moscow"): "Москва", ("RU", "moskva"): "Москва"}   # BCP: Москва 269×, Moskva 74×, Moscow 4×


def local_town(town, iso):
    """The local name of a town written in English or transliterated ("Moscow" → Москва), otherwise the town."""
    return LOCAL_TOWNS.get((iso, _norm(town or "")), town)


# parts of an address that are a street or a county, not a town
_STREET = re.compile(r"(?:county|avenida|avda|calle|carrer|rua|via|viale|rue|avenue|strasse|ulica|ulice|street|road)\b")


def address_town(address, iso, state=None):
    """Town from a formatted address "…, <town> <postcode>, <country>" when the source has no town field:
    the last part before the country without numbers ("Dvorská 258, Hradec Králové 503 11, Česko" →
    Hradec Králové; "Praha 13 155 00" → Praha), an English name in its local form (LOCAL_TOWNS: "Pilsen" → Plzeň). A part that is only the region ("NY 11201", "County Laois")
    or a street is skipped. Addresses of one part ("Texas, USA") or not ending with the event's country give None."""
    parts = [p.strip() for p in (address or "").split(",") if p.strip()]
    if len(parts) < 3 or not iso or lookup(parts[-1]) != iso:
        return None
    region = _norm(state or "")
    for part in reversed(parts[1:-1]):      # the first part is the venue or the street
        town = " ".join(w for w in part.split() if not any(c.isdigit() for c in w)).strip(" -/")
        if not town or _norm(town) == region or _STREET.match(_norm(town)):
            continue
        return LOCAL_TOWNS.get((iso, _norm(town)), town)
    return None


def postcode_key(postcode):
    """A postcode without spaces, upper case ("602 00" → "60200"); "" for none."""
    return re.sub(r"\s+", "", postcode or "").upper()


def region_town(state):
    """Town of a region that is a single city ("Hlavní město Praha" → Praha), otherwise None."""
    return CITY_REGIONS.get(_norm(state or ""))


# countries where the postcode stands before the town ("500 03 Hradec Králové"); elsewhere (US, UK, Canada,
# Australia…) a number before a name is a house number ("6815 W. Kellogg")
POSTCODE_FIRST = set("AT BE BG CH CZ DE DK EE ES FI FR GR HR HU IS IT LT LU LV NL NO PL PT RO RS SE SI SK".split())
_POSTCODE_TOWN = re.compile(r"(?<![\w/.-])(\d{4} ?[A-Z]{2}(?!\w)|\d{4}-\d{3}|\d{2}-\d{3}|\d{3} \d{2}|\d{4,5}(?! ?[A-Z]{2}(?!\w)))"
                            r"[ \t]+((?:['’]s-)?[^\W\d][^\W\d'’.-]*(?:[ \t'’-]+[^\W\d][^\W\d'’.-]*){0,3})")
_WORD = re.compile(r"[^\W\d_]+")
_NOT_TOWN_WORDS = {"discord", "online", "warhall"}   # town names in some source, but not in a venue address


def text_town(text, iso, known):
    """Town of a free-text venue address (New Recruit): the town after a postcode where the postcode comes first
    ("Rue Toulouse Lautrec, 37000 Tours" → Tours) when it is a known town; otherwise the known town written last
    ("C/ Badajoz 32, Móstoles" → Móstoles; the longer one of "South Perth" / "Perth"), capitalised ("via prato" is
    no Prato; "Leganes (Madrid)": a town in brackets is the province, never the town); otherwise the town after
    the postcode even when unknown ("1815 Montreux"); a UK postcode's town.
    A Czech postcode 1xx xx is Praha (the address names the district); "ALZIRA" is written "Alzira".
    `known` = _town_key names of the country's towns (other events, CITY_COORDS). None when nothing is found."""
    text = re.sub(r"\S*(?:https?://|www\.)\S*", " ", text or "")      # links ("…/Atlantic%20City/…")
    if not text.strip() or not iso:
        return None
    after_postcode = _postcode_towns(text, iso) if iso in POSTCODE_FIRST else []
    for town in after_postcode:
        if _town_key(town) in known:
            return LOCAL_TOWNS.get((iso, _norm(town)), town)
    town = _last_known_town(text, iso, known)
    if town:
        return town
    if after_postcode:
        return after_postcode[0]
    if iso == "GB":
        town = uk_town(text.replace("\n", ", "))
        return town.strip(" .") if town else None       # "Sloper Road, Cardiff. CF11 8AB"
    return None


def _postcode_towns(text, iso):
    """The towns written after a postcode, in the order of the text (a country where the postcode comes first)."""
    towns = []
    for m in _POSTCODE_TOWN.finditer(text):
        if iso == "CZ" and m.group(1).startswith("1"):     # "120 00 Vinohrady": postcodes 1xx xx are Prague
            towns.append("Praha")
            continue
        words = m.group(2).split()
        while words and (words[-1].islower() or lookup(words[-1]) == iso      # "… da", "… Germany"
                         or (len(words) > 1 and len(words[-1]) == 2 and words[-1].isupper())):   # "Pesaro PU"
            words.pop()
        if words and not words[0].islower():
            town = " ".join(words)
            towns.append(town.title() if town.isupper() else town)
    return towns


def _last_known_town(text, iso, known):
    """The known town written last in the text (the longer name when two end at the same place), capitalised; one in
    brackets is the province, never the town. None when there is none."""
    words = list(_WORD.finditer(text))
    keys = [_town_key(w.group()) for w in words]
    parens = [m.span() for m in re.finditer(r"\([^()]*\)", text)]
    best = None   # (end, length, town)
    for i, w in enumerate(words):
        if w.group()[0].islower() or any(a <= w.start() < b for a, b in parens):
            continue
        for n in range(1, 5):
            if i + n > len(words) or (n > 1 and not re.fullmatch(r"[\s'’.-]+", text[words[i + n - 2].end():words[i + n - 1].start()])):
                break
            key = " ".join(keys[i:i + n])
            if _is_known_town(key, iso, known):
                town = LOCAL_TOWNS.get((iso, key), text[w.start():words[i + n - 1].end()])
                town = town.title() if town.isupper() else town     # "ALZIRA"
                if best is None or (words[i + n - 1].end(), n) > best[:2]:
                    best = (words[i + n - 1].end(), n, town)
    return best[2] if best else None


def _is_known_town(key, iso, known):
    return (len(key) > 2 and not _STREET.match(key) and key not in _NOT_TOWN_WORDS
            and (key in known or (iso, key) in LOCAL_TOWNS) and (iso, key) not in NOT_TOWNS and lookup(key) != iso)


# ---------------------------------------------------------------- city coordinates (city map of a country)

# Towns the sources name without coordinates (ChampionsHub, Shadeglass, New Recruit) and no BCP event in the
# same data locates: (ISO2, normalised town) → (lat, lon). The generator prints the towns still missing.
CITY_COORDS = {
    ("CZ", "olomouc"): (49.594, 17.251), ("CZ", "plzen"): (49.747, 13.378),
    ("PL", "gliwice"): (50.294, 18.666), ("PL", "trojmiasto"): (54.44, 18.56), ("PL", "krakow"): (50.062, 19.937),
    ("PL", "pila"): (53.151, 16.738), ("PL", "szczecin"): (53.428, 14.553), ("PL", "jelenia gora"): (50.904, 15.719),
    ("PL", "bydgoszcz"): (53.123, 18.008), ("PL", "lublin"): (51.246, 22.568), ("PL", "bielsko biala"): (49.822, 19.044),
    ("PL", "lodz"): (51.759, 19.456), ("PL", "kielce"): (50.866, 20.628), ("PL", "nowy sacz"): (49.625, 20.692),
    ("PL", "rzeszow"): (50.041, 21.999), ("PL", "zielona gora"): (51.935, 15.506), ("PL", "mielec"): (50.287, 21.424),
    ("PL", "rybnik"): (50.103, 18.546), ("PL", "skierniewice"): (51.955, 20.159), ("PL", "borzecin duzy"): (52.263, 20.708),
    ("DK", "copenhagen"): (55.676, 12.568), ("IT", "ancona"): (43.616, 13.519), ("IT", "vercelli"): (45.320, 8.419),
    ("SM", "san marino"): (43.936, 12.447), ("PL", "katowice"): (50.264, 19.024),
    ("PL", "torun"): (53.013, 18.598), ("PL", "bialystok"): (53.133, 23.164), ("PL", "chelm"): (51.143, 23.472),
    ("PL", "legionowo"): (52.405, 20.926), ("PL", "warszawa"): (52.230, 21.012), ("PL", "wroclaw"): (51.108, 17.039),
    ("PL", "poznan"): (52.406, 16.925), ("PL", "koszalin"): (54.194, 16.172), ("PL", "gdansk"): (54.352, 18.646),
    ("PL", "siemianowice slaskie"): (50.327, 19.029), ("PL", "pulawy"): (51.417, 21.969), ("PL", "jaworzno"): (50.205, 19.274),
    ("PL", "piotrkow trybunalski"): (51.405, 19.703), ("PL", "pruszkow"): (52.171, 20.812),
    ("PL", "goleniow"): (53.564, 14.828), ("GB", "milton keynes"): (52.041, -0.759),
    ("PL", "slupsk"): (54.464, 17.029), ("PL", "olsztyn"): (53.778, 20.480), ("PL", "kalisz"): (51.763, 18.091),
    ("PL", "chorzow"): (50.297, 18.954), ("PL", "radom"): (51.403, 21.147), ("PL", "gdynia"): (54.519, 18.531),
    ("PL", "tarnow"): (50.012, 20.985), ("PL", "stargard"): (53.336, 15.050), ("PL", "slawkow"): (50.299, 19.389),
    ("PL", "grudziadz"): (53.484, 18.754), ("PL", "krotoszyn"): (51.697, 17.437), ("PL", "ostrow wielkopolski"): (51.655, 17.807),
    ("PL", "oswiecim"): (50.034, 19.211), ("PL", "sosnowiec"): (50.286, 19.104), ("PL", "elblag"): (54.156, 19.404),
    ("PL", "zgierz"): (51.855, 19.406), ("PL", "gorzow wielkopolski"): (52.731, 15.240), ("PL", "tarnobrzeg"): (50.573, 21.679),
    ("PL", "pionki"): (51.477, 21.451), ("PL", "chrzanow"): (50.135, 19.402), ("PL", "piaseczno"): (52.081, 21.024),
    ("PL", "koscierzyna"): (54.122, 17.981), ("PL", "zielonki"): (50.120, 19.924),   # Zielonki by Kraków ("Arena Kraków")
    ("PL", "plock"): (52.547, 19.706), ("PL", "bukowina tatrzanska"): (49.343, 20.110),
    ("CH", "neuchatel"): (46.990, 6.931), ("FR", "veigne"): (47.286, 0.741), ("FR", "gardanne"): (43.455, 5.469),
    ("FR", "toulon"): (43.124, 5.928), ("FR", "palaiseau"): (48.714, 2.246), ("DE", "melle"): (52.204, 8.338),
}


# "Towns" that are whole regions (Shadeglass "USA - Connecticut"): not drawn on the city map, which would
# need a made-up position. A town named like its own country (ChampionsHub "Polska") is skipped as well.
NOT_TOWNS = {("US", "connecticut")}

# (ISO2, town key) → (lat, lon): the median of the BCP venues of a town in the whole database (every game), filled by
# the generator (sources.known_towns) when New Recruit addresses need it – after the run's own venues, before CITY_COORDS
KNOWN_COORDS = {}


def _town_key(s):
    """"Bielsko-biała" → "bielsko biala" (ł has no decomposition, so it is replaced explicitly)."""
    return _norm(s).replace("ł", "l").replace("-", " ")


# Czech addresses name a town's district: "Liberec-Nové Město", "Pardubice II-Polabiny", "Praha 14", "Plzeň Předměstí"
# (address_town dropped "3-Jižní") – such a name is merged into the longest leading words that are a town of their own
_ROMAN = re.compile(r"^[ivx]+$")


def _district_towns(keys):
    """{district key: town key} for Czech towns ("liberec nove mesto" → "liberec") among `keys` (iso, town key)."""
    known = set(keys) | {k for k in CITY_COORDS if k[0] == "CZ"}
    out = {}
    for iso, name in keys:
        words = name.split()
        if iso != "CZ" or len(words) < 2:
            continue
        for n in range(len(words) - 1, 0, -1):
            head = words[:n]
            while len(head) > 1 and (head[-1].isdigit() or _ROMAN.match(head[-1])):
                head = head[:-1]
            if (iso, " ".join(head)) in known:
                out[(iso, name)] = (iso, " ".join(head))
                break
    return out


def places(events):
    """Towns of the events for the city map: adds `place` (index into the returned list or -1) to each event.

    A town's position is the median of its events' venue coordinates (BCP), else CITY_COORDS; the name is
    its most common spelling. Events with coordinates but no town get the nearest town within 30 km. Returns ([[name, lat, lon], …], Counter of (iso, town) without coordinates)."""
    district = _district_towns({_own_town(e) for e in events if _own_town(e)})

    def town(e):
        key = _own_town(e)
        return district.get(key, key)
    spell = _spellings(events, town)
    out, index, missing = _assign_places(events, town, spell, _town_medians(events, town))
    # venue coordinates without a town (BCP): the nearest town of the same country within 30 km
    for e in events:
        if e["place"] < 0 and not e["online"] and e["lat"] is not None:
            near = [(km((e["lat"], e["lon"]), (p[1], p[2])), i) for key, i in index.items() if key[0] == e["iso"] for p in [out[i]]]
            if near and min(near)[0] <= 30:
                e["place"] = min(near)[1]
    return out, missing


def _own_town(e):
    """(ISO2, town key) of the event's own town, None without one."""
    if not e["city"] or lookup(e["city"]) == e["iso"]:
        return None
    key = (e["iso"], _town_key(e["city"]))
    return None if key in NOT_TOWNS else key


def _spellings(events, town):
    """{town: Counter of the spellings of its name} of the events with a town (`town(e)`) that are not online."""
    spell = collections.defaultdict(collections.Counter)
    for e in events:
        if e["online"] or not town(e) or e["iso"] in ("ONLINE", "XX"):
            continue
        # a district counts under its town's name, its leading words ("Liberec-Nové Město" → Liberec)
        words = len(town(e)[1].split())
        spell[town(e)][e["city"] if _own_town(e) == town(e) else " ".join(re.split(r"[\s-]+", e["city"].strip())[:words])] += 1
    return spell


def _assign_places(events, town, spell, medians):
    """The towns with a position ([[name, lat, lon], …]), {town: its index}, the towns without coordinates; every
    event gets `place` (its town's index or -1)."""
    out, index, missing = [], {}, collections.Counter()
    for e in events:
        e["place"] = -1
        key = town(e)
        if key not in spell:
            continue
        if key not in index:
            pos = medians.get(key) or KNOWN_COORDS.get(key) or CITY_COORDS.get(key)
            if not pos:
                missing[(e["iso"], e["city"])] += 1
                continue
            index[key] = len(out)
            out.append([spell[key].most_common(1)[0][0], round(pos[0], 3), round(pos[1], 3)])
        e["place"] = index[key]
    return out, index, missing


def _town_medians(events, key):
    """{town key: (lat, lon)} – the median of the venue coordinates (BCP) of each town's events; key(e) → key or None."""
    coords = collections.defaultdict(list)
    for e in events:
        k = key(e)
        if k and e["lat"] is not None:
            coords[k].append((e["lat"], e["lon"]))
    return {k: (statistics.median(p[0] for p in v), statistics.median(p[1] for p in v)) for k, v in coords.items()}


def event_positions(events):
    """Where each event took place as far as the data tells, for telling apart events with similar names:
    [(lat, lon) or None] in the order of `events` – the venue (BCP), else its town (the median of the venues
    in that town in the same data, else in the whole database – KNOWN_COORDS, else CITY_COORDS); None for online events and unknown places."""
    def town(e):
        iso = lookup(e["raw_country"])
        return (iso, _town_key(e["city"])) if iso and e["city"] else None
    medians = _town_medians(events, town)
    out = []
    for e in events:
        if e["online"]:
            out.append(None)
        elif e["lat"] is not None:
            out.append((e["lat"], e["lon"]))
        else:
            out.append(medians.get(town(e)) or KNOWN_COORDS.get(town(e)) or CITY_COORDS.get(town(e)))
    return out
