// A browser fixture with a synthetic origin. Never visit a live API.
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require(process.argv[3]);
const origin = "https://docs.example.test";
const files = new Set(["index.html", "initializer.js", "swagger-ui-bundle.js",
                       "swagger-ui.css", "openapi.json"]);

async function verify() {
    const browser = await chromium.launch({ headless: true });
    try {
        const page = await browser.newPage({ serviceWorkers: "block" });
        page.setDefaultTimeout(8000);
        const errors = [];
        const seen = new Set();
        page.on("pageerror", error => errors.push(error.message));
        page.on("console", entry => {
            if (entry.type() === "error") errors.push(entry.text());
        });
        await page.route("**/*", route => {
            const request = route.request();
            const url = new URL(request.url());
            const name = url.pathname.slice("/v1/".length);
            if (url.origin !== origin || request.method() !== "GET" ||
                url.pathname !== "/v1/" + name || !files.has(name)) {
                errors.push(url.href);
                return route.abort();
            }
            seen.add(name);
            return route.fulfill({path: path.join(process.argv[2], name)});
        });
        const contract = page.waitForResponse(origin + "/v1/openapi.json");
        await page.goto(origin + "/v1/index.html?url=https://external.test/a" +
                        "&configUrl=https://external.test/b");
        assert.equal((await (await contract).json()).openapi, "3.2.1");
        await page.locator(".opblock-summary-method").first().waitFor();
        const methods = await page.locator(".opblock-summary-method").allTextContents();
        assert.deepEqual(methods.sort(), ["GET", "QUERY"]);
        for (const item of await page.locator(".opblock-summary-control").all()) {
            await item.click();
        }
        await page.getByText(/Ada/).first().waitFor();
        const text = await page.locator("body").innerText();
        assert.match(text, /OAS 3\.2/);
        assert.match(text, /Tree/);
        assert.match(text, /token \(bearer\)/);
        assert.match(text, /Access: token/);
        assert.doesNotMatch(text, /Try it out|Execute|Authorize|Failed to load/i);
        assert.equal(await page.locator(".authorization__btn,.authorize").count(), 0);
        assert.deepEqual(seen, files);
        assert.deepEqual(errors, []);
    } finally {
        await browser.close();
    }
}
verify().catch(error => { console.error(error); process.exitCode = 1; });
