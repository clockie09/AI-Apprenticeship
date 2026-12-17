import argparse
import json
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen

# Wikimedia Commons image used as the app background; its license is credited in the page footer.
SILVERSTONE_IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8d/"
    "Silverstone_Circuit%2C_July_2%2C_2018_SkySat_%28cropped%29.jpg/"
    "1280px-Silverstone_Circuit%2C_July_2%2C_2018_SkySat_%28cropped%29.jpg"
)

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

# The generated single-page app. Python replaces the news placeholder before saving it.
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
      --white: #f5f5f5;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background-color: var(--bg);
      /* The first layer darkens the local circuit photo so the text stays readable. */
      background-image:
        linear-gradient(rgba(16, 17, 20, .70), rgba(16, 17, 20, .84)),
        url("silverstone-circuit.jpg");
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
    .brand span { color: var(--red); }
    .badge {
      color: var(--red);
      font-size: .75rem;
      font-weight: 800;
      letter-spacing: .12em;
      text-transform: uppercase;
    }
    .hero { padding: 56px 0 34px; }
    h1 { font-size: clamp(2.5rem, 8vw, 5rem); line-height: .98; margin: 12px 0; }
    h1 span { color: var(--red); }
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
      border-color: var(--red);
      background: var(--red);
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
    .accent { border-left: 4px solid var(--red); }
    .calendar-intro { grid-column: 1 / -1; margin: 0 0 4px; }
    .calendar-card h2 { margin: 10px 0; }
    .calendar-card p { margin: 8px 0; }
    .calendar-card a, .calendar-intro a { color: var(--red); }
    footer { width: min(1050px, 92%); margin: 45px auto 24px; color: var(--muted); font-size: .85rem; }
  </style>
