import { readFileSync } from "node:fs";
import { test, expect } from "@playwright/test";

test("live progress shows completed and remaining work at different widths", async ({
  page,
}) => {
  const job = {
    id: "progress-fixture",
    kind: "analysis",
    stage: "Local vision · scene",
    status: "running",
    done: 12,
    total: 31,
  };
  await page.route("**/api/v1/state", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), jobs: [job] },
    });
  });
  await page.route("**/api/v1/events", (route) =>
    route.fulfill({ status: 204 }),
  );
  await page.goto("/");
  const banner = page.locator(".running");
  const meter = banner.getByRole("progressbar");
  await expect(meter).toHaveAttribute(
    "aria-valuetext",
    "39% complete · 61% remaining",
  );
  await expect(banner).toContainText("12 / 31 scenes");
  for (const width of [1149, 820, 390]) {
    await page.setViewportSize({ width, height: 850 });
    await expect(
      banner.getByText("39% complete · 61% remaining"),
    ).toBeVisible();
    await expect(
      banner.getByRole("button", { name: "Cancel" }),
    ).toBeInViewport();
    expect(
      await banner.evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
    await banner.screenshot({ path: `.run/progress-${width}.png` });
  }
  await page.setViewportSize({ width: 1149, height: 850 });
  await banner.getByRole("button", { name: /Local vision/ }).click();
  await expect(
    page.locator(".job").filter({ hasText: job.stage }),
  ).toContainText("39% complete · 61% remaining");
  job.done = 0;
  job.total = 0;
  job.stage = "Loading Qwen3-VL";
  await page.reload();
  await expect(banner).toContainText(job.stage);
  await expect(meter).toHaveCount(0);
  await expect(banner).not.toContainText("%");
});

