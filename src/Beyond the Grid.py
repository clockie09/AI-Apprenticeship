"""Generate the static Beyond the Grid dashboard and maintain its local assets."""

import argparse
import json
import logging
import math
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)
USER_AGENT = "BeyondTheGrid/1.0"
OPENF1_API_BASE_URL = "https://api.openf1.org/v1"
JOLPI_API_BASE_URL = "https://api.jolpi.ca/ergast/f1"
JOLPI_RESULTS_PAGE_SIZE = 100
PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "beyond_the_grid"
LOG_DIR = PROJECT_DIR / "logs"

# Formula One car photo by Mac Edmunds on Wikimedia Commons, licensed CC BY-SA 4.0.
FORMULA1_CAR_IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/thumb/a/af/"
    "APEX_MOVIE_F1CAR.jpg/1280px-APEX_MOVIE_F1CAR.jpg"
)

DRIVER_PROFILES = [
    {"name": "George Russell", "team": "Mercedes", "profileUrl": "https://www.formula1.com/en/drivers/george-russell", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/mercedes/georus01/2026mercedesgeorus01right.webp", "photoAlt": "George Russell, Mercedes"},
    {"name": "Kimi Antonelli", "team": "Mercedes", "profileUrl": "https://www.formula1.com/en/drivers/kimi-antonelli", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/mercedes/andant01/2026mercedesandant01right.webp", "photoAlt": "Kimi Antonelli, Mercedes"},
    {"name": "Charles Leclerc", "team": "Ferrari", "profileUrl": "https://www.formula1.com/en/drivers/charles-leclerc", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/ferrari/chalec01/2026ferrarichalec01right.webp", "photoAlt": "Charles Leclerc, Ferrari"},
    {"name": "Lewis Hamilton", "team": "Ferrari", "profileUrl": "https://www.formula1.com/en/drivers/lewis-hamilton", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/ferrari/lewham01/2026ferrarilewham01right.webp", "photoAlt": "Lewis Hamilton, Ferrari"},
    {"name": "Max Verstappen", "team": "Red Bull Racing", "profileUrl": "https://www.formula1.com/en/drivers/max-verstappen", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/redbullracing/maxver01/2026redbullracingmaxver01right.webp", "photoAlt": "Max Verstappen, Red Bull Racing"},
    {"name": "Isack Hadjar", "team": "Red Bull Racing", "profileUrl": "https://www.formula1.com/en/drivers/isack-hadjar", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/redbullracing/isahad01/2026redbullracingisahad01right.webp", "photoAlt": "Isack Hadjar, Red Bull Racing"},
    {"name": "Lando Norris", "team": "McLaren", "profileUrl": "https://www.formula1.com/en/drivers/lando-norris", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/mclaren/lannor01/2026mclarenlannor01right.webp", "photoAlt": "Lando Norris, McLaren"},
    {"name": "Oscar Piastri", "team": "McLaren", "profileUrl": "https://www.formula1.com/en/drivers/oscar-piastri", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/mclaren/oscpia01/2026mclarenoscpia01right.webp", "photoAlt": "Oscar Piastri, McLaren"},
    {"name": "Liam Lawson", "team": "Racing Bulls", "profileUrl": "https://www.formula1.com/en/drivers/liam-lawson", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/racingbulls/lialaw01/2026racingbullslialaw01right.webp", "photoAlt": "Liam Lawson, Racing Bulls"},
    {"name": "Arvid Lindblad", "team": "Racing Bulls", "profileUrl": "https://www.formula1.com/en/drivers/arvid-lindblad", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/racingbulls/arvlin01/2026racingbullsarvlin01right.webp", "photoAlt": "Arvid Lindblad, Racing Bulls"},
    {"name": "Pierre Gasly", "team": "Alpine", "profileUrl": "https://www.formula1.com/en/drivers/pierre-gasly", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/alpine/piegas01/2026alpinepiegas01right.webp", "photoAlt": "Pierre Gasly, Alpine"},
    {"name": "Franco Colapinto", "team": "Alpine", "profileUrl": "https://www.formula1.com/en/drivers/franco-colapinto", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/alpine/fracol01/2026alpinefracol01right.webp", "photoAlt": "Franco Colapinto, Alpine"},
    {"name": "Oliver Bearman", "team": "Haas F1 Team", "profileUrl": "https://www.formula1.com/en/drivers/oliver-bearman", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/haasf1team/olibea01/2026haasf1teamolibea01right.webp", "photoAlt": "Oliver Bearman, Haas F1 Team"},
    {"name": "Rafael Camara", "team": "Haas F1 Team", "profileUrl": "https://www.formula1.com/en/drivers/rafael-camara", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/haasf1team/rafcam01/2026haasf1teamrafcam01right.webp", "photoAlt": "Rafael Camara, Haas F1 Team"},
    {"name": "Nico Hulkenberg", "team": "Audi", "profileUrl": "https://www.formula1.com/en/drivers/nico-hulkenberg", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/audi/nichul01/2026audinichul01right.webp", "photoAlt": "Nico Hulkenberg, Audi"},
    {"name": "Gabriel Bortoleto", "team": "Audi", "profileUrl": "https://www.formula1.com/en/drivers/gabriel-bortoleto", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/audi/gabbor01/2026audigabbor01right.webp", "photoAlt": "Gabriel Bortoleto, Audi"},
    {"name": "Carlos Sainz", "team": "Williams", "profileUrl": "https://www.formula1.com/en/drivers/carlos-sainz", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/williams/carsai01/2026williamscarsai01right.webp", "photoAlt": "Carlos Sainz, Williams"},
    {"name": "Alexander Albon", "team": "Williams", "profileUrl": "https://www.formula1.com/en/drivers/alexander-albon", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/williams/alealb01/2026williamsalealb01right.webp", "photoAlt": "Alexander Albon, Williams"},
    {"name": "Fernando Alonso", "team": "Aston Martin", "profileUrl": "https://www.formula1.com/en/drivers/fernando-alonso", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/astonmartin/feralo01/2026astonmartinferalo01right.webp", "photoAlt": "Fernando Alonso, Aston Martin"},
    {"name": "Lance Stroll", "team": "Aston Martin", "profileUrl": "https://www.formula1.com/en/drivers/lance-stroll", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/astonmartin/lanstr01/2026astonmartinlanstr01right.webp", "photoAlt": "Lance Stroll, Aston Martin"},
    {"name": "Sergio Perez", "team": "Cadillac", "profileUrl": "https://www.formula1.com/en/drivers/sergio-perez", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/cadillac/serper01/2026cadillacserper01right.webp", "photoAlt": "Sergio Perez, Cadillac"},
    {"name": "Valtteri Bottas", "team": "Cadillac", "profileUrl": "https://www.formula1.com/en/drivers/valtteri-bottas", "photo": "https://media.formula1.com/image/upload/c_lfill,w_440/q_auto/d_common:f1:2026:fallback:driver:2026fallbackdriverright.webp/v1740000001/common/f1/2026/cadillac/valbot01/2026cadillacvalbot01right.webp", "photoAlt": "Valtteri Bottas, Cadillac"},
]

DRIVER_STATS_2026 = {
    "George Russell": {"appearances": 23, "finishes": 20, "wins": 3},
    "Kimi Antonelli": {"appearances": 23, "finishes": 22, "wins": 10},
    "Charles Leclerc": {"appearances": 23, "finishes": 20, "wins": 1},
    "Lewis Hamilton": {"appearances": 23, "finishes": 22, "wins": 1},
    "Max Verstappen": {"appearances": 23, "finishes": 19, "wins": 5},
    "Isack Hadjar": {"appearances": 20, "finishes": 18, "wins": 0},
    "Lando Norris": {"appearances": 23, "finishes": 19, "wins": 3},
    "Oscar Piastri": {"appearances": 23, "finishes": 20, "wins": 0},
    "Liam Lawson": {"appearances": 23, "finishes": 22, "wins": 0},
    "Arvid Lindblad": {"appearances": 23, "finishes": 18, "wins": 0},
    "Pierre Gasly": {"appearances": 23, "finishes": 21, "wins": 0},
    "Franco Colapinto": {"appearances": 23, "finishes": 20, "wins": 0},
    "Oliver Bearman": {"appearances": 23, "finishes": 17, "wins": 0},
    "Rafael Camara": {"appearances": 4, "finishes": 4, "wins": 0},
    "Nico Hulkenberg": {"appearances": 23, "finishes": 19, "wins": 0},
    "Gabriel Bortoleto": {"appearances": 23, "finishes": 20, "wins": 0},
    "Carlos Sainz": {"appearances": 23, "finishes": 20, "wins": 0},
    "Alexander Albon": {"appearances": 23, "finishes": 14, "wins": 0},
    "Fernando Alonso": {"appearances": 23, "finishes": 14, "wins": 0},
    "Lance Stroll": {"appearances": 23, "finishes": 8, "wins": 0},
    "Sergio Perez": {"appearances": 23, "finishes": 17, "wins": 0},
    "Valtteri Bottas": {"appearances": 23, "finishes": 11, "wins": 0},
}

DRIVER_STANDINGS_2026 = [
    {"position": 1, "name": "Kimi Antonelli", "nationality": "Italian", "countryCode": "it", "team": "Mercedes", "points": 442},
    {"position": 2, "name": "Max Verstappen", "nationality": "Dutch", "countryCode": "nl", "team": "Red Bull Racing", "points": 341},
    {"position": 3, "name": "George Russell", "nationality": "British", "countryCode": "gb", "team": "Mercedes", "points": 294},
    {"position": 4, "name": "Lando Norris", "nationality": "British", "countryCode": "gb", "team": "McLaren", "points": 284},
    {"position": 5, "name": "Lewis Hamilton", "nationality": "British", "countryCode": "gb", "team": "Ferrari", "points": 283},
    {"position": 6, "name": "Charles Leclerc", "nationality": "Monegasque", "countryCode": "mc", "team": "Ferrari", "points": 262},
    {"position": 7, "name": "Oscar Piastri", "nationality": "Australian", "countryCode": "au", "team": "McLaren", "points": 200},
    {"position": 8, "name": "Isack Hadjar", "nationality": "French", "countryCode": "fr", "team": "Red Bull Racing", "points": 130},
    {"position": 9, "name": "Liam Lawson", "nationality": "New Zealander", "countryCode": "nz", "team": "Racing Bulls", "points": 91},
    {"position": 10, "name": "Pierre Gasly", "nationality": "French", "countryCode": "fr", "team": "Alpine", "points": 54},
    {"position": 11, "name": "Arvid Lindblad", "nationality": "British", "countryCode": "gb", "team": "Racing Bulls", "points": 38},
    {"position": 12, "name": "Franco Colapinto", "nationality": "Argentine", "countryCode": "ar", "team": "Alpine", "points": 35},
    {"position": 13, "name": "Oliver Bearman", "nationality": "British", "countryCode": "gb", "team": "Haas F1 Team", "points": 24},
    {"position": 14, "name": "Gabriel Bortoleto", "nationality": "Brazilian", "countryCode": "br", "team": "Audi", "points": 15},
    {"position": 15, "name": "Nico Hulkenberg", "nationality": "German", "countryCode": "de", "team": "Audi", "points": 14},
    {"position": 16, "name": "Carlos Sainz", "nationality": "Spanish", "countryCode": "es", "team": "Williams", "points": 11},
    {"position": 17, "name": "Esteban Ocon", "nationality": "French", "countryCode": "fr", "team": "Haas F1 Team", "points": 7},
    {"position": 18, "name": "Fernando Alonso", "nationality": "Spanish", "countryCode": "es", "team": "Aston Martin", "points": 7},
    {"position": 19, "name": "Alexander Albon", "nationality": "Thai", "countryCode": "th", "team": "Williams", "points": 5},
    {"position": 20, "name": "Yuki Tsunoda", "nationality": "Japanese", "countryCode": "jp", "team": "Racing Bulls", "points": 1},
    {"position": 21, "name": "Ryo Hirakawa", "nationality": "Japanese", "countryCode": "jp", "team": "Haas F1 Team", "points": 1},
    {"position": 22, "name": "Lance Stroll", "nationality": "Canadian", "countryCode": "ca", "team": "Aston Martin", "points": 0},
    {"position": 23, "name": "Valtteri Bottas", "nationality": "Finnish", "countryCode": "fi", "team": "Cadillac", "points": 0},
    {"position": 24, "name": "Sergio Perez", "nationality": "Mexican", "countryCode": "mx", "team": "Cadillac", "points": 0},
    {"position": 25, "name": "Rafael Camara", "nationality": "Brazilian", "countryCode": "br", "team": "Haas F1 Team", "points": 0},
]

CONSTRUCTOR_STANDINGS_2026 = [
    {"position": 1, "name": "Mercedes", "points": 736, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/mercedes/2026mercedeslogowhite.webp"},
    {"position": 2, "name": "Ferrari", "points": 545, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/ferrari/2026ferrarilogowhite.webp"},
    {"position": 3, "name": "Red Bull Racing", "points": 485, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/redbullracing/2026redbullracinglogowhite.webp"},
    {"position": 4, "name": "McLaren", "points": 484, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/mclaren/2026mclarenlogowhite.webp"},
    {"position": 5, "name": "Racing Bulls", "points": 116, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/racingbulls/2026racingbullslogowhite.webp"},
    {"position": 6, "name": "Alpine", "points": 89, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/alpine/2026alpinelogowhite.webp"},
    {"position": 7, "name": "Haas F1 Team", "points": 32, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/haasf1team/2026haasf1teamlogowhite.webp"},
    {"position": 8, "name": "Audi", "points": 29, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/audi/2026audilogowhite.webp"},
    {"position": 9, "name": "Williams", "points": 16, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/williams/2026williamslogowhite.webp"},
    {"position": 10, "name": "Aston Martin", "points": 7, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/astonmartin/2026astonmartinlogowhite.webp"},
    {"position": 11, "name": "Cadillac", "points": 0, "logo": "https://media.formula1.com/image/upload/c_lfill,w_64/q_auto/v1740000001/common/f1/2026/cadillac/2026cadillaclogowhite.webp"},
]

# Race weekends and race-session UTC start times from the official 2027 F1 calendar.
# The browser converts each start time to the circuit's local time zone.
CALENDAR_EVENTS = [
    {"round": 1, "name": "Bahrain Grand Prix", "weekend": "12-14 Mar", "raceStartUtc": "2027-03-14T15:00:00Z", "timeZone": "Asia/Bahrain", "location": "Bahrain International Circuit, Sakhir, Bahrain", "url": "https://www.formula1.com/en/racing/2027/bahrain"},
    {"round": 2, "name": "Saudi Arabian Grand Prix", "weekend": "19-21 Mar", "raceStartUtc": "2027-03-21T18:00:00Z", "timeZone": "Asia/Riyadh", "location": "Jeddah Corniche Circuit, Jeddah, Saudi Arabia", "url": "https://www.formula1.com/en/racing/2027/saudi-arabia"},
    {"round": 3, "name": "Australian Grand Prix", "weekend": "2-4 Apr", "raceStartUtc": "2027-04-04T05:00:00Z", "timeZone": "Australia/Melbourne", "location": "Albert Park Grand Prix Circuit, Melbourne, Australia", "url": "https://www.formula1.com/en/racing/2027/australia"},
    {"round": 4, "name": "Japanese Grand Prix", "weekend": "9-11 Apr", "raceStartUtc": "2027-04-11T06:00:00Z", "timeZone": "Asia/Tokyo", "location": "Suzuka International Racing Course, Suzuka, Japan", "url": "https://www.formula1.com/en/racing/2027/japan"},
    {"round": 5, "name": "Chinese Grand Prix", "weekend": "16-18 Apr", "raceStartUtc": "2027-04-18T07:00:00Z", "timeZone": "Asia/Shanghai", "location": "Shanghai International Circuit, Shanghai, China", "url": "https://www.formula1.com/en/racing/2027/china"},
    {"round": 6, "name": "Miami Grand Prix", "weekend": "30 Apr-2 May", "raceStartUtc": "2027-05-02T20:00:00Z", "timeZone": "America/New_York", "location": "Miami International Autodrome, Miami Gardens, Florida, USA", "url": "https://www.formula1.com/en/racing/2027/miami"},
    {"round": 7, "name": "Canadian Grand Prix", "weekend": "21-23 May", "raceStartUtc": "2027-05-23T19:00:00Z", "timeZone": "America/Toronto", "location": "Circuit Gilles-Villeneuve, Montreal, Quebec, Canada", "url": "https://www.formula1.com/en/racing/2027/canada"},
    {"round": 8, "name": "Monaco Grand Prix", "weekend": "4-6 Jun", "raceStartUtc": "2027-06-06T13:00:00Z", "timeZone": "Europe/Monaco", "location": "Circuit de Monaco, Monte Carlo, Monaco", "url": "https://www.formula1.com/en/racing/2027/monaco"},
    {"round": 9, "name": "Portuguese Grand Prix", "weekend": "18-20 Jun", "raceStartUtc": "2027-06-20T14:00:00Z", "timeZone": "Europe/Lisbon", "location": "Algarve International Circuit, Portimão, Portugal", "url": "https://www.formula1.com/en/racing/2027/portugal"},
    {"round": 10, "name": "British Grand Prix", "weekend": "2-4 Jul", "raceStartUtc": "2027-07-04T14:00:00Z", "timeZone": "Europe/London", "location": "Silverstone Circuit, Silverstone, United Kingdom", "url": "https://www.formula1.com/en/racing/2027/great-britain"},
    {"round": 11, "name": "Austrian Grand Prix", "weekend": "9-11 Jul", "raceStartUtc": "2027-07-11T13:00:00Z", "timeZone": "Europe/Vienna", "location": "Red Bull Ring, Spielberg, Austria", "url": "https://www.formula1.com/en/racing/2027/austria"},
    {"round": 12, "name": "Belgian Grand Prix", "weekend": "23-25 Jul", "raceStartUtc": "2027-07-25T13:00:00Z", "timeZone": "Europe/Brussels", "location": "Circuit de Spa-Francorchamps, Stavelot, Belgium", "url": "https://www.formula1.com/en/racing/2027/belgium"},
    {"round": 13, "name": "Hungarian Grand Prix", "weekend": "30 Jul-1 Aug", "raceStartUtc": "2027-08-01T13:00:00Z", "timeZone": "Europe/Budapest", "location": "Hungaroring, Mogyoród, Hungary", "url": "https://www.formula1.com/en/racing/2027/hungary"},
    {"round": 14, "name": "Italian Grand Prix", "weekend": "3-5 Sep", "raceStartUtc": "2027-09-05T13:00:00Z", "timeZone": "Europe/Rome", "location": "Autodromo Nazionale Monza, Monza, Italy", "url": "https://www.formula1.com/en/racing/2027/italy"},
    {"round": 15, "name": "Spanish Grand Prix", "weekend": "10-12 Sep", "raceStartUtc": "2027-09-12T13:00:00Z", "timeZone": "Europe/Madrid", "location": "Madring, Madrid, Spain", "url": "https://www.formula1.com/en/racing/2027/spain"},
    {"round": 16, "name": "Azerbaijan Grand Prix", "weekend": "24-26 Sep", "raceStartUtc": "2027-09-26T11:00:00Z", "timeZone": "Asia/Baku", "location": "Baku City Circuit, Baku, Azerbaijan", "url": "https://www.formula1.com/en/racing/2027/azerbaijan"},
    {"round": 17, "name": "Turkish Grand Prix", "weekend": "1-3 Oct", "raceStartUtc": "2027-10-03T12:00:00Z", "timeZone": "Europe/Istanbul", "location": "Istanbul Park, Istanbul, Türkiye", "url": "https://www.formula1.com/en/racing/2027/turkey"},
    {"round": 18, "name": "Singapore Grand Prix", "weekend": "8-10 Oct", "raceStartUtc": "2027-10-10T12:00:00Z", "timeZone": "Asia/Singapore", "location": "Marina Bay Street Circuit, Singapore", "url": "https://www.formula1.com/en/racing/2027/singapore"},
    {"round": 19, "name": "United States Grand Prix", "weekend": "22-24 Oct", "raceStartUtc": "2027-10-24T20:00:00Z", "timeZone": "America/Chicago", "location": "Circuit of The Americas, Austin, Texas, USA", "url": "https://www.formula1.com/en/racing/2027/united-states"},
    {"round": 20, "name": "Mexico City Grand Prix", "weekend": "29-31 Oct", "raceStartUtc": "2027-10-31T20:00:00Z", "timeZone": "America/Mexico_City", "location": "Autódromo Hermanos Rodríguez, Mexico City, Mexico", "url": "https://www.formula1.com/en/racing/2027/mexico"},
    {"round": 21, "name": "São Paulo Grand Prix", "weekend": "5-7 Nov", "raceStartUtc": "2027-11-07T17:00:00Z", "timeZone": "America/Sao_Paulo", "location": "Autódromo José Carlos Pace (Interlagos), São Paulo, Brazil", "url": "https://www.formula1.com/en/racing/2027/brazil"},
    {"round": 22, "name": "Las Vegas Grand Prix", "weekend": "18-20 Nov", "raceStartUtc": "2027-11-21T04:00:00Z", "timeZone": "America/Los_Angeles", "location": "Las Vegas Strip Circuit, Las Vegas, Nevada, USA", "url": "https://www.formula1.com/en/racing/2027/las-vegas"},
    {"round": 23, "name": "Qatar Grand Prix", "weekend": "3-5 Dec", "raceStartUtc": "2027-12-05T16:00:00Z", "timeZone": "Asia/Qatar", "location": "Lusail International Circuit, Lusail, Qatar", "url": "https://www.formula1.com/en/racing/2027/qatar"},
    {"round": 24, "name": "Abu Dhabi Grand Prix", "weekend": "10-12 Dec", "raceStartUtc": "2027-12-12T13:00:00Z", "timeZone": "Asia/Dubai", "location": "Yas Marina Circuit, Abu Dhabi, United Arab Emirates", "url": "https://www.formula1.com/en/racing/2027/united-arab-emirates"},
]

CALENDAR_CIRCUIT_IDS = {
    1: "bahrain",
    2: "jeddah",
    3: "albert_park",
    4: "suzuka",
    5: "shanghai",
    6: "miami",
    7: "villeneuve",
    8: "monaco",
    9: "portimao",
    10: "silverstone",
    11: "red_bull_ring",
    12: "spa",
    13: "hungaroring",
    14: "monza",
    15: "madring",
    16: "baku",
    17: "istanbul",
    18: "marina_bay",
    19: "americas",
    20: "rodriguez",
    21: "interlagos",
    22: "vegas",
    23: "losail",
    24: "yas_marina",
}

# The generated single-page app. Python replaces the data placeholders before saving it.
APP_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Beyond the Grid</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #101114;
      --panel: #1b1d22;
      --muted: #a4a6ad;
      --red: #f04438;
      --red-text: #ff6961;
      --red-button: #b52a22;
      --white: #f5f5f5;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background-color: var(--bg);
      /* The first layer darkens the local circuit photo so the text stays readable. */
      background-image:
        linear-gradient(rgba(16, 17, 20, .70), rgba(16, 17, 20, .84)),
        url("formula1-car.jpg");
      background-position: center, center 40%;
      background-size: cover, cover;
      background-repeat: no-repeat, no-repeat;
      background-attachment: fixed, fixed;
      color: var(--white);
      font: 16px/1.5 system-ui, sans-serif;
    }
    header, main { width: min(1050px, 92%); margin: auto; }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 22px 0;
      border-bottom: 1px solid #303137;
    }
    .brand { font-weight: 900; letter-spacing: .04em; }
    .brand span { color: var(--red-text); }
    .badge {
      color: var(--red-text);
      font-size: .75rem;
      font-weight: 800;
      letter-spacing: .12em;
      text-transform: uppercase;
    }
    .hero { padding: 56px 0 34px; }
    h1 { font-size: clamp(2.5rem, 8vw, 5rem); line-height: .98; margin: 12px 0; }
    h1 span { color: var(--red-text); }
    p { color: var(--muted); }
    .tabs { display: flex; flex-wrap: wrap; gap: 10px; margin: 20px 0; }
    button {
      border: 1px solid #3a3b42;
      border-radius: 6px;
      padding: 10px 15px;
      background: var(--panel);
      color: var(--white);
      cursor: pointer;
      font: inherit;
    }
    button[aria-pressed="true"], button:hover {
      border-color: var(--red-button);
      background: var(--red-button);
    }
    .card {
      background: var(--panel);
      border: 1px solid #303137;
      border-radius: 10px;
      padding: 24px;
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; }
    .stat { color: var(--muted); font-size: .9rem; }
    .stat strong { display: block; color: var(--white); font-size: 1.25rem; }
    .gossip-updated {
      grid-column: 1 / -1;
      margin: 0;
      color: #ffe08a;
      font-size: .9rem;
    }
    .gossip-newsletter {
      grid-column: 1 / -1;
      width: min(100%, 900px);
      margin: 0 auto;
      overflow: hidden;
      border: 1px solid #c7c0b4;
      border-radius: 8px;
      background: #f3efe6;
      color: #1c2024;
    }
    .gossip-masthead {
      padding: 20px 24px 16px;
      border-bottom: 4px double #7a746b;
      background: #f3efe6;
    }
    .gossip-masthead-label {
      margin: 0;
      color: #8d1b25;
      font-size: .72rem;
      font-weight: 900;
      letter-spacing: .16em;
      text-transform: uppercase;
    }
    .gossip-masthead h2 {
      margin: 6px 0 0;
      color: #1c2024;
      font-family: Georgia, serif;
      font-size: clamp(1.7rem, 5vw, 2.4rem);
      line-height: 1.05;
    }
    .gossip-stories {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr));
      gap: 1px;
      background: #c7c0b4;
    }
    .gossip-card {
      display: flex;
      min-width: 0;
      flex-direction: column;
      gap: 12px;
      padding: 20px;
      background: #f3efe6;
      color: #1c2024;
    }
    .gossip-card--lead {
      grid-column: 1 / -1;
      padding: 24px;
      border-left: 5px solid var(--red);
    }
    .gossip-card:last-child:nth-child(even) { grid-column: 1 / -1; }
    .gossip-card-meta {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      color: #8d1b25;
      font-size: .72rem;
      font-weight: 800;
      letter-spacing: .12em;
      text-transform: uppercase;
    }
    .gossip-card h3 {
      margin: 0;
      color: #1c2024;
      font-family: Georgia, serif;
      font-size: clamp(1.15rem, 3vw, 1.55rem);
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    .gossip-card--lead h3 { font-size: clamp(1.5rem, 4vw, 2.25rem); }
    .gossip-card-link {
      align-self: flex-start;
      margin-top: auto;
      color: #8d1b25;
      font-weight: 800;
      text-decoration: underline;
      text-underline-offset: .2em;
    }
    .gossip-card-link:hover { color: #5f1017; }
    .gossip-empty-state {
      grid-column: 1 / -1;
      margin: 0;
      padding: 20px 24px;
      background: #f3efe6;
      color: #1c2024;
    }
    .accent { border-left: 4px solid var(--red); }
    .calendar-intro { grid-column: 1 / -1; margin: 0 0 4px; }
    .content-card h2 { margin: 10px 0; }
    .content-card p { margin: 8px 0; }
    .content-card a, .calendar-intro a { color: var(--red-text); }
    .recent-winners {
      margin-top: 16px;
      padding-top: 12px;
      border-top: 1px solid #3a3b42;
    }
    .recent-winners h3 { margin: 0 0 6px; font-size: .95rem; }
    .recent-winners ol { margin: 0; padding-left: 1.4rem; }
    .recent-winners li { padding: 3px 0; overflow-wrap: anywhere; }
    .recent-winners-note { color: var(--muted); font-size: .8rem; }
    .driver-photo {
      width: 100%;
      aspect-ratio: 4 / 5;
      object-fit: cover;
      object-position: center top;
      border-radius: 6px;
    }
    .driver-card {
      display: flex;
      flex-direction: column;
      align-items: stretch;
    }
    .driver-card-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 12px;
    }
    .driver-card.champion {
      border-color: #d6ad45;
      background: linear-gradient(145deg, #332b17, var(--panel) 62%);
      box-shadow: 0 0 0 1px rgba(214, 173, 69, .35);
    }
    .champion-trophy {
      padding: 4px 10px;
      border: 1px solid #d6ad45;
      border-radius: 999px;
      background: #4a3b18;
      color: #ffe08a;
      font-weight: 800;
      white-space: nowrap;
    }
    .driver-card h2 { min-height: 3em; }
    .driver-stats {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
      margin: 12px 0;
    }
    .driver-stats div {
      padding: 8px 4px;
      border-radius: 6px;
      background: #25272d;
      text-align: center;
    }
    .driver-stats dt { color: var(--muted); font-size: .72rem; }
    .driver-stats dd { margin: 2px 0 0; font-size: 1.2rem; font-weight: 800; }
    .standings-section {
      position: relative;
      left: 50%;
      width: calc(100vw - 32px);
      transform: translateX(-50%);
    }
    .table-scroll { overflow-x: auto; }
    .standings-table {
      width: 100%;
      table-layout: fixed;
      border-collapse: collapse;
    }
    .standings-table caption {
      padding: 0 0 14px;
      color: var(--white);
      font-size: 1.2rem;
      font-weight: 800;
      text-align: left;
    }
    .standings-table th, .standings-table td {
      padding: 12px;
      border-bottom: 1px solid #3a3b42;
      text-align: left;
      overflow-wrap: anywhere;
    }
    .standings-table th:first-child, .standings-table td:first-child { width: 14%; }
    .standings-table th:nth-child(2), .standings-table td:nth-child(2) { width: 30%; }
    .standings-table th:nth-child(3), .standings-table td:nth-child(3) { width: 36%; }
    .standings-table th:last-child, .standings-table td:last-child { width: 20%; }
    .standings-table th:last-child, .standings-table td:last-child { text-align: right; }
    .driver-speed-table th:first-child, .driver-speed-table td:first-child { width: 8%; }
    .driver-speed-table th:nth-child(2), .driver-speed-table td:nth-child(2) { width: 24%; }
    .driver-speed-table th:nth-child(3), .driver-speed-table td:nth-child(3) { width: 22%; }
    .driver-speed-table th:nth-child(4), .driver-speed-table td:nth-child(4) { width: 26%; }
    .driver-speed-table th:last-child, .driver-speed-table td:last-child { width: 20%; }
    .constructors-table th:nth-child(2), .constructors-table td:nth-child(2) { width: 64%; }
    .constructor-name {
      display: inline-flex;
      align-items: center;
      gap: 10px;
    }
    .constructor-logo {
      width: 48px;
      height: 28px;
      object-fit: contain;
      flex: 0 0 auto;
    }
    .national-flag {
      display: inline-block;
      width: 24px;
      height: 16px;
      margin-right: .5em;
      border: 1px solid #c4cbd2;
      object-fit: cover;
      vertical-align: middle;
    }
    .standings-table tbody tr:first-child { color: #ffe08a; font-weight: 800; }
    .standings-table tbody tr:hover { background: #25272d; }
    .circuit-map {
      width: 100%;
      aspect-ratio: 16 / 10;
      object-fit: contain;
      border-radius: 6px;
      margin-bottom: 14px;
      background: #f5f5f5;
      padding: 10px;
    }
    .photo-credit { font-size: .8rem; }
    footer { width: min(1050px, 92%); margin: 45px auto 24px; color: var(--muted); font-size: .85rem; }
  </style>
</head>
<body>
  <!-- Branding shared by every dashboard section. -->
  <header>
    <div class="brand">BEYOND <span>THE GRID</span></div>
    <div class="badge">Your F1 companion</div>
  </header>

  <!-- Main heading and the section buttons stay visible while the content changes. -->
  <main>
    <section class="hero">
      <h1>Beyond<br><span>The Grid</span></h1>
      <p>Explore the strategy, circuits, and stories behind every race.</p>
    </section>

    <!-- Each button selects a section rendered into this region. -->
    <nav class="tabs" aria-label="Dashboard sections">
      <button data-section="calendar" aria-pressed="true">2027 calendar</button>
      <button data-section="drivers" aria-pressed="false">Drivers</button>
      <button data-section="standings" aria-pressed="false">2026 standings</button>
      <button data-section="constructor-standings" aria-pressed="false">2026 Constructor standings</button>
      <button data-section="driver-speed" aria-pressed="false">2026 driver average speed</button>
      <button data-section="gossip" aria-pressed="false">Gossip</button>
      <button data-section="news" aria-pressed="false">F1 news</button>
      <button data-section="sources" aria-pressed="false">Sources</button>
    </nav>

    <section id="content" aria-live="polite"></section>
  </main>

  <footer>
    This independent fan concept is not affiliated with or endorsed by Formula 1.
  </footer>

  <script>
    // Python embeds the latest headlines here when it generates or refreshes the app.
    const f1News = __F1_NEWS_JSON__;
    const gossipCheckedAt = __GOSSIP_CHECKED_AT_JSON__;
    const calendarEvents = __CALENDAR_JSON__;
    const calendarWinnersByRound = __CALENDAR_RECENT_WINNERS_JSON__;
    const driverProfiles = __DRIVER_PROFILES_JSON__;
    const driverStats = __DRIVER_STATS_2026_JSON__;
    const driverStandings = __DRIVER_STANDINGS_2026_JSON__;
    const constructorStandings = __CONSTRUCTOR_STANDINGS_2026_JSON__;
    const driverSpeedAverages = __DRIVER_SPEED_AVERAGES_2026_JSON__;
    const circuitMaps = {
      1: "2027tracksakhirdetailed",
      2: "2027trackjeddahdetailed",
      3: "2027trackmelbournedetailed",
      4: "2027tracksuzukadetailed",
      5: "2027trackshanghaidetailed",
      6: "2027trackmiamidetailed",
      7: "2027trackmontrealdetailed",
      8: "2027trackmontecarlodetailed",
      9: "2027trackalgarveinternationalcircuitdetailed",
      10: "2027tracksilverstonedetailed",
      11: "2027trackspielbergdetailed",
      12: "2027trackspafrancorchampsdetailed",
      13: "2027trackhungaroringdetailed",
      14: "2027trackmonzadetailed",
      15: "2027trackmadringdetailed",
      16: "2027trackbakudetailed",
      17: "2027trackistanbuldetailed",
      18: "2027tracksingaporedetailed",
      19: "2027trackaustindetailed",
      20: "2027trackmexicocitydetailed",
      21: "2027trackinterlagosdetailed",
      22: "2027tracklasvegasdetailed",
      23: "2027tracklusaildetailed",
      24: "2027trackyasmarinadetailed"
    };

    const content = document.querySelector("#content");
    const buttons = document.querySelectorAll("[data-section]");

    // Shared DOM helpers keep every section's cards and links consistent.
    function createGrid(...items) {
      const grid = document.createElement("div");
      grid.className = "grid";
      grid.append(...items);
      return grid;
    }

    function createExternalLink(url, label) {
      const link = document.createElement("a");
      link.href = url;
      link.textContent = label;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      return link;
    }

    function createCard(badgeText, titleText, details, url, linkText) {
      const card = document.createElement("article");
      card.className = "card accent content-card";

      const badge = document.createElement("div");
      badge.className = "badge";
      badge.textContent = badgeText;

      const title = document.createElement("h2");
      title.textContent = titleText;
      card.append(badge, title);

      details.forEach(detail => {
        const paragraph = document.createElement("p");
        paragraph.textContent = detail;
        card.append(paragraph);
      });

      if (url) {
        const link = createExternalLink(url, linkText);
        link.setAttribute("aria-label", `${linkText}: ${titleText}`);
        card.append(link);
      }
      return card;
    }

    function createSourceCard({ badge, title, details, url, linkText, additionalLinks = [] }) {
      const card = createCard(badge, title, details, url, linkText);
      additionalLinks.forEach(({ url, label }) => {
        card.append(createExternalLink(url, label));
      });
      return card;
    }

    function createStandingsSection({
      introText,
      sourceUrl,
      sourceLabel,
      captionText,
      headers,
      rows,
      tableClass = ""
    }) {
      const wrapper = document.createElement("section");
      wrapper.className = "standings-section";

      const intro = document.createElement("p");
      intro.className = "calendar-intro";
      intro.append(introText, createExternalLink(sourceUrl, sourceLabel));
      wrapper.append(intro);

      const tableContainer = document.createElement("div");
      tableContainer.className = "card table-scroll";
      const table = document.createElement("table");
      table.className = `standings-table ${tableClass}`.trim();

      const caption = document.createElement("caption");
      caption.textContent = captionText;
      table.append(caption);

      const header = document.createElement("thead");
      const headerRow = document.createElement("tr");
      headers.forEach(label => {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        headerRow.append(cell);
      });
      header.append(headerRow);
      table.append(header);

      const body = document.createElement("tbody");
      rows.forEach(values => {
        const row = document.createElement("tr");
        values.forEach((value, index) => {
          const cell = document.createElement(index === 0 ? "th" : "td");
          if (index === 0) {
            cell.scope = "row";
          }
          if (value instanceof Node) {
            cell.append(value);
          } else {
            cell.textContent = String(value);
          }
          row.append(cell);
        });
        body.append(row);
      });
      table.append(body);
      tableContainer.append(table);
      wrapper.append(tableContainer);
      return wrapper;
    }

    // Format F1's UTC race timestamp in the time zone of its circuit.
    function formatLocalRaceStart(event) {
      return new Intl.DateTimeFormat("en-GB", {
        weekday: "short",
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
        timeZone: event.timeZone,
        timeZoneName: "short"
      }).format(new Date(event.raceStartUtc));
    }

    // Build calendar cards from the official race data embedded by Python.
    function renderCalendar() {
      const wrapper = createGrid();

      const intro = document.createElement("p");
      intro.className = "calendar-intro";
      intro.append("Dates and race starts follow the published 2027 F1 schedule. Times are shown in circuit-local time; schedules can change. Each card also lists up to three recent Grand Prix winners at that circuit, with year, driver, and team. ");
      intro.append(createExternalLink(
        "https://www.formula1.com/en/racing/2027",
        "Official calendar"
      ));
      wrapper.append(intro);

      calendarEvents.forEach(event => {
        const card = createCard(
          `Round ${event.round}`,
          event.name,
          [
            `Weekend: ${event.weekend} 2027`,
            `Race start: ${formatLocalRaceStart(event)}`,
            `Location: ${event.location}`
          ],
          event.url,
          "Event details"
        );
        const winners = calendarWinnersByRound[event.round];
        if (!Array.isArray(winners)) {
          throw new Error(`Missing winner history for calendar round ${event.round}`);
        }
        const winnerHistory = document.createElement("section");
        winnerHistory.className = "recent-winners";
        const winnerHeading = document.createElement("h3");
        winnerHeading.textContent = "Recent winners at this track";
        winnerHistory.append(winnerHeading);
        if (winners.length > 0) {
          const winnerList = document.createElement("ol");
          winners.forEach(winner => {
            const item = document.createElement("li");
            item.textContent = `${winner.year} — ${winner.driverName} — ${winner.teamName}`;
            winnerList.append(item);
          });
          winnerHistory.append(winnerList);
          if (winners.length < 3) {
            const note = document.createElement("p");
            note.className = "recent-winners-note";
            note.textContent = `Only ${winners.length} historical winner${winners.length === 1 ? "" : "s"} recorded at this circuit.`;
            winnerHistory.append(note);
          }
        } else {
          const note = document.createElement("p");
          note.className = "recent-winners-note";
          note.textContent = "No historical Grand Prix winners recorded at this circuit.";
          winnerHistory.append(note);
        }
        card.append(winnerHistory);
        if (circuitMaps[event.round]) {
          const map = document.createElement("img");
          map.className = "circuit-map";
          map.src = `https://media.formula1.com/image/upload/c_fit,h_704/q_auto/v1740000001/common/f1/2027/track/${circuitMaps[event.round]}.webp`;
          map.alt = `Circuit map for ${event.location}`;
          map.loading = "lazy";
          card.prepend(map);
        }
        wrapper.append(card);
      });

      return wrapper;
    }

    function renderDrivers() {
      const wrapper = createGrid();
      const intro = document.createElement("p");
      intro.className = "calendar-intro";
      intro.append(
        "2026 Formula 1 driver line-up and race stats. Finishes count classified race results; DNFs are excluded. ",
        createExternalLink(
          "https://www.formula1.com/en/results/2026/drivers",
          "Official 2026 driver results"
        )
      );
      wrapper.append(intro);

      driverProfiles.forEach(driver => {
        const card = document.createElement("article");
        card.className = "card accent content-card driver-card";
        const cardHeader = document.createElement("div");
        cardHeader.className = "driver-card-header";

        const image = document.createElement("img");
        image.className = "driver-photo";
        image.src = driver.photo.replace("c_lfill,w_440", "c_fill,w_440,h_550,g_face");
        image.alt = driver.photoAlt;
        image.loading = "lazy";

        const badge = document.createElement("div");
        badge.className = "badge";
        badge.textContent = driver.team;
        cardHeader.append(badge);

        if (driver.name === "Kimi Antonelli") {
          card.classList.add("champion");
          const trophy = document.createElement("span");
          trophy.className = "champion-trophy";
          trophy.setAttribute("role", "img");
          trophy.setAttribute("aria-label", "2026 championship position 1");
          trophy.textContent = "🏆 1";
          cardHeader.append(trophy);
        }

        const title = document.createElement("h2");
        title.textContent = driver.name;

        const stats = driverStats[driver.name];
        const statsList = document.createElement("dl");
        statsList.className = "driver-stats";
        [
          ["Appearances", stats.appearances],
          ["Finishes", stats.finishes],
          ["Wins", stats.wins]
        ].forEach(([label, value]) => {
          const item = document.createElement("div");
          const term = document.createElement("dt");
          term.textContent = label;
          const description = document.createElement("dd");
          description.textContent = value;
          item.append(term, description);
          statsList.append(item);
        });

        const profileLink = createExternalLink(driver.profileUrl, "Official driver profile");
        card.append(cardHeader, image, title, statsList, profileLink);
        wrapper.append(card);
      });

      return wrapper;
    }

    function renderStandings() {
      const rows = driverStandings.map(result => {
        const flag = document.createElement("span");
        const flagImage = document.createElement("img");
        flagImage.className = "national-flag";
        flagImage.src = `https://flagcdn.com/w40/${result.countryCode}.png`;
        flagImage.alt = `${result.nationality} flag`;
        flagImage.width = 24;
        flagImage.height = 16;
        flagImage.loading = "lazy";
        flag.append(flagImage, document.createTextNode(result.name));
        return [result.position, flag, result.team, result.points];
      });

      return createStandingsSection({
        introText: "Final 2026 Drivers' Championship standings and points. ",
        sourceUrl: "https://www.formula1.com/en/results/2026/drivers",
        sourceLabel: "Official standings",
        captionText: "2026 Drivers' Championship — final standings",
        headers: ["Position", "Driver", "Team", "Points"],
        rows
      });
    }

    function renderConstructorStandings() {
      const rows = constructorStandings.map(result => {
        const name = document.createElement("span");
        name.className = "constructor-name";
        const logo = document.createElement("img");
        logo.className = "constructor-logo";
        logo.src = result.logo;
        logo.alt = `${result.name} logo`;
        logo.width = 48;
        logo.height = 28;
        logo.loading = "lazy";
        name.append(logo, document.createTextNode(result.name));
        return [result.position, name, result.points];
      });

      return createStandingsSection({
        introText: "2026 Constructors' Championship standings and points. ",
        sourceUrl: "https://www.formula1.com/en/results/2026/team",
        sourceLabel: "Official constructor standings",
        captionText: "2026 Constructors' Championship standings",
        headers: ["Position", "Constructor", "Points"],
        rows,
        tableClass: "constructors-table"
      });
    }

    function renderDriverSpeed() {
      const rows = driverSpeedAverages.map((result, index) => [
        index + 1,
        result.name,
        result.team,
        `${result.averageSpeed.toFixed(1)} km/h`,
        result.readingCount
      ]);

      return createStandingsSection({
        introText: "Mean speed-trap readings from completed 2026 Grand Prix and Sprint laps. Cancelled sessions, pit-out laps, incomplete laps, and missing readings are excluded. ",
        sourceUrl: "https://openf1.org",
        sourceLabel: "OpenF1 data",
        captionText: "2026 average speed-trap speed by driver",
        headers: ["Position", "Driver", "Team", "Average speed (km/h)", "Readings"],
        rows,
        tableClass: "driver-speed-table"
      });
    }

    function renderSources() {
      const sources = [
        {
          badge: "Background image",
          title: "Formula One car by Mac Edmunds",
          details: ["Via Wikimedia Commons. Cropped and darkened with an overlay."],
          url: "https://commons.wikimedia.org/wiki/File:APEX_MOVIE_F1CAR.jpg",
          linkText: "View image source",
          additionalLinks: [{
            url: "https://creativecommons.org/licenses/by-sa/4.0/",
            label: "CC BY-SA 4.0 license"
          }]
        },
        {
          badge: "Driver portrait",
          title: "Max Verstappen by Steffen Prößdorf",
          details: ["Portrait from the 2024 Dutch Grand Prix, via Wikimedia Commons."],
          url: "https://commons.wikimedia.org/wiki/File:2024-08-25_Motorsport,_Formel_1,_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3973_by_Stepro_(portrait_cropped).jpg",
          linkText: "View image source",
          additionalLinks: [{
            url: "https://creativecommons.org/licenses/by-sa/4.0/",
            label: "CC BY-SA 4.0 license"
          }]
        },
        {
          badge: "News",
          title: "Formula1.com",
          details: ["Headlines are fetched when the app is generated or refreshed. The Gossip section filters these official headlines."],
          url: "https://www.f1.com/en/latest",
          linkText: "Visit official F1 news"
        },
        {
          badge: "Speed data",
          title: "OpenF1",
          details: ["2026 session, driver, and lap data are used to calculate each driver's mean speed-trap speed. The displayed value is not a full-lap average."],
          url: "https://openf1.org",
          linkText: "Visit OpenF1"
        },
        {
          badge: "Race results",
          title: "Jolpica F1 API",
          details: ["Historical Grand Prix winners are shown on the 2027 calendar with each race year, driver, and team."],
          url: "https://api.jolpi.ca",
          linkText: "Visit Jolpi API"
        }
      ];

      return createGrid(...sources.map(createSourceCard));
    }

    function createHeadlineCards(items, linkText) {
      return items.map(item => createCard(
        "Formula1.com",
        item.title,
        [],
        item.url,
        linkText
      ));
    }

    function createGossipCard(item, index, total) {
      const card = document.createElement("article");
      card.className = index === 0 ? "gossip-card gossip-card--lead" : "gossip-card";

      const meta = document.createElement("div");
      meta.className = "gossip-card-meta";
      const category = document.createElement("span");
      category.textContent = index === 0 ? "Lead story" : "Paddock note";
      const number = document.createElement("span");
      number.textContent = `${String(index + 1).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;
      meta.append(category, number);

      const title = document.createElement("h3");
      title.textContent = item.title;
      const link = createExternalLink(item.url, "Read full story");
      link.className = "gossip-card-link";
      link.setAttribute("aria-label", `Read full story: ${item.title}`);
      card.append(meta, title, link);
      return card;
    }

    function createGossipNewsletter(stories) {
      const newsletter = document.createElement("section");
      newsletter.className = "gossip-newsletter";
      newsletter.setAttribute("aria-labelledby", "gossip-newsletter-title");

      const masthead = document.createElement("div");
      masthead.className = "gossip-masthead";
      const label = document.createElement("p");
      label.className = "gossip-masthead-label";
      label.textContent = "Beyond the Grid / Gossip newsletter";
      const title = document.createElement("h2");
      title.id = "gossip-newsletter-title";
      title.textContent = "The Paddock Dispatch";
      masthead.append(label, title);

      const storyList = document.createElement("div");
      storyList.className = "gossip-stories";
      if (stories.length === 0) {
        const emptyState = document.createElement("p");
        emptyState.className = "gossip-empty-state";
        emptyState.textContent = "No matching stories were found among the latest official F1 headlines.";
        storyList.append(emptyState);
      } else {
        storyList.append(...stories.map((story, index) =>
          createGossipCard(story, index, stories.length)
        ));
      }

      newsletter.append(masthead, storyList);
      return newsletter;
    }

    // Create news cards with text nodes so headline text is not interpreted as HTML.
    function renderNews() {
      return createGrid(...createHeadlineCards(f1News, "Read article"));
    }

    function renderGossip() {
      const wrapper = createGrid();
      const intro = document.createElement("p");
      intro.className = "calendar-intro";
      intro.textContent = "Official Formula1.com headlines about team changes, contracts, and paddock speculation.";
      const lastChecked = document.createElement("p");
      lastChecked.className = "gossip-updated";
      lastChecked.append(document.createTextNode("Gossip last checked: "));
      const checkedTime = document.createElement("time");
      checkedTime.dateTime = gossipCheckedAt;
      checkedTime.textContent = new Intl.DateTimeFormat(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        timeZoneName: "short"
      }).format(new Date(gossipCheckedAt));
      lastChecked.append(checkedTime);
      wrapper.append(intro, lastChecked);

      const gossipPattern = /rumou?rs?|speculat\\w*|contract\\w*|transfer\\w*|line.?up|team principal|resign\\w*|retir\\w*|switch|sign(?:ed|ing)? with|move to|seat|linked to|talks (?:with|to)|future of/i;
      const stories = f1News.filter(item => gossipPattern.test(item.title));
      wrapper.append(createGossipNewsletter(stories));
      return wrapper;
    }

    const sectionRenderers = {
      calendar: renderCalendar,
      drivers: renderDrivers,
      standings: renderStandings,
      "constructor-standings": renderConstructorStandings,
      "driver-speed": renderDriverSpeed,
      gossip: renderGossip,
      news: renderNews,
      sources: renderSources
    };

    // Replace the visible section and update which navigation button is selected.
    function showSection(name) {
      const renderSection = sectionRenderers[name];
      if (!renderSection) {
        throw new Error(`Unknown dashboard section: ${name}`);
      }

      content.replaceChildren(renderSection());
      buttons.forEach(button => {
        button.setAttribute("aria-pressed", String(button.dataset.section === name));
      });
    }

    buttons.forEach(button => {
      button.addEventListener("click", () => showSection(button.dataset.section));
    });

    // Open the 2027 calendar by default.
    showSection("calendar");
  </script>
</body>
</html>
"""


# Collect official F1 article links and the text nested inside each link.
class F1NewsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.articles: List[Dict[str, str]] = []
        self.current_article: Optional[Dict[str, Any]] = None

    def handle_starttag(
        self,
        tag: str,
        attrs: List[Tuple[str, Optional[str]]]
    ) -> None:
        attributes = dict(attrs)
        href = attributes.get("href") or ""
        # Ignore other links on the page; only keep links to F1's latest articles.
        if tag == "a" and href.startswith("/en/latest/article/") and self.current_article is None:
            self.current_article = {"href": href, "title_parts": []}

    def handle_data(self, data: str) -> None:
        if self.current_article is not None:
            self.current_article["title_parts"].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self.current_article is not None:
            # Join text split across nested HTML elements into one readable headline.
            title = " ".join(" ".join(self.current_article["title_parts"]).split())
            href = self.current_article["href"]
            if title:
                self.articles.append({
                    "title": title,
                    "url": f"https://www.formula1.com{href}",
                })
            self.current_article = None


def fetch_url_bytes(url: str, timeout: int) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    LOGGER.debug("Requesting %s", url)
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read()
    except OSError:
        LOGGER.exception("Failed to fetch %s", url)
        raise

    LOGGER.debug("Received %d bytes from %s", len(data), url)
    return data


def fetch_openf1_records(
    endpoint: str,
    params: List[Tuple[str, str]]
) -> List[Dict[str, Any]]:
    query = urlencode(params)
    url = f"{OPENF1_API_BASE_URL}/{endpoint}?{query}"
    payload = json.loads(fetch_url_bytes(url, timeout=60).decode("utf-8"))
    if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
        raise RuntimeError(f"OpenF1 returned invalid data for {endpoint}.")
    return payload


def fetch_jolpi_winner_races() -> List[Dict[str, Any]]:
    races: List[Dict[str, Any]] = []
    offset = 0
    expected_total: Optional[int] = None
    page_count = 0

    while expected_total is None or offset < expected_total:
        query = urlencode([
            ("limit", str(JOLPI_RESULTS_PAGE_SIZE)),
            ("offset", str(offset)),
        ])
        url = f"{JOLPI_API_BASE_URL}/results/1.json?{query}"
        payload = json.loads(fetch_url_bytes(url, timeout=60).decode("utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("MRData"), dict):
            raise RuntimeError("Jolpi returned an invalid winner-results response.")

        metadata = payload["MRData"]
        try:
            page_offset = int(metadata["offset"])
            page_limit = int(metadata["limit"])
            page_total = int(metadata["total"])
            page_races = metadata["RaceTable"]["Races"]
        except (KeyError, TypeError, ValueError) as error:
            raise RuntimeError("Jolpi returned incomplete winner-results metadata.") from error

        if page_offset != offset or page_limit <= 0:
            raise RuntimeError(f"Jolpi returned invalid pagination metadata at offset {offset}.")
        if expected_total is not None and page_total != expected_total:
            raise RuntimeError("Jolpi winner-results total changed during pagination.")
        expected_total = page_total
        if not isinstance(page_races, list) or not all(isinstance(race, dict) for race in page_races):
            raise RuntimeError("Jolpi returned an invalid race-results page.")
        if not page_races and offset < expected_total:
            raise RuntimeError(f"Jolpi returned an empty winner-results page at offset {offset}.")

        races.extend(page_races)
        offset += page_limit
        page_count += 1

    LOGGER.info("Fetched %d Jolpi race records across %d pages", len(races), page_count)
    return races


def build_calendar_recent_winners(
    races: List[Dict[str, Any]],
    current_year: Optional[int] = None
) -> Dict[int, List[Dict[str, Any]]]:
    if current_year is None:
        current_year = datetime.now(timezone.utc).year

    round_by_circuit = {
        circuit_id: round_number
        for round_number, circuit_id in CALENDAR_CIRCUIT_IDS.items()
    }
    winners_by_round: Dict[int, List[Tuple[int, int, Dict[str, Any]]]] = {
        event["round"]: []
        for event in CALENDAR_EVENTS
    }

    for race in races:
        season = int(race["season"])
        if season > current_year:
            continue
        round_number = round_by_circuit.get(race["Circuit"]["circuitId"])
        if round_number is None:
            continue
        results = race.get("Results", [])
        if not results:
            continue
        winner = results[0]
        driver = winner["Driver"]
        winners_by_round[round_number].append((
            season,
            int(race["round"]),
            {
                "year": season,
                "driverName": f"{driver['givenName']} {driver['familyName']}",
                "teamName": winner["Constructor"]["name"],
            },
        ))

    return {
        round_number: [
            winner
            for _, _, winner in sorted(
                circuit_winners,
                key=lambda entry: (entry[0], entry[1]),
                reverse=True,
            )[:3]
        ]
        for round_number, circuit_winners in winners_by_round.items()
    }


def calculate_driver_average_speeds(
    sessions: List[Dict[str, Any]],
    drivers: List[Dict[str, Any]],
    laps: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    session_ranks = {
        session["session_key"]: rank
        for rank, session in enumerate(sessions)
    }
    drivers_by_session_number = {
        (driver["session_key"], driver["driver_number"]): {
            "name": f"{driver['first_name']} {driver['last_name']}",
            "team": driver["team_name"],
        }
        for driver in drivers
    }
    aggregates: Dict[Tuple[int, str], Dict[str, Any]] = {}
    missing_driver_data = set()

    for lap in laps:
        session_key = lap.get("session_key")
        if session_key not in session_ranks or lap.get("is_pit_out_lap") is True:
            continue
        lap_duration = lap.get("lap_duration")
        if (
            isinstance(lap_duration, bool)
            or not isinstance(lap_duration, (int, float))
            or not math.isfinite(lap_duration)
            or lap_duration <= 0
        ):
            continue

        speed = lap.get("st_speed")
        if (
            isinstance(speed, bool)
            or not isinstance(speed, (int, float))
            or not math.isfinite(speed)
            or speed <= 0
        ):
            continue

        driver_key = (session_key, lap.get("driver_number"))
        driver = drivers_by_session_number.get(driver_key)
        if driver is None:
            missing_driver_data.add(driver_key)
            continue

        driver_number = lap["driver_number"]
        normalized_name = (
            unicodedata.normalize("NFKD", driver["name"])
            .encode("ascii", "ignore")
            .decode("ascii")
            .casefold()
        )
        identity = (driver_number, normalized_name)
        rank = session_ranks[session_key]
        aggregate = aggregates.setdefault(identity, {
            "name": driver["name"],
            "team": driver["team"],
            "team_session_rank": rank,
            "speed_total": 0.0,
            "reading_count": 0,
        })
        if rank >= aggregate["team_session_rank"]:
            aggregate["name"] = driver["name"]
            aggregate["team"] = driver["team"]
            aggregate["team_session_rank"] = rank
        aggregate["speed_total"] += speed
        aggregate["reading_count"] += 1

    for session_key, driver_number in sorted(missing_driver_data):
        LOGGER.warning(
            "Skipping OpenF1 speed readings without driver metadata "
            "(session %s, driver %s)",
            session_key,
            driver_number,
        )

    if not aggregates:
        raise RuntimeError("OpenF1 returned no valid 2026 race speed-trap readings.")

    results = [
        {
            "name": aggregate["name"],
            "team": aggregate["team"],
            "averageSpeed": round(aggregate["speed_total"] / aggregate["reading_count"], 1),
            "readingCount": aggregate["reading_count"],
        }
        for aggregate in aggregates.values()
    ]
    return sorted(results, key=lambda result: (-result["averageSpeed"], result["name"]))


def fetch_2026_driver_average_speeds() -> List[Dict[str, Any]]:
    sessions = fetch_openf1_records("sessions", [("year", "2026"), ("session_type", "Race")])
    race_sessions = [
        session
        for session in sessions
        if session.get("session_type") == "Race"
        and session.get("session_name") in {"Race", "Sprint"}
        and session.get("is_cancelled") is not True
    ]
    if not race_sessions:
        raise RuntimeError("OpenF1 returned no non-cancelled 2026 race or sprint sessions.")

    session_keys = [str(session["session_key"]) for session in race_sessions]
    session_params = [("session_key", session_key) for session_key in session_keys]
    drivers = fetch_openf1_records("drivers", session_params)
    laps = fetch_openf1_records("laps", session_params)
    LOGGER.info(
        "Fetched OpenF1 data for %d non-cancelled 2026 race and sprint sessions",
        len(race_sessions),
    )
    return calculate_driver_average_speeds(race_sessions, drivers, laps)


def fetch_f1_news() -> List[Dict[str, str]]:
    # Fetch the official news page; the request follows its redirect to Formula1.com.
    LOGGER.info("Fetching recent F1 headlines from Formula1.com")
    page = fetch_url_bytes("https://www.f1.com/en/latest", timeout=20)
    parser = F1NewsParser()
    parser.feed(page.decode("utf-8", errors="replace"))

    # Keep unique article links and show only the six newest entries found.
    articles = []
    seen_urls = set()
    for article in parser.articles:
        if article["url"] not in seen_urls:
            articles.append(article)
            seen_urls.add(article["url"])
        if len(articles) == 6:
            break

    if not articles:
        LOGGER.error("No F1 news articles were found on the official website.")
        raise RuntimeError("No F1 news articles were found on the official website.")
    LOGGER.info("Collected %d unique F1 headlines", len(articles))
    return articles


def serialize_for_javascript(data: Any) -> str:
    # Prevent embedded data from closing the inline script element.
    return (
        json.dumps(data, ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def build_app_html(
    news: List[Dict[str, str]],
    gossip_checked_at: str,
    driver_speed_averages: List[Dict[str, Any]],
    calendar_recent_winners: Dict[int, List[Dict[str, Any]]]
) -> str:
    data = {
        "F1_NEWS_JSON": news,
        "GOSSIP_CHECKED_AT_JSON": gossip_checked_at,
        "CALENDAR_JSON": CALENDAR_EVENTS,
        "CALENDAR_RECENT_WINNERS_JSON": calendar_recent_winners,
        "DRIVER_PROFILES_JSON": DRIVER_PROFILES,
        "DRIVER_STATS_2026_JSON": DRIVER_STATS_2026,
        "DRIVER_STANDINGS_2026_JSON": DRIVER_STANDINGS_2026,
        "CONSTRUCTOR_STANDINGS_2026_JSON": CONSTRUCTOR_STANDINGS_2026,
        "DRIVER_SPEED_AVERAGES_2026_JSON": driver_speed_averages,
    }

    html = APP_HTML
    for name, value in data.items():
        token = f"__{name}__"
        if token not in html:
            raise ValueError(f"HTML template is missing its data token: {token}")
        # Serialize each payload before inserting it into the generated JavaScript.
        html = html.replace(token, serialize_for_javascript(value))
    return html


def ensure_jpeg_asset(
    output_dir: Path,
    filename: str,
    image_url: str,
    description: str
) -> None:
    image_path = output_dir / filename
    if image_path.exists():
        if not image_path.is_file():
            raise FileExistsError(f"Image path is not a file: {image_path}")
        LOGGER.info("Using existing %s image: %s", description, image_path)
        return

    LOGGER.info("Downloading the %s image", description)
    image_data = fetch_url_bytes(image_url, timeout=30)
    # A JPEG starts with the SOI marker; this rejects HTML error pages and other payloads.
    if not image_data.startswith(b"\xff\xd8"):
        message = f"The {description} image download was not a valid JPEG."
        LOGGER.error(message)
        raise RuntimeError(message)
    try:
        image_path.write_bytes(image_data)
    except OSError:
        LOGGER.exception("Failed to save the %s image to %s", description, image_path)
        raise
    LOGGER.info("Saved %s image: %s", description, image_path)


def main() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    log_file = LOG_DIR / "beyond_the_grid.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )

    # --refresh is required to replace an app that has already been generated.
    parser = argparse.ArgumentParser(description="Create or refresh Beyond the Grid.")
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="refresh the generated app, F1 news headlines, and OpenF1 speed data",
    )
    args = parser.parse_args()

    action = "Refreshing" if args.refresh else "Generating"
    LOGGER.info("%s Beyond The Grid; writing task log to %s", action, log_file)

    output_dir = OUTPUT_DIR
    LOGGER.info("Checking output directory: %s", output_dir)
    if output_dir.exists() and not output_dir.is_dir():
        message = f"Output path is not a folder: {output_dir}"
        LOGGER.error(message)
        raise FileExistsError(message)

    app_file = output_dir / "index.html"
    if app_file.exists():
        if not app_file.is_file():
            message = f"App path is not a file: {app_file}"
            LOGGER.error(message)
            raise FileExistsError(message)
        if not args.refresh:
            message = f"App already exists: {app_file}. Use --refresh to update it."
            LOGGER.error(message)
            raise FileExistsError(message)

    LOGGER.info("Collecting news and OpenF1 speed data, then preparing required assets.")
    news = fetch_f1_news()
    driver_speed_averages = fetch_2026_driver_average_speeds()
    calendar_recent_winners = build_calendar_recent_winners(fetch_jolpi_winner_races())
    gossip_checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00",
        "Z",
    )
    output_dir.mkdir(exist_ok=True)
    ensure_jpeg_asset(
        output_dir,
        "formula1-car.jpg",
        FORMULA1_CAR_IMAGE_URL,
        "Formula One car background",
    )
    try:
        LOGGER.info("Writing generated dashboard to %s", app_file)
        app_file.write_text(
            build_app_html(news, gossip_checked_at, driver_speed_averages, calendar_recent_winners),
            encoding="utf-8",
        )
    except OSError:
        LOGGER.exception("Failed to write the generated app to %s", app_file)
        raise
    LOGGER.info("App created: %s", app_file)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        LOGGER.exception("Application task failed.")
        raise