// Optional local smoke check with an existing Playwright and Chromium.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
(async () => {
    const browser = await chromium.launch({executablePath:process.env.CHROMIUM || "/usr/bin/chromium"});
    try {
        for(const width of [390,1280]){
            const page = await browser.newPage({viewport:{width,height:900}});
            const errors=[];
            page.on("pageerror", e=>errors.push(e.message));
            page.on("request", r=>{if(!r.url().startsWith("file:")) errors.push("external request")});
            await page.setContent(await fs.readFile(__dirname+"/evidence/report.html","utf8"));
            assert.equal(await page.locator("#modes tbody tr").count(),4);
            assert.equal(await page.locator(".bar").count(),5);
            await page.selectOption("#width","W61");
            await page.fill("#filter","slot");
            assert.equal(await page.locator("#classes tbody tr").count(),1);
            assert((await page.textContent("#classes")).includes("cp.slot"));
            for(const button of ["csv","export"]){
                const pending = page.waitForEvent("download",{timeout:5000});
                await page.click("#"+button);
                const content = await fs.readFile(await (await pending).path(),"utf8");
                if(button==="export") assert.equal(JSON.parse(content).fax.matches,26290);
                else assert.equal(content.split("\n").length,2);
            }
            await page.fill("#filter","");
            await page.selectOption("#view","physical");
            assert((await page.textContent("#classes")).includes("l5_blobs"));
            await page.selectOption("#view","logs");
            assert.equal(await page.locator("#classes tbody tr").count(),4);
            assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
            assert.deepEqual(errors,[]);
            await page.close();
            console.log("PASS",width);
        }
    } finally {await browser.close()}
})().catch(err=>{console.error(err); process.exitCode=1});