test("offline reference to export", async ({ page }) => {
  // Two real local vision requests can each take up to 180s on an 8 GB Mac.
  test.setTimeout(480000);
  const errors: string[] = [];
  const external: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/*", (r) => {
    const u = new URL(r.request().url());
    if (u.hostname !== "127.0.0.1") {
      external.push(u.host);
      return r.abort();
    }
    return r.continue();
  });
  await page.goto("/");
  await expect(page.getByText("Speech recognition")).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({ path: ".run/dashboard.png" });
  await page.setViewportSize({ width: 1149, height: 979 });
  await page.screenshot({ path: ".run/instagram-dashboard.png" });
  const transferCalls: string[] = [];
  page.on("request", (r) => {
    if (/\/api\/v1\/(network|transfer)/.test(r.url()))
      transferCalls.push(r.url());
  });
  await page.getByRole("button", { name: "Instagram", exact: true }).click();
  await expect(page.locator("h1")).toHaveText("Instagram Import");
  const input = page.getByLabel("Instagram video URL");
  const allow = page.getByLabel(/I have permission/);
  const start = page.getByRole("button", { name: "Import locally" });
  await input.fill("https://www.instagram.com/stories/demo/123/");
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(allow).toBeDisabled();
  await input.fill("https://www.instagram.com/reel/Ab-c123/?igsh=sample");
  await expect(start).toBeDisabled();
  await allow.check();
  await expect(start).toBeEnabled();
  await input.fill("https://www.instagram.com/p/Ab-c123/");
  await expect(allow).not.toBeChecked();
  await expect(start).toBeDisabled();
  await page.getByTitle("YouTube Import", { exact: true }).click();
  await expect(page.getByLabel("Maximum quality · YouTube")).toBeVisible();
  await page.getByTitle("Instagram Import", { exact: true }).click();
  await expect(input).toHaveValue("");
  await page.screenshot({ path: ".run/instagram.png" });
  expect(transferCalls).toEqual([]);
  const choose = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose saved video" }).click();
  await (await choose).setFiles(".run/controlled.mp4");
  await page.setViewportSize({ width: 1440, height: 940 });
  await page.getByLabel("Depth").selectOption("Professional");
  await page.getByRole("button", { name: "Start analysis" }).click();
  await expect(page.getByText("Scenes · 2")).toBeVisible({ timeout: 390000 });
  const finish = page.getByRole("button", { name: "Finish available steps" });
  await finish.click();
  await expect(finish).toHaveCount(0, { timeout: 45000 });
  await page.locator("button.scene").nth(1).click();
  await expect
    .poll(() =>
      page.locator("video").evaluate((v: HTMLVideoElement) => v.currentTime),
    )
    .toBeGreaterThan(5);
  await page.screenshot({ path: ".run/workspace.png" });
  await page.getByText("Review steps", { exact: true }).click();
  await expect(
    page.getByText("Visual descriptions", { exact: true }),
  ).toBeVisible();
  await page.getByText("Review steps", { exact: true }).click();
  await page.getByTitle("Asset Prompts", { exact: true }).click();
  await page.getByLabel("Category", { exact: true }).selectOption("Fonts");
  await page.locator(".assetGrid input").first().check();
  await expect(page.getByText(/1 of \d+ collected/)).toBeVisible();
  await page.getByLabel("Collection status").selectOption("Collected");
  await expect(page.locator(".assetGrid section")).toHaveCount(1);
  await page.screenshot({ path: ".run/assets.png" });
  await page.getByRole("button", { name: "Find tools" }).click();
  await page.getByLabel("Search tools").fill("all assets");
  await page.screenshot({ path: ".run/find-tools.png" });
  await page
    .getByRole("dialog")
    .getByRole("button", { name: /Asset Library/ })
    .click();
  await expect(page.locator(".materialImage")).toHaveCount(2);
  await page.getByLabel("Browse materials").selectOption("Text samples");
  await expect(page.locator(".materialGrid")).toContainText("NEXT STEP");
  await page.screenshot({ path: ".run/materials.png" });
  await downloadScript("Download all assets", "Extracted_Assets.zip");
  await page.getByTitle("Audio Analysis", { exact: true }).click();
  await expect(page.getByLabel("Seek audio timeline")).toBeVisible();
  await page.getByLabel("Seek audio timeline").press("Home");
  await page.screenshot({ path: ".run/audio-map.png" });
  await downloadScript("Audio events CSV", "Audio_Events.csv");
  await page.getByTitle("AI Assistant", { exact: true }).click();
  await page.getByLabel("Search saved evidence").fill("00:05.500");
  await expect(
    page.locator("article").filter({ hasText: "NEXT STEP" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open scene" }).click();
  await expect
    .poll(() =>
      page.locator("video").evaluate((v: HTMLVideoElement) => v.currentTime),
    )
    .toBeGreaterThan(5);
  await page.getByTitle("Transcription", { exact: true }).click();
  await expect(page.getByText(/And so my fellow/i).first()).toBeVisible();
  await page.getByText(/Speaker labels · review/).click();
  page.once("dialog", (dlg) => dlg.accept("Presenter"));
  await page.getByTitle("Set speaker label", { exact: true }).first().click();
  await expect(page.locator(".speech").first()).toContainText("Presenter");
  await downloadScript("Speaker CSV", "Speaker_Transcript.csv");
  expect(readFileSync(".run/Speaker_Transcript.csv", "utf8")).toContain(
    "Presenter,Manual",
  );

  await page
    .locator("select")
    .filter({ has: page.locator('option[value="Subtitle-ready"]') })
    .selectOption("Subtitle-ready");
  await expect(
    page.getByText(/(Word|Segment) timestamps/).first(),
  ).toBeVisible();
  await page
    .locator("main")
    .getByRole("button", { name: "Full Script", exact: true })
    .click();
  const script = page.getByLabel("Full spoken text");
  await expect(page.locator("h1")).toHaveText("Full Script");
  await expect(script).toContainText(/my fellow Americans/i);
  await expect(page.locator("main")).not.toContainText(/\d+:\d\d/);
  await expect(
    page.locator(
      "video, audio, .voiceStats, .minuteRow, .timeline, .timestamp",
    ),
  ).toHaveCount(0);
  const fullText = await script.innerText();
  expect(fullText).not.toContain("Presenter");
  await page.screenshot({ path: ".run/voice-script.png" });
  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: async (value: string) => {
          document.body.dataset.clip = value;
        },
      },
    });
  });
  await page.getByRole("button", { name: "Copy script", exact: true }).click();
  await expect(page.locator("body")).toHaveAttribute("data-clip", fullText);
  async function downloadScript(label: string, filename: string) {
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: label, exact: true }).click();
    const file = await downloading;
    expect(file.suggestedFilename()).toBe(filename);
    await file.saveAs(".run/" + filename);
  }
  await downloadScript("Download TXT", "Full_Voice_Script.txt");
  expect(readFileSync(".run/Full_Voice_Script.txt", "utf8").trim()).toBe(
    fullText,
  );
  await page
    .locator("main")
    .getByRole("button", { name: "Minute Timeline", exact: true })
    .click();
  await expect(script).toHaveCount(0);
  await expect(page.locator(".minuteRow")).toHaveCount(1);
  await page.locator(".minuteRow").first().click();
  await expect
    .poll(() =>
      page.locator("video").evaluate((v: HTMLVideoElement) => v.currentTime),
    )
    .toBeLessThan(1);
  await page.screenshot({ path: ".run/minute-timeline.png" });
  await downloadScript("CSV", "Words_Per_Minute.csv");
  for (const title of [
    "Frame Inspector",
    "Motion Graphics",
    "Visual Effects",
    "Typography",
    "Cinematography",
    "Editing Techniques",
    "Audio Analysis",
    "Color Grading",
    "Asset Prompts",
    "Recreation Blueprint",
    "AI Skills",
    "Style Library",
    "AI Assistant",
    "Settings",
    "Model Manager",
    "System Monitor",
    "Export Center",
  ]) {
    await page.locator('aside button[title="' + title + '"]').click();
    await expect(page.locator("h1")).toHaveText(title);
  }
  await page.setViewportSize({ width: 1149, height: 979 });
  const pdfs = page.getByLabel("Include PDFs");
  await expect(pdfs).not.toBeChecked();
  await page.screenshot({ path: ".run/export-center.png" });
  await downloadScript("Download MD", "Complete_Video_Analysis.md");
  const report = readFileSync(".run/Complete_Video_Analysis.md", "utf8");
  expect(report).toContain(fullText);
  expect(report).toContain("### S002");
  expect(report).toContain("## Recreation blueprint");
  await page.getByRole("button", { name: "Preview & copy" }).click();
  const preview = page.locator("#markdown-preview pre");
  await expect(preview).toHaveText(report);
  await page.getByRole("button", { name: "Copy Markdown" }).click();
  await expect(page.locator("body")).toHaveAttribute("data-clip", report);
  await page.getByLabel("Markdown content").selectOption("S002");
  await expect(preview).toContainText("NEXT STEP");
  await expect(preview).not.toContainText("FIRST STEP");
  await page.getByRole("button", { name: "Copy scene" }).click();
  await downloadScript("Download scene MD", "Scene_S002.md");
  const excerpt = readFileSync(".run/Scene_S002.md", "utf8");
  await expect(page.locator("body")).toHaveAttribute("data-clip", excerpt);
  await page.getByRole("button", { name: "Close preview" }).click();
  const listener = page.waitForEvent("download", { timeout: 45000 });
  await page.getByRole("button", { name: "Download ZIP" }).click();
  const download = await listener;
  expect(download.suggestedFilename()).toBe("Complete_Video_Analysis.zip");
  await download.saveAs(".run/browser-analysis.zip");
  await pdfs.check();
  const withPdfs = page.waitForRequest((req) =>
    req.url().includes("include_pdfs=true"),
  );
  await downloadScript("Download ZIP", "Complete_Video_Analysis.zip");
  await withPdfs;
  await page.reload();
  await page.getByTitle("Export Center", { exact: true }).click();
  await expect(pdfs).toBeChecked();
  await page.getByTitle("Dashboard", { exact: true }).click();
  const shortcut = page.getByRole("button", {
    name: "Full Script for controlled",
    exact: true,
  });
  await expect(shortcut).toBeVisible();
  await page.screenshot({ path: ".run/script-shortcut.png" });
  await shortcut.click();
  await expect(script).toHaveText(fullText);
  await expect(page.locator("main")).not.toContainText(/\d+:\d\d/);
  await page.getByTitle("Project History", { exact: true }).click();
  await shortcut.click();
  await expect(script).toHaveText(fullText);
  await page.setViewportSize({ width: 1440, height: 940 });
  await page.getByTitle("Project History", { exact: true }).click();
  await expect(page.locator("button.projectname").first()).toBeVisible();
  await page.locator(".projectname").first().click();
  await expect(page.getByText("Scenes · 2")).toBeVisible();
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText(/No new backup/)).toBeVisible();
  await dialog.getByText("Keep project").click();
  await page.locator('aside button[title="Export Center"]').click();
  await page
    .getByRole("button", { name: "Save all & delete", exact: true })
    .click();
  await expect(dialog.getByText("Reference frames")).toBeVisible();
  await page.screenshot({ path: ".run/storage.png" });
  await dialog.getByRole("button", { name: "Save all & delete" }).click();
  await expect(dialog.getByText("Backup verified")).toBeVisible({
    timeout: 35000,
  });
  const saved = await dialog.locator(".backupPath span").innerText();
  expect(saved).toContain("/.run/browser-backups-");
  await page.screenshot({ path: ".run/confirmed.png" });
  await dialog
    .getByRole("button", { name: "Delete project", exact: true })
    .click();
  await expect(page.getByText("No projects yet")).toBeVisible();
  await page.locator("input[type=file]").setInputFiles(saved);
  const restored = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/v1/projects") && r.request().method() === "POST",
    { timeout: 45000 },
  );
  await page.getByRole("button", { name: "Restore project" }).click();
  expect((await restored).ok()).toBeTruthy();
  await expect(page.getByText("Scenes · 2")).toBeVisible({ timeout: 15000 });
  await page.getByTitle("Asset Prompts", { exact: true }).click();
  await expect(page.getByText(/1 of \d+ collected/)).toBeVisible();
  await page.locator('aside button[title="Project History"]').click();
  await page
    .getByRole("button", { name: "Manage storage for controlled" })
    .click();
  await dialog.getByRole("button", { name: "Save all", exact: true }).click();
  await expect(dialog.getByText("Backup verified")).toBeVisible({
    timeout: 35000,
  });
  const copy = await dialog.locator(".backupPath span").innerText();
  expect(copy).not.toBe(saved);
  await dialog.getByRole("button", { name: "Done" }).click();
  await expect(page.locator("button.projectname")).toHaveCount(1);
  await page.getByRole("button", { name: "Delete controlled" }).click();
  await dialog
    .getByRole("button", { name: "Delete project", exact: true })
    .click();
  await expect(page.getByText("No projects yet")).toBeVisible();
  expect(errors).toEqual([]);
  expect(external).toEqual([]);
});

test("Full Script transcribes a fresh import once, then reuses the saved text", async ({
  page,
}) => {
  await page.request.get("/api/v1/session");
  const upload = await page.request.post("/api/v1/projects", {
    headers: { "X-Kewat": "local" },
    multipart: {
      file: {
        name: "new-recording.mp4",
        mimeType: "video/mp4",
        // A distinct MP4 free box avoids duplicate detection after a restore.
        buffer: Buffer.concat([
          readFileSync(".run/controlled.mp4"),
          Buffer.from([0, 0, 0, 12, 102, 114, 101, 101, 1, 2, 3, 4]),
        ]),
      },
    },
  });
  expect(upload.ok()).toBeTruthy();
  const jobs: string[] = [];
  page.on("request", (req) => {
    if (req.url().endsWith("/analysis")) jobs.push(req.postData() || "");
  });
  await page.goto("/");
  const open = page.getByRole("button", {
    name: "Full Script for new-recording",
    exact: true,
  });
  await expect(open).toBeVisible();
  expect(jobs).toHaveLength(0);
  await open.click();
  const script = page.getByLabel("Full spoken text");
  await expect(script).toContainText(/my fellow Americans/i, {
    timeout: 60000,
  });
  await expect(page.locator("main")).not.toContainText(/\d+:\d\d/);
  await page.getByTitle("Dashboard", { exact: true }).click();
  await open.click();
  await expect(script).toContainText(/my fellow Americans/i);
  const spoken = await script.innerText();
  await page
    .locator("main")
    .getByRole("button", { name: "Voice Studio", exact: true })
    .click();
  await expect(page.getByLabel("Narration script")).toHaveValue(spoken);
  expect(jobs).toHaveLength(1);
  expect(JSON.parse(jobs[0])).toMatchObject({
    modules: ["transcription"],
    fill_missing: true,
    force: [],
  });
});

test("download video saves the original bytes before analysis", async ({
  page,
}) => {
  // An empty MP4 free box keeps this upload distinct from other fixture imports.
  const bytes = Buffer.concat([
    readFileSync(".run/controlled.mp4"),
    Buffer.from([0, 0, 0, 8, 102, 114, 101, 101]),
  ]);
  await page.request.get("/api/v1/session");
  const upload = await page.request.post("/api/v1/projects", {
    headers: { "X-Kewat": "local" },
    multipart: {
      file: { name: "वीडियो: Test.mp4", mimeType: "video/mp4", buffer: bytes },
    },
  });
  expect(upload.ok()).toBeTruthy();
  const { id } = await upload.json();
  // Exercise import history without a network transfer.
  await page.route("**/api/v1/events", (route) =>
    route.fulfill({ status: 204 }),
  );
  await page.route("**/api/v1/state", async (route) => {
    const response = await route.fetch();
    const state = await response.json();
    state.jobs = ["instagram", "youtube"].map((platform) => ({
      id: platform,
      project: id,
      platform,
      kind: "import",
      status: "complete",
    }));
    state.projects.push({
      id: "audio",
      name: "Audio only",
      created: 1,
      meta: { filename: "audio.wav", audio: "pcm", video: null },
    });
    await route.fulfill({ response, json: state });
  });
  const requests: string[] = [];
  page.on("request", (req) => {
    if (req.method() !== "GET") requests.push(req.url());
  });
  await page.goto("/");
  const mediaPath = "/api/v1/projects/" + id + "/media";
  const video = page.getByRole("link", { name: /Download video for वीडियो/ });
  await expect(video).toHaveAttribute("href", mediaPath);
  await expect(
    page.getByRole("link", { name: /Download video for Audio only/ }),
  ).toHaveCount(0);
  await page.getByTitle("Project History", { exact: true }).click();
  await expect(video).toHaveAttribute("href", mediaPath);
  await page
    .locator("button.projectname")
    .filter({ hasText: "वीडियो" })
    .click();
  const download = page.getByRole("link", {
    name: "Download video",
    exact: true,
  });
  await expect(download).toBeVisible();
  for (const width of [1149, 820, 390]) {
    await page.setViewportSize({ width, height: 850 });
    await expect(download).toBeInViewport();
    expect(
      await page
        .locator(".heading")
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
  }
  const saving = page.waitForEvent("download", { timeout: 10000 });
  await download.click();
  const file = await saving;
  expect(file.suggestedFilename()).toBe("वीडियो_ Test.mp4");
  expect(readFileSync((await file.path())!).equals(bytes)).toBe(true);
  await page.getByTitle("Export Center", { exact: true }).click();
  await expect(download).toHaveAttribute("href", mediaPath);
  for (const name of ["Instagram Import", "YouTube Import"]) {
    await page.getByTitle(name, { exact: true }).click();
    await expect(video).toHaveAttribute("href", mediaPath);
  }
  expect(requests).toEqual([]);
});

