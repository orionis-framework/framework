// Render responses obtained from Orionis. Intercept all network traffic in memory.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require(process.env.ORIONIS_PLAYWRIGHT_CORE);

(async () => {
    const browser = await chromium.launch({ headless: true });
    try {
        const origin = "http://orionis.test";
        const page = await browser.newPage({ serviceWorkers: "block" });
        page.setDefaultTimeout(10000);
        const requests = [];
        const errors = [];
        const responses = JSON.parse(fs.readFileSync("responses.json", "utf8"));
        page.on("pageerror", error => errors.push(error.message));
        await page.route("**/*", async route => {
            const url = new URL(route.request().url());
            requests.push(url.pathname);
            if (url.origin !== origin || route.request().method() !== "GET") {
                errors.push("Unexpected request");
                return route.abort();
            }
            if (url.pathname === "/api/open") {
                return route.fulfill({ json: { count: 1 } });
            }
            const resource = responses[url.pathname];
            if (!resource) {
                errors.push(url.pathname);
                return route.abort();
            }
            await route.fulfill({
                headers: resource.headers,
                body: fs.readFileSync(resource.file),
            });
        });

        await page.goto(origin + "/docs?url=https://example.invalid/ignored");
        const operation = page.locator(".opblock-get").filter({ hasText: "/api/open" });
        await operation.waitFor();
        const title = await page.locator(".swagger-ui .info .title").innerText();
        assert.ok(title.includes("API de Gestión Documental"));
        assert.ok(title.includes("1.0.0"));
        const info = page.locator(".swagger-ui .info").first();
        const details = await info.innerText();
        for (const text of ["OAS 3.1", "Servicios de gestión documental.",
                            "de documentos electrónicos.", "Equipo de Desarrollo", "MIT"]) {
            assert.ok(details.includes(text), text);
        }
        for (const href of ["https://ejemplo.com/terminos", "https://ejemplo.com/soporte",
                            "mailto:soporte@ejemplo.com"]) {
            assert.equal(await info.locator('a[href="' + href + '"]').count(), 1);
        }
        assert.equal(requests.filter(path => path === "/openapi.json").length, 1);
        assert.equal(requests.includes("/api/open"), false);
        assert.equal(await page.locator(".errors-wrapper .error").count(), 0);
        assert.equal(await page.locator(".opblock").count(), 1);
        await operation.locator(".opblock-summary-control").click();
        await operation.locator(".try-out__btn").click();
        await operation.locator(".execute").click();
        await operation.locator(".live-responses-table").waitFor();
        assert.equal(requests.filter(path => path === "/api/open").length, 1);
        assert.deepEqual(errors, []);
    } finally {
        await browser.close();
    }
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
