/* Use Chrome in a dedicated offline Playwright context. Never alter system network settings. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require(process.env.P12_PLAYWRIGHT || "playwright");
const chromePath = process.env.P12_CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const folder = __dirname;
const rootFolder = path.resolve(folder,"../..");
const crossPath = path.join(rootFolder,"results","healthcare_date_validation_20261121","date_verification","summary.json");
const crossArchive = fs.existsSync(crossPath) ? JSON.parse(fs.readFileSync(crossPath,"utf8")) : null;

async function printDeck(page) {
  await page.evaluate(() => {
    const root = document.createElement("main");
    function add(chapterId, name, configure) {
      const src = document.getElementById(chapterId);
      const chapter = src.cloneNode(true);
      chapter.hidden = false;
      if (configure) configure(chapter);
      const slide = document.createElement("div");
      slide.className = "print-card";
      const footer = document.createElement("div");
      footer.textContent = "AIAA4051 NLP  /  PROJECT 12　·　" + name + "　·　" + (root.children.length + 1);
      footer.className = "print-footer";
      slide.append(chapter,footer);
      root.append(slide);
    }
    add("problem","Problem");
    showDate("annotated");
    add("method","Method", chapter => {
      const before = document.createElement("p");
      before.className = "print-fragment";
      const dateHeading = chapter.querySelector("#date-exp");
      before.textContent = "Original: by Tuesday EOD";
      dateHeading.before(before);
      chapter.querySelector("#date-answer-raw").open = true;
      chapter.querySelector("#date-answer-annotated").open = true;
      chapter.querySelector("#date-body").closest("details").remove();
    });
    drawDimension("overall");
    add("results","Held-out results");
    add("validation","Date check and Healthcare", chapter => {
      chapter.querySelector("#date-check-case").open = true;
    });
    for (let i = 0; i < data.cases.length; i++) {
      showCase(i);
      const item = data.cases[i];
      add("cases","Development diagnostic", chapter => {
        chapter.querySelector(".title").textContent = item.title;
        chapter.querySelector(".case-head h2").remove();
        chapter.querySelector(".case-head .uid").className = "uid print-fragment";
        const panels = chapter.querySelectorAll(".case-segment .panel");
        for (let side = 0; side < panels.length; side++) {
          const panel = panels[side];
          panel.querySelectorAll("details").forEach(detail => {
            const id = detail.querySelector("summary").textContent.split(" · ")[0];
            const point = document.createElement("div");
            point.className="print-fragment";
            const relevant = {
              Msg_3651:item.quote, Msg_13857:"Policy freeze date", Msg_25711:"Customer disclosure validation", Msg_13355:"Data provider risk",
              Msg_1926:"Duplicate-delivery idempotency … first pass … After that, reordered replay",
              Msg_2324:"duplicate first, reordered second … still a guess", Msg_4094:"Edit/delete conflict rule without the playback order",
              Msg_9071:"Competing pilot-flow suggestion", Msg_485:"AML reason-code task", Msg_19653:item.quote
            }[id];
            point.textContent = detail.querySelector("summary").textContent + " / " + relevant;
            detail.replaceWith(point);
          });
        }
      });
    }
    add("conclusion","Conclusion");
    for (const footer of root.querySelectorAll(".print-footer")) {
      footer.textContent += " / " + root.children.length;
    }
    document.body.replaceChildren(root);
  });
  await page.emulateMedia({media:"print"});
  const overflow = await page.locator(".print-card").evaluateAll(cards => cards.flatMap((card,index) => {
    const section = card.querySelector(".chapter").getBoundingClientRect();
    const footer = card.querySelector(".print-footer").getBoundingClientRect();
    return section.bottom > footer.top - 5 ? [index+1] : [];
  }));
  assert.deepEqual(overflow, [], "Print content and footer overlap");
  await page.pdf({path:path.join(folder,"demo","DEFENSE_BACKUP.pdf"),preferCSSPageSize:true,printBackground:true});
}

async function run() {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(),"p12-file-demo-"));
  const doc = path.join(tmp,"index.html");
  fs.copyFileSync(path.join(folder,"demo","index.html"),doc);
  const browser = await chromium.launch({executablePath:chromePath,headless:true});
  try {
    const context = await browser.newContext({offline:true,viewport:{width:1280,height:720}});
    const page = await context.newPage();
    const errors = [], requests = [];
    page.on("pageerror",error=>errors.push(error.message));
    page.on("request",request=>requests.push(request.url()));
    const url = pathToFileURL(doc).href;
    await page.goto(url);
    assert.equal(await page.evaluate(() => navigator.onLine),false);
    async function text(id, expected) {
      assert.equal((await page.locator(id).textContent()).trim(), expected,id);
    }
    async function includes(locator, expected) {
      assert.ok((await page.locator(locator).textContent()).includes(expected), locator + ": " + expected);
    }
    async function chapter(id) {
      assert.deepEqual(await page.locator(".chapter:visible").evaluateAll(nodes=>nodes.map(n=>n.id)),[id]);
    }
    const shots = process.env.P12_PREVIEW;
    async function screenshot(name) {
      if (shots) await page.screenshot({path:path.join(shots,name+".png"),fullPage:true});
    }
    await chapter("problem");
    assert.equal(await page.locator("#prev").isDisabled(),true);
    await page.keyboard.press("p");
    assert.equal(await page.locator("#mode").getAttribute("aria-pressed"),"true");
    await screenshot("html-1");
    await page.keyboard.press("ArrowRight");
    await chapter("method");
    await text("#timestamp","2025-07-27 18:14:07");
    await text("#absolute","Not explicit");
    await text("#date-exp mark","by Tuesday");
    await page.locator('[data-date="annotated"]').click();
    await text("#absolute","2025-07-29");
    await text("#date-exp mark","by Tuesday (2025-07-29)");
    await page.locator("#date-body").locator("..").locator("summary").click();
    await includes("#date-body","Msg_17526");
    await page.locator("#date-body").focus();
    await page.keyboard.press("End");
    assert.ok(await page.locator("#date-body").evaluate(el => el.scrollHeight > el.clientHeight));
    await page.waitForFunction(() => document.querySelector("#date-body").scrollTop > 0);
    await chapter("method");
    await page.locator("#date-body").locator("..").locator("summary").click();
    await page.locator("#date-answer-raw summary").click();
    await page.locator("#date-answer-annotated summary").click();
    await text("#date-out-raw","2025-07-27");
    await text("#date-out-annotated","2025-07-29");
    await screenshot("html-2");
    await page.locator('[data-date="raw"]').click();
    await text("#absolute","Not explicit");
    await page.keyboard.press("ArrowRight");
    await chapter("results");
    const counts = async (a,b)=>{await text("#count-a",a);await text("#count-b",b);};
    await counts("84/299","111/299");
    await text("#delta","+9.03 percentage points");
    await includes("#ci","[+4.01, +14.05]");
    for (const label of ["67Both correct","171Both wrong","17Raw only","44Annotated only"]) await includes("#cells",label);
    await includes("#audit-summary","Codex AI evidence review");
    await includes("#audit-summary","all 61 grading disagreements");
    await includes("#audit-summary","Confirmed 24 of 44");
    await screenshot("html-3");
    await page.locator('[data-dimension="domain"]').click();
    for (const [key,a,b] of [["Finance","47/149","64/149"],["Technology","37/150","47/150"]]) {
      await page.locator(`[data-group="${key}"]`).click();
      await counts(a,b);
    }
    await page.locator('[data-dimension="question_type"]').click();
    for (const [key,a,b] of [
      ["abstention","22/40","19/40"],["knowledge_update","7/47","8/47"],
      ["multi_hop","19/63","29/63"],["temporal","12/57","24/57"],
      ["term_ambiguity","13/61","20/61"],["user_implicit","11/31","11/31"]
    ]) {
      await page.locator(`[data-group="${key}"]`).click();
      await counts(a,b);
      assert.equal(await page.locator("#ci").isVisible(),false);
    }
    await page.locator('[data-dimension="overall"]').click();
    await counts("84/299","111/299");
    await page.keyboard.press("PageDown");
    await chapter("validation");
    await includes("#calendar-score","23/63 → 36/63");
    await includes("#calendar-coverage","94/299");
    await page.locator("#date-check-case summary").click();
    await includes("#calendar-example","Reference 2025-07-29 · Raw 2025-07-27 · Annotated 2025-07-29");
    await page.locator("#date-dispute summary").click();
    await includes("#calendar-dispute","verdicts withheld");
    await includes("#calendar-dispute","Msg_19477");
    if (crossArchive) {
      assert.equal(await page.locator("#healthcare-panel").isVisible(),true);
      const scopes = [crossArchive.official_automated_judge,
        crossArchive.automated_by_type.temporal, crossArchive.automated_by_type.abstention];
      for (const [index, stats] of scopes.entries()) {
        const cells = page.locator("#healthcare-rows tr").nth(index).locator("td");
        assert.deepEqual(await cells.allTextContents(), [stats.raw + "/" + stats.n, stats.annotation + "/" + stats.n]);
      }
      await includes("#healthcare-interval",crossArchive.annotation.questions_with_insertions + "/" + scopes[0].n);
      await includes("#healthcare-calendar",crossArchive.date_paired.n + "/" + crossArchive.eligible);
    } else {
      assert.equal(await page.locator("#healthcare-panel").isVisible(),false);
    }
    await screenshot("html-validation");
    await page.keyboard.press("ArrowRight");
    await chapter("cases");
    for (const [i, uid, id, slot, rank, quote, raw, revised] of [
      [0,"Finance/multi_hop/multi_hop_1","Msg_3651",8,26,"Reporting can validate fit against the same standard before July 18","2025-07-27","2025-07-18"],
      [1,"Technology/multi_hop/multi_hop_13","Msg_1926",7,7,"After that, reordered replay","followed by handling reordered events","conflict resolution path"],
      [2,"Finance/multi_hop/multi_hop_17","Msg_19653",10,31,"harden the feedback schema in the spec thread first","hardening the pilot flow","<stabilize the pilot flow>"]
    ]) {
      await page.locator(`[data-case="${i}"]`).click();
      await includes("#case-card .uid",uid);
      await includes('[aria-label="A recorded answer"]',raw);
      await includes('[aria-label="C recorded answer"]',revised);
      await page.getByText(`${id} · Context rank #${slot} · Original E5 rank #${rank}`,{exact:true}).click();
      const message = page.getByRole("region",{name:id+" message",exact:true});
      assert.equal(await message.count(),1);
      assert.equal(await message.isVisible(),true);
      assert.ok((await message.textContent()).includes(quote));
      assert.ok((await message.textContent()).includes("timestamp="));
      if (i===1) await screenshot("html-4");
    }
    await page.keyboard.press("ArrowRight");
    await chapter("conclusion");
    await includes("#dev-note","34/88 → 35/88");
    await includes("#dev-note","[−3.41, +5.68]");
    assert.equal(await page.locator("#next").isDisabled(),true);
    await screenshot("html-5");
    await page.keyboard.press("ArrowLeft");
    await chapter("cases");
    await page.keyboard.press("Home");
    await chapter("problem");
    await page.keyboard.press("End");
    await chapter("conclusion");
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#mode").getAttribute("aria-pressed"),"false");
    await page.locator("#prev").click();
    await chapter("cases");
    await page.locator("#next").click();
    await chapter("conclusion");
    await page.locator('[data-chapter="2"]').click();
    await chapter("results");
    await page.setViewportSize({width:390,height:844});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
    for (const index of [3,4]) {
      await page.locator('[data-chapter="'+index+'"]').click();
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
    }
    await page.setViewportSize({width:1280,height:720});
    assert.deepEqual(errors,[]);
    assert.deepEqual(requests,[url]);
    if (process.argv.includes("--pdf")) await printDeck(page);
    console.log(JSON.stringify({chrome:browser.version(),offline:true,files_copied:1,remote_requests:0,
      chapters:6,result_views:9,insert_cases:3,calendar_examples:2,healthcare_table:!!crossArchive,viewports:["1280×720","390×844"],
      keyboard:"p, Escape, ArrowLeft, ArrowRight, PageDown, Home, End",
      checked:"date views and original answers, message expansion and overflow, subgroup totals, original source IDs and ranks, reference intervals",
      errors},null,2));
  } finally {
    await browser.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