test("a cancelled Instagram import no longer says it is waiting", async ({
  page,
}) => {
  await page.route("**/api/v1/events", (route) =>
    route.fulfill({ status: 204 }),
  );
  await page.route("**/api/v1/state", async (route) => {
    const response = await route.fetch();
    const job = {
      id: "stopped",
      kind: "import",
      platform: "instagram",
      status: "cancelled",
      stage: "Waiting",
    };
    await route.fulfill({
      response,
      json: { ...(await response.json()), jobs: [job] },
    });
  });
  await page.goto("/");
  await page.getByTitle("Instagram Import", { exact: true }).click();
  await expect(page.locator(".job")).toContainText("cancelled");
  await expect(page.locator(".job")).not.toContainText("Waiting");
  await page
    .getByLabel("Instagram video URL")
    .fill("https://www.instagram.com/reel/Ab-c123/");
  await page.getByLabel(/I have permission/).check();
  await expect(
    page.getByRole("button", { name: "Import locally" }),
  ).toBeEnabled();
});

test("Full Script offers a Hindi retry for a saved Urdu-script passage", async ({
  page,
}) => {
  await page.request.get("/api/v1/session");
  const upload = await page.request.post("/api/v1/projects", {
    headers: { "X-Kewat": "local" },
    multipart: {
      file: {
        name: "hindi-example.mp4",
        mimeType: "video/mp4",
        buffer: Buffer.concat([
          readFileSync(".run/controlled.mp4"),
          Buffer.from([0, 0, 0, 9, 102, 114, 101, 101, 0]),
        ]),
      },
    },
  });
  const { id } = await upload.json();
  await page.route("**/api/v1/projects/" + id, async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: {
        ...(await response.json()),
        voice: { text: "یہ ویڈیو", edited_segments: 0 },
      },
    });
  });
  await page.route("**/projects/*/analysis", (route) =>
    route.fulfill({ json: { id: "hindi-retry" } }),
  );
  await page.goto("/");
  await page.getByTitle("Settings", { exact: true }).click();
  await expect(page.getByLabel(/Hindi \(Devanagari\)/)).toBeChecked();
  await page.getByTitle("Dashboard", { exact: true }).click();
  await page
    .getByRole("button", { name: "Full Script for hindi-example" })
    .click();
  const retry = page.getByRole("button", { name: "हिंदी में लिखें" });
  await expect(retry).toBeVisible();
  const request = page.waitForRequest((req) => req.url().endsWith("/analysis"));
  await retry.click();
  expect((await request).postDataJSON()).toMatchObject({
    language: "hi",
    hindi_script: true,
    force: ["transcription"],
    fill_missing: true,
  });
});

