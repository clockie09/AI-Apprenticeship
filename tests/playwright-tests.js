"use strict";

const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { test } = require("node:test");
const { chromium } = require("playwright");

const APP_URL = process.env.BEYOND_GRID_URL || "http://127.0.0.1:8765/";
const VIEWPORT = { width: 1280, height: 900 };
const PROJECT_DIR = path.resolve(__dirname, "..");

let browser;

test.before(async () => {
  browser = await chromium.launch({ headless: true });
});

test.after(async () => {
  if (browser) {
    await browser.close();
  }
});

async function withPage(callback, options = {}) {
  const page = await browser.newPage({ viewport: options.viewport || VIEWPORT });
  try {
    return await callback(page);
  } finally {
    await page.close();
  }
}

async function openSection(page, name) {
  const button = page.locator(`button[data-section="${name}"]`);
  await button.click();
  assert.equal(await button.getAttribute("aria-pressed"), "true");
}

function contrastRatio(foreground, background) {
  // Convert sRGB channels to relative luminance before applying the WCAG contrast formula.
  function luminance(color) {
    const channels = color.match(/[\d.]+/g).slice(0, 3).map(Number);
    const linear = channels.map(channel => {
      const value = channel / 255;
      return value <= 0.04045
        ? value / 12.92
        : ((value + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
  }

  const values = [luminance(foreground), luminance(background)]
    .sort((left, right) => right - left);
  return (values[0] + 0.05) / (values[1] + 0.05);
}

test("dashboard sections render current content and sources", async () => {
  await withPage(async page => {
    await page.goto(APP_URL);
    assert.equal(await page.title(), "Beyond the Grid");
    assert.equal(await page.locator("nav[aria-label='Dashboard sections'] button").count(), 8);
    assert.equal(await page.locator("header .badge").textContent(), "Your F1 companion");

    await openSection(page, "calendar");
    assert.equal(await page.locator("#content .content-card").count(), 24);
    assert.equal(await page.locator("#content .circuit-map").count(), 24);
    const winnerHistory = await page.locator("#content .recent-winners").evaluateAll(sections => ({
      count: sections.length,
      eachHasAtMostThree: sections.every(section => section.querySelectorAll("li").length <= 3),
      hasHistoricalWinners: sections.some(section => section.querySelectorAll("li").length > 0),
      rowsHaveYearDriverAndTeam: sections.every(section =>
        [...section.querySelectorAll("li")].every(item =>
          /^\d{4} — .+ — .+$/.test(item.textContent.trim())
        )
      )
    }));
    assert.equal(winnerHistory.count, 24);
    assert.equal(winnerHistory.eachHasAtMostThree, true);
    assert.equal(winnerHistory.hasHistoricalWinners, true);
    assert.equal(winnerHistory.rowsHaveYearDriverAndTeam, true);
    assert.equal(
      await page.locator("#content .recent-winners h3").first().textContent(),
      "Recent winners at this track"
    );

    await openSection(page, "drivers");
    const drivers = await page.locator("#content .driver-card").evaluateAll(cards => ({
      count: cards.length,
      allHavePortraitAlt: cards.every(card => card.querySelector(".driver-photo")?.alt),
      champion: cards.find(card => card.querySelector("h2")?.textContent === "Kimi Antonelli")
        ?.querySelector(".champion-trophy")?.getAttribute("aria-label")
    }));
    assert.equal(drivers.count, 22);
    assert.equal(drivers.allHavePortraitAlt, true);
    assert.equal(drivers.champion, "2026 championship position 1");

    await openSection(page, "standings");
    assert.equal(await page.locator("#content tbody tr").count(), 25);
    assert.equal(await page.locator("#content .national-flag").count(), 25);
    assert.equal(await page.locator("#content table caption").textContent(), "2026 Drivers' Championship — final standings");

    await openSection(page, "constructor-standings");
    assert.equal(await page.locator("#content tbody tr").count(), 11);
    assert.equal(await page.locator("#content .constructor-logo").count(), 11);
    assert.deepEqual(
      await page.locator("#content tbody tr:first-child").locator("th, td").allTextContents(),
      ["1", "Mercedes", "736"]
    );

    await openSection(page, "driver-speed");
    assert.equal(await page.locator("#content tbody tr").count(), 25);
    assert.equal(
      await page.locator("#content table caption").textContent(),
      "2026 average speed-trap speed by driver"
    );
    assert.match(
      await page.locator("#content tbody tr:first-child td:nth-child(4)").textContent(),
      /^\d+\.\d km\/h$/
    );

    await openSection(page, "gossip");
    const gossipCheckedAt = page.locator("#content time[datetime]");
    assert.equal(await gossipCheckedAt.count(), 1);
    assert.ok(Number.isFinite(Date.parse(await gossipCheckedAt.getAttribute("datetime"))));
    assert.ok((await gossipCheckedAt.textContent()).trim());
    assert.match(await page.locator("#content").innerText(), /Gossip last checked:/);
    const gossipTimestampStyle = await page.locator("#content .gossip-updated").evaluate(element => {
      const timestamp = element.getBoundingClientRect();
      const firstCard = document.querySelector("#content article");
      return {
        color: getComputedStyle(element).color,
        gridColumnStart: getComputedStyle(element).gridColumnStart,
        gridColumnEnd: getComputedStyle(element).gridColumnEnd,
        aboveCards: !firstCard || timestamp.bottom <= firstCard.getBoundingClientRect().top
      };
    });
    assert.equal(gossipTimestampStyle.color, "rgb(255, 224, 138)");
    assert.equal(gossipTimestampStyle.gridColumnStart, "1");
    assert.equal(gossipTimestampStyle.gridColumnEnd, "-1");
    assert.equal(gossipTimestampStyle.aboveCards, true);
    const gossipLinks = await page.locator("#content article a").evaluateAll(links =>
      links.map(link => new URL(link.href).hostname)
    );
    assert.ok(gossipLinks.every(host => host === "www.formula1.com"));
    assert.equal(await page.locator("#content .gossip-masthead h2").textContent(), "The Paddock Dispatch");
    const gossipCards = page.locator("#content .gossip-card");
    assert.equal(await gossipCards.count(), gossipLinks.length);
    assert.equal(
      await page.locator("#content .gossip-newsletter").evaluate(element =>
        getComputedStyle(element).backgroundColor
      ),
      "rgb(243, 239, 230)"
    );
    if (gossipLinks.length === 0) {
      assert.match(await page.locator("#content").innerText(), /No matching stories/);
    } else {
      assert.equal(await page.locator("#content .gossip-card--lead").count(), 1);
      assert.equal(await page.locator("#content .gossip-card h3").count(), gossipLinks.length);
      if (gossipLinks.length > 1 && gossipLinks.length % 2 === 0) {
        assert.equal(
          await gossipCards.last().evaluate(element => getComputedStyle(element).gridColumnEnd),
          "-1"
        );
      }
    }

    await openSection(page, "news");
    assert.equal(await page.locator("#content .content-card").count(), 6);

    await openSection(page, "sources");
    assert.equal(await page.locator("#content article").count(), 5);
    assert.match(await page.locator("#content").innerText(), /CC BY-SA 4\.0 license/);
    assert.match(await page.locator("#content").innerText(), /Jolpica F1 API/);
    assert.equal(
      (await page.locator("footer").innerText()).trim(),
      "This independent fan concept is not affiliated with or endorsed by Formula 1."
    );
  });
});

test("navigation is keyboard accessible and maintains sufficient contrast", async () => {
  await withPage(async page => {
    await page.goto(APP_URL);

    const driversButton = page.locator('button[data-section="drivers"]');
    await driversButton.focus();
    await page.keyboard.press("Enter");
    assert.equal(await driversButton.getAttribute("aria-pressed"), "true");

    const constructorButton = page.locator('button[data-section="constructor-standings"]');
    await constructorButton.focus();
    await page.keyboard.press("Space");
    assert.equal(await constructorButton.getAttribute("aria-pressed"), "true");

    const calendarButton = page.locator('button[data-section="calendar"]');
    await calendarButton.focus();
    await page.keyboard.press("Enter");

    const structure = await page.evaluate(() => {
      const links = [...document.querySelectorAll("a")];
      const buttons = [...document.querySelectorAll('nav[aria-label="Dashboard sections"] button')];
      const cardLinks = [...document.querySelectorAll("#content .content-card a")];
      return {
        language: document.documentElement.lang,
        hasMain: Boolean(document.querySelector("main")),
        liveRegion: document.querySelector("#content")?.getAttribute("aria-live"),
        buttonsNamedAndPressed: buttons.length === 8
          && buttons.every(button => button.textContent.trim() && button.hasAttribute("aria-pressed")),
        oneSelectedButton: buttons.filter(button => button.getAttribute("aria-pressed") === "true").length === 1,
        linksNamedAndSafe: links.every(link => link.textContent.trim()
          && (link.target !== "_blank" || link.rel.includes("noopener"))),
        calendarLinksHaveContext: cardLinks.every(link => {
          const title = link.closest("article")?.querySelector("h2")?.textContent;
          return link.getAttribute("aria-label") === `Event details: ${title}`;
        }),
        focusVisible: document
          .querySelector('button[data-section="calendar"]')
          .matches(":focus-visible")
      };
    });
    assert.equal(structure.language, "en");
    assert.equal(structure.hasMain, true);
    assert.equal(structure.liveRegion, "polite");
    assert.equal(structure.buttonsNamedAndPressed, true);
    assert.equal(structure.oneSelectedButton, true);
    assert.equal(structure.linksNamedAndSafe, true);
    assert.equal(structure.calendarLinksHaveContext, true);
    assert.equal(structure.focusVisible, true);

    await page.locator('button[data-section="drivers"]').hover();
    const colors = await page.evaluate(() => {
      const link = document.querySelector("#content .content-card a");
      const selectedButton = document.querySelector("nav button[aria-pressed='true']");
      const hoveredButton = document.querySelector("nav button[data-section='drivers']");
      return [
        [getComputedStyle(link).color, getComputedStyle(link.closest(".card")).backgroundColor],
        [getComputedStyle(selectedButton).color, getComputedStyle(selectedButton).backgroundColor],
        [getComputedStyle(hoveredButton).color, getComputedStyle(hoveredButton).backgroundColor]
      ];
    });
    colors.forEach(([foreground, background]) => {
      assert.ok(contrastRatio(foreground, background) >= 4.5);
    });
  });
});

test("sections reflow at 320 pixels and the preview serves required assets", async () => {
  await withPage(async page => {
    await page.goto(APP_URL);
    await page.setViewportSize({ width: 320, height: 800 });

    for (const section of ["calendar", "standings", "constructor-standings", "driver-speed", "gossip", "sources"]) {
      await openSection(page, section);
      const width = await page.evaluate(() => document.documentElement.scrollWidth);
      assert.ok(width <= 320, `${section} overflows at 320px (document width: ${width}px)`);
    }

    const preview = await page.evaluate(async () => {
      const asset = await fetch("formula1-car.jpg");
      const version = await fetch("__version", { cache: "no-store" });
      return {
        assetStatus: asset.status,
        assetType: asset.headers.get("content-type"),
        assetBytes: (await asset.arrayBuffer()).byteLength,
        versionStatus: version.status,
        version: await version.json()
      };
    });
    assert.equal(preview.assetStatus, 200);
    assert.match(preview.assetType, /image\/jpeg/);
    assert.ok(preview.assetBytes > 0);
    assert.equal(preview.versionStatus, 200);
    assert.ok(preview.version.version);
  });
});

for (const report of [
  { file: "test-report.html", title: "Beyond The Grid - Test Results" },
  { file: "accessibility-report.html", title: "Beyond The Grid - Accessibility Review" }
]) {
  test(`${report.file} has responsive report structure`, async () => {
    const reportUrl = pathToFileURL(
      path.join(PROJECT_DIR, "reports", report.file)
    ).href;
    await withPage(async page => {
      await page.goto(reportUrl);
      const structure = await page.evaluate(() => ({
        title: document.title,
        language: document.documentElement.lang,
        hasMain: Boolean(document.querySelector("main")),
        hasCaptionedTable: Boolean(document.querySelector("table caption")),
        hasSkipLink: Boolean(document.querySelector('a.skip-link[href="#main"]'))
      }));
      assert.equal(structure.title, report.title);
      assert.equal(structure.language, "en");
      assert.equal(structure.hasMain, true);
      assert.equal(structure.hasCaptionedTable, true);
      assert.equal(structure.hasSkipLink, true);

      await page.setViewportSize({ width: 320, height: 800 });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth) <= 320);
    });
  });
}