</head>
<body>
  <!-- Branding shared by every dashboard section. -->
  <header>
    <div class="brand">BEYOND <span>THE GRID</span></div>
    <div class="badge">Race culture, explored</div>
  </header>

  <!-- Main heading and the section buttons stay visible while the content changes. -->
  <main>
    <section class="hero">
      <div class="badge">Your motorsport weekend starts here</div>
      <h1>Beyond<br><span>The Grid</span></h1>
      <p>Explore the strategy, circuits, and stories behind every race.</p>
    </section>

    <!-- Each button selects a section rendered into this region. -->
    <nav class="tabs" aria-label="Dashboard sections">
      <button data-section="calendar" aria-pressed="true">2027 calendar</button>
      <button data-section="grid" aria-pressed="false">The grid</button>
      <button data-section="circuit" aria-pressed="false">Circuit notes</button>
      <button data-section="news" aria-pressed="false">F1 news</button>
    </nav>

    <section id="content" aria-live="polite"></section>
  </main>

  <footer>
    Background photo: <a href="https://commons.wikimedia.org/wiki/File:Silverstone_Circuit,_July_2,_2018_SkySat_(cropped).jpg" target="_blank" rel="noopener noreferrer">Silverstone Circuit by Planet Labs, Inc.</a>,
    via Wikimedia Commons, licensed under <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a>. Darkened with an overlay.
    News headlines are sourced from Formula1.com when this app is generated. This independent fan concept is not affiliated with or endorsed by Formula 1.
  </footer>

  <script>
    // Python embeds the latest headlines here when it generates or refreshes the app.
    const f1News = __F1_NEWS_JSON__;
    const calendarEvents = __CALENDAR_JSON__;

    // Markup for sections that don't need data from the news source.
    const sections = {
      grid: `
        <div class="grid">
          <article class="card"><div class="badge">01 · Apex GP</div><h2>Team spotlight</h2><p>Precision engineering. Relentless pace.</p></article>
          <article class="card"><div class="badge">02 · Northstar Racing</div><h2>Team spotlight</h2><p>Bold strategy. Cool under pressure.</p></article>
          <article class="card"><div class="badge">03 · Volt Motorsport</div><h2>Team spotlight</h2><p>Built to push the limits.</p></article>
        </div>`,
      circuit: `
        <article class="card accent">
          <div class="badge">Trackside notebook</div>
          <h2>Every corner tells a story.</h2>
          <p>Look for the heavy braking zones, traction-limited exits, and overtaking opportunities.
          Circuit details can be added here for each event.</p>
        </article>`
    };

    const content = document.querySelector("#content");
    const buttons = document.querySelectorAll("[data-section]");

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
      const wrapper = document.createElement("div");
      wrapper.className = "grid";

      const intro = document.createElement("p");
      intro.className = "calendar-intro";
      intro.append("Dates and race starts follow the published 2027 F1 schedule. Times are shown in circuit-local time; schedules can change. ");

      const sourceLink = document.createElement("a");
      sourceLink.href = "https://www.formula1.com/en/racing/2027";
      sourceLink.textContent = "Official calendar";
      sourceLink.target = "_blank";
      sourceLink.rel = "noopener noreferrer";
      intro.append(sourceLink);
      wrapper.append(intro);

      calendarEvents.forEach(event => {
        const card = document.createElement("article");
        card.className = "card accent calendar-card";

        const round = document.createElement("div");
        round.className = "badge";
        round.textContent = `Round ${event.round}`;

        const name = document.createElement("h2");
        name.textContent = event.name;

        const weekend = document.createElement("p");
        weekend.textContent = `Weekend: ${event.weekend} 2027`;

        const start = document.createElement("p");
        start.textContent = `Race start: ${formatLocalRaceStart(event)}`;

        const location = document.createElement("p");
        location.textContent = `Location: ${event.location}`;

        const link = document.createElement("a");
        link.href = event.url;
        link.textContent = "Event details";
        link.target = "_blank";
        link.rel = "noopener noreferrer";

        card.append(round, name, weekend, start, location, link);
        wrapper.append(card);
      });

      return wrapper;
    }

    // Create news cards with text nodes so headline text is not interpreted as HTML.
    function renderNews() {
      const wrapper = document.createElement("div");
      wrapper.className = "grid";

      f1News.forEach(item => {
        const card = document.createElement("article");
        card.className = "card accent";

        const source = document.createElement("div");
        source.className = "badge";
        source.textContent = "Formula1.com";

        const title = document.createElement("h2");
        title.textContent = item.title;

        const link = document.createElement("a");
        link.href = item.url;
        link.textContent = "Read article";
        link.target = "_blank";
        link.rel = "noopener noreferrer";

        card.append(source, title, link);
        wrapper.append(card);
      });

      return wrapper;
    }

    // Replace the visible section and update which navigation button is selected.
    function showSection(name) {
      if (name === "calendar") {
        content.replaceChildren(renderCalendar());
      } else if (name === "news") {
        content.replaceChildren(renderNews());
      } else {
        content.innerHTML = sections[name];
      }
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
    def __init__(self):
        super().__init__()
        self.articles = []
        self.current_article = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        href = attributes.get("href", "")
        # Ignore other links on the page; only keep links to F1's latest articles.
        if tag == "a" and href.startswith("/en/latest/article/") and self.current_article is None:
            self.current_article = {"href": href, "title_parts": []}

    def handle_data(self, data):
        if self.current_article is not None:
            self.current_article["title_parts"].append(data)

    def handle_endtag(self, tag):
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


def fetch_f1_news():
    # Fetch the official news page; urlopen follows its redirect to Formula1.com.
    request = Request(
        "https://www.f1.com/en/latest",
        headers={"User-Agent": "BeyondTheGrid/1.0"},
    )
    with urlopen(request, timeout=20) as response:
        page = response.read().decode("utf-8", errors="replace")

    parser = F1NewsParser()
    parser.feed(page)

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
        raise RuntimeError("No F1 news articles were found on the official website.")
    return articles


def build_app_html(news):
    # Escape script-significant characters before embedding both data sets as JavaScript.
    news_json = json.dumps(news, ensure_ascii=True)
    calendar_json = json.dumps(CALENDAR_EVENTS, ensure_ascii=True)
    news_json = news_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    calendar_json = calendar_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (
        APP_HTML.replace("__F1_NEWS_JSON__", news_json)
        .replace("__CALENDAR_JSON__", calendar_json)
    )


def ensure_silverstone_image(output_dir):
    image_path = output_dir / "silverstone-circuit.jpg"
    if image_path.exists():
        if not image_path.is_file():
            raise FileExistsError(f"Image path is not a file: {image_path}")
        return

    # Download the background once so the app can use a local image on later refreshes.
    request = Request(
        SILVERSTONE_IMAGE_URL,
        headers={"User-Agent": "BeyondTheGrid/1.0"},
    )
    with urlopen(request, timeout=30) as response:
        image_data = response.read()

    # Check the JPEG signature so an error page isn't saved as the background image.
    if not image_data.startswith(b"\xff\xd8"):
        raise RuntimeError("The Silverstone image download was not a valid JPEG.")
    image_path.write_bytes(image_data)


def main():
    # --refresh is required to replace an app that has already been generated.
    parser = argparse.ArgumentParser(description="Create or refresh Beyond the Grid.")
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="refresh the generated app and its F1 news headlines",
    )
    args = parser.parse_args()

    output_dir = Path.cwd() / "beyond_the_grid"
    if output_dir.exists():
        if not output_dir.is_dir():
            raise FileExistsError(f"Output path is not a folder: {output_dir}")
        app_file = output_dir / "index.html"
        if app_file.exists():
            if not app_file.is_file():
                raise FileExistsError(f"App path is not a file: {app_file}")
            if not args.refresh:
                raise FileExistsError(
                    f"App already exists: {app_file}. Use --refresh to update it."
                )
    else:
        app_file = output_dir / "index.html"

    # Gather the news and background image before writing the updated page.
    news = fetch_f1_news()
    if not output_dir.exists():
        output_dir.mkdir()
    ensure_silverstone_image(output_dir)
    app_file.write_text(build_app_html(news), encoding="utf-8")
    print(f"App created: {app_file}")


if __name__ == "__main__":
    main()