test("YouTube SEO works from a topic without uploading a file", async ({
  page,
}) => {
  await page.route("**/api/v1/state", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), projects: [], jobs: [] },
    });
  });
  await page.route("**/api/v1/events", (route) =>
    route.fulfill({ status: 204 }),
  );
  await page.goto("/");
  await page
    .locator(".creatorShortcuts")
    .getByRole("button", { name: /SEO Generator/ })
    .click();
  await expect(
    page.getByRole("button", { name: "Generate SEO" }),
  ).toBeDisabled();
  await page.getByLabel("Video topic").fill("मोबाइल फोटोग्राफी");
  await page.getByLabel("Focus keywords").fill("कैमरा, फोटो, कैमरा");
  await page.getByLabel("SEO language").selectOption("Hindi");
  await page.getByRole("button", { name: "Generate SEO" }).click();
  await expect(page.getByLabel("Title 1", { exact: true })).toHaveValue(
    /मोबाइल फोटोग्राफी/,
  );
  await expect(page.getByLabel("Hashtags", { exact: true })).toHaveValue(
    /#कैमरा/,
  );
  await page.screenshot({
    path: ".run/creator-checks/topic.png",
    fullPage: true,
  });
});

test("Project SEO and per-shot prompts persist and match the downloaded text", async ({
  page,
}) => {
  await page.request.get("/api/v1/session");
  const upload = await page.request.post("/api/v1/projects", {
    headers: { "X-Kewat": "local" },
    multipart: {
      file: {
        name: "creator-demo.mp4",
        mimeType: "video/mp4",
        buffer: Buffer.concat([
          readFileSync(".run/controlled.mp4"),
          Buffer.from([0, 0, 0, 10, 102, 114, 101, 101, 0, 0]),
        ]),
      },
    },
  });
  expect(upload.ok()).toBeTruthy();
  const { id } = await upload.json();
  const requests: string[] = [];
  page.on("request", (r) => {
    if (new URL(r.url()).hostname !== "127.0.0.1") requests.push(r.url());
  });
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: async (value: string) => {
          document.body.dataset.clip = value;
        },
      },
    }),
  );
  await page.goto("/");
  await page
    .getByRole("button", { name: "Full Script for creator-demo" })
    .waitFor();
  await page.screenshot({ path: ".run/creator-checks/dashboard.png" });
  await page
    .locator(".creatorShortcuts")
    .getByRole("button", { name: /SEO Generator/ })
    .click();
  await page.getByLabel("Video topic").fill("Light for indoor plants");
  await page.getByLabel("Focus keywords").fill("Plant care, window light");
  await page.getByRole("button", { name: "Generate SEO" }).click();
  const title = page.getByLabel("Title 1", { exact: true });
  await expect(title).toHaveValue(/Light for indoor plants/, {
    timeout: 15000,
  });
  const edited = "Three ways to light indoor plants";
  await title.fill(edited);
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText(/Edited · English/)).toBeVisible();
  await page.getByRole("button", { name: "Copy title 1" }).click();
  await expect(page.locator("body")).toHaveAttribute("data-clip", edited);
  const seoFile = page.waitForEvent("download");
  await page.getByRole("button", { name: "MD", exact: true }).click();
  expect(readFileSync((await (await seoFile).path())!, "utf-8")).toContain(
    edited,
  );
  await page.getByTitle("Scene to AI Prompt", { exact: true }).click();
  await page
    .getByRole("button", { name: "Analyze scenes", exact: true })
    .click();
  const first = page.getByRole("button", { name: "Prompts for S001" });
  await expect(first).toHaveAttribute("aria-pressed", "true", {
    timeout: 60000,
  });
  await expect(page.locator(".promptCard").first()).toContainText("FIRST STEP");
  await page.getByRole("button", { name: "Prompts for S002" }).click();
  await expect(page.locator(".promptCard").first()).toContainText("NEXT STEP");
  await page.getByLabel("Visual style").selectOption("Cinematic");
  await page.getByLabel("Aspect ratio").selectOption("9:16");
  await page.getByLabel("Creative direction").fill("Warm evening light");
  await page.getByRole("button", { name: "Apply to all" }).click();
  const video = page.locator(".promptCard p").last();
  await expect(video).toContainText("5.5-second 9:16 shot");
  await expect(video).toContainText("Warm evening light");
  await page
    .getByRole("button", { name: "Copy video prompt", exact: true })
    .click();
  await expect(page.locator("body")).toHaveAttribute(
    "data-clip",
    await video.innerText(),
  );
  await page.screenshot({ path: ".run/creator-checks/prompts.png" });
  const getting = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download all MD" }).click();
  const file = await getting;
  expect(file.suggestedFilename()).toBe("Scene_AI_Prompts.md");
  const all = readFileSync((await file.path())!, "utf8");
  expect(all).toContain("FIRST STEP");
  expect(all).toContain(await video.innerText());
  await page.getByRole("button", { name: "View scene" }).click();
  await expect(page.locator(".scene.current")).toContainText("S002");
  await page.reload();
  await page.getByTitle("SEO Generator", { exact: true }).click();
  await expect(title).toHaveValue(edited);
  const md = await page.request.get("/api/v1/projects/" + id + "/markdown");
  const text = await md.json();
  expect(text).toContain(edited);
  expect(text).toContain("Warm evening light");
  for (const view of ["Scene to AI Prompt", "SEO Generator"]) {
    await page.getByTitle(view, { exact: true }).click();
    await page.setViewportSize({ width: 390, height: 850 });
    await expect(page.locator(".creator")).toBeVisible();
    await expect
      .poll(() =>
        page.locator("main").evaluate((el) => el.scrollWidth <= el.clientWidth),
      )
      .toBe(true);
    await page.screenshot({
      path:
        ".run/creator-checks/" +
        (view === "SEO Generator" ? "seo" : "shots") +
        "-mobile.png",
    });
  }
  expect(requests).toEqual([]);
});

