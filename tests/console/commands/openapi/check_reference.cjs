// Exercise the actual HTML and CSP in Chromium, without contacting a live API.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const http = require("node:http");
const { chromium } = require(process.argv[2]);
const assets = process.argv[3];
const { html, policy, contract } = JSON.parse(fs.readFileSync(0, "utf8"));

// Playwright's route interception silently aborts /favicon.ico, even for <img>.
// Serve a fixed set of resources over loopback to test real browser behavior.
function serve(request, response) {
    if (request.url === "/docs") {
        response.writeHead(200, {
            "Content-Type": "text/html; charset=utf-8",
            "Content-Security-Policy": policy,
        });
        return response.end(html);
    }
    if (request.url === "/favicon.ico") {
        response.writeHead(200, { "Content-Type": "image/svg+xml" });
        return response.end('<svg xmlns="http://www.w3.org/2000/svg" width="31" height="31">' +
            '<circle cx="15" cy="15" r="12"/></svg>');
    }
    const found = request.url.match(
        /^\/_orionis\/assets\/(default\.css|fonts\/(?:fira-code\.ttf|titillium-web-[467]00-latin(?:-ext)?\.woff2))$/
    );
    if (!found) return response.writeHead(404).end();
    const name = found[1];
    const types = { ".css": "text/css", ".ttf": "font/ttf", ".woff2": "font/woff2" };
    response.writeHead(200, { "Content-Type": types[path.extname(name)] });
    return response.end(fs.readFileSync(path.join(assets, name)));
}

async function verify() {
    const server = http.createServer(serve);
    const browser = await chromium.launch({ headless: true });
    try {
        await new Promise((resolve, reject) => {
            server.on("error", reject).listen(0, "127.0.0.1", resolve);
        });
        const page = await browser.newPage({ serviceWorkers: "block" });
        page.setDefaultTimeout(8000);
        const errors = [];
        const local = "http://127.0.0.1:" + server.address().port;
        const url = local + "/docs";
        page.on("pageerror", error => errors.push(error.message));
        page.on("console", event => {
            if (event.type() === "error") errors.push(event.text());
        });
        page.on("request", request => {
            if (new URL(request.url()).origin !== local || request.method() !== "GET") {
                errors.push(request.url());
            }
        });
        await page.goto(url);
        const icon = page.locator("img.orionis-brand-icon");
        assert.equal(await icon.getAttribute("src"), "/favicon.ico");
        assert.equal(await page.locator('link[rel="icon"]').getAttribute("href"), "/favicon.ico");
        assert.equal(await icon.evaluate(img => img.naturalWidth), 31);
        await page.evaluate(() => document.fonts.ready);
        const fonts = await page.evaluate(() => ({
            body: getComputedStyle(document.body).fontFamily,
            path: getComputedStyle(document.querySelector(".request-path")).fontFamily,
            loaded: [...document.fonts].filter(font => font.status === "loaded")
                .map(font => font.family),
        }));
        assert.match(fonts.body, /Titillium Web/);
        assert.match(fonts.path, /Fira Code/);
        assert.ok(fonts.loaded.includes("Titillium Web"));
        assert.ok(fonts.loaded.includes("Fira Code"));
        const rows = page.locator("#routes > details:visible");
        assert.equal(await rows.count(), 2);
        await page.getByRole("searchbox").fill("companies");
        assert.equal(await rows.count(), 1);
        await rows.locator("summary").click();
        await rows.locator(".content").waitFor();
        assert.equal(await rows.locator(".request-path").textContent(), "/companies/{company_id}");
        assert.match(await rows.innerText(), /company_id/);
        assert.match(await rows.innerText(), /PreviewIn/);
        await rows.getByText("Schema", { exact: true }).first().click();
        const schema = rows.locator("details[open] pre");
        await schema.waitFor();
        assert.match(await schema.innerText(), /displayName/);
        await page.getByRole("searchbox").fill("");
        await page.getByRole("combobox").selectOption("QUERY");
        assert.equal(await rows.count(), 1);
        assert.match(await rows.innerText(), /QUERY/);
        assert.equal(await page.locator("script").count(), 2);
        await page.setViewportSize({ width: 360, height: 780 });
        assert.equal(await page.evaluate(() =>
            document.documentElement.scrollWidth <= window.innerWidth), true);
        const ready = page.waitForEvent("download");
        await page.getByRole("button", { name: "OpenAPI JSON" }).click();
        const download = await ready;
        assert.equal(download.suggestedFilename(), "openapi.json");
        assert.deepEqual(JSON.parse(fs.readFileSync(await download.path())), contract);
        assert.deepEqual(errors, []);
    } finally {
        server.close();
        await browser.close();
    }
}
verify().catch(error => { console.error(error); process.exitCode = 1; });