test("Scene to AI Prompt imports a first video without starting a full analysis", async ({
  page,
}) => {
  let imported = false;
  await page.route("**/api/v1/state", async (route) => {
    const response = await route.fetch();
    if (imported) return route.fulfill({ response });
    await route.fulfill({
      response,
      json: { ...(await response.json()), projects: [], jobs: [] },
    });
  });
  const analyses: string[] = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/analysis")) analyses.push(r.url());
  });
  await page.goto("/");
  await page
    .locator(".creatorShortcuts")
    .getByRole("button", { name: /Scene to AI Prompt/ })
    .click();
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose video", exact: true }).click();
  imported = true;
  await (
    await chooser
  ).setFiles({
    name: "direct-scene-demo.mp4",
    mimeType: "video/mp4",
    buffer: Buffer.concat([
      readFileSync(".run/controlled.mp4"),
      Buffer.from([0, 0, 0, 11, 102, 114, 101, 101, 0, 0, 0]),
    ]),
  });
  await expect(
    page.getByRole("button", { name: "Analyze scenes", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".heading")).toContainText("direct-scene-demo");
  expect(analyses).toEqual([]);
});

test("Voice Studio saves only a selected audio clip and forgets it independently", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const external: string[] = [];
  page.on("request", (r) => {
    if (r.url().startsWith("http") && new URL(r.url()).hostname !== "127.0.0.1")
      external.push(r.url());
  });
  await page.goto("/");
  await page
    .locator(".creatorShortcuts")
    .getByRole("button", { name: /Voice Studio/ })
    .click();
  await page.getByRole("button", { name: "Try a Hindi example" }).click();
  await expect(page.getByLabel("Narration script")).toHaveValue(/नमस्कार/);
  const n = 13 * 24000;
  const audio = Buffer.alloc(44 + 2 * n);
  audio.write("RIFF", 0);
  audio.writeUInt32LE(audio.length - 8, 4);
  audio.write("WAVEfmt ", 8);
  audio.writeUInt32LE(16, 16);
  audio.writeUInt16LE(1, 20);
  audio.writeUInt16LE(1, 22);
  audio.writeUInt32LE(24000, 24);
  audio.writeUInt32LE(48000, 28);
  audio.writeUInt16LE(2, 32);
  audio.writeUInt16LE(16, 34);
  audio.write("data", 36);
  audio.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++)
    audio.writeInt16LE(Math.round(4000 * Math.sin(i * 0.032)), 44 + 2 * i);
  await page.getByLabel("Voice sample", { exact: true }).setInputFiles({
    name: "sample.wav",
    mimeType: "audio/wav",
    buffer: audio,
  });
  await expect(page.getByLabel("Selected clip")).toBeVisible();
  const save = page.getByRole("button", { name: "Save voice" });
  await page.getByLabel("Voice name").fill("Studio test");
  await page
    .getByLabel("Words in this clip")
    .fill("A synthetic signal for the private sample form.");
  await expect(save).toBeDisabled();
  await page.getByRole("checkbox", { name: /permission to use/ }).check();
  await save.click();
  await expect(page.getByText("Original sample · 10.0 s")).toBeVisible();
  const player = page.getByLabel("Original voice sample", { exact: true });
  await expect
    .poll(() => player.evaluate((el: HTMLAudioElement) => el.duration))
    .toBe(10);
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 930 });
    expect(
      await page
        .locator("main")
        .evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    ).toBe(true);
  }
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete voice", exact: true }).click();
  await expect(page.getByText("Add a voice", { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
  expect(external).toEqual([]);
});

test("Voice Studio deep link waits for the session cookie on first visit", async ({
  page,
}) => {
  const errors: number[] = [];
  page.on("response", (r) => {
    if (r.url().endsWith("/api/v1/studio") && !r.ok()) errors.push(r.status());
  });
  let resume!: () => void;
  const gate = new Promise<void>((resolve) => {
    resume = resolve;
  });
  await page.route("**/api/v1/session", async (route) => {
    await gate;
    await route.continue();
  });
  await page.goto("/#voice-studio", { waitUntil: "domcontentloaded" });
  try {
    await expect(page.getByText("Connecting to Voice Studio…")).toBeVisible();
  } finally {
    resume();
  }
  await expect(page.getByLabel("Narration script")).toBeVisible();
  expect(errors).toEqual([]);
});

test("Voice Studio can preview a simulated microphone recording without saving it", async ({
  page,
}) => {
  // Feed the browser a generated signal. Never request a system microphone.
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, "getUserMedia", {
      value: async () => {
        const ctx = new AudioContext();
        const output = ctx.createMediaStreamDestination();
        const oscillator = ctx.createOscillator();
        oscillator.connect(output);
        oscillator.start();
        await ctx.resume();
        return output.stream;
      },
    });
  });
  await page.goto("/#voice-studio");
  await page.getByRole("button", { name: "Record", exact: true }).click();
  const stop = page.getByRole("button", { name: "Stop recording" });
  await expect(stop).toBeVisible();
  // Capture longer than the three-second minimum in real time.
  await page.waitForTimeout(3650);
  await stop.click();
  const player = page.getByLabel("Selected clip");
  await expect(player).toBeVisible();
  await expect
    .poll(() =>
      player.evaluate((element: HTMLAudioElement) => element.duration),
    )
    .toBeGreaterThanOrEqual(3);
  await expect(page.getByRole("button", { name: "Save voice" })).toBeDisabled();
});
