import { createCanvas, loadImage } from "@napi-rs/canvas";
import { readFileSync, writeFileSync } from "node:fs";
import { once } from "node:events";
import { logo } from "./brand.mjs";

const W = 1920,
  H = 1080,
  canvas = createCanvas(W, H),
  c = canvas.getContext("2d");
const hero = await loadImage("hero.webp");
const proof = JSON.parse(readFileSync("proof.json", "utf8"));
const ink = "#090909",
  white = "#fff",
  gray = "#dedede";
const clamp = (x) => Math.max(0, Math.min(1, x));
const ease = (x) => 1 - (1 - clamp(x)) ** 4;
function box(x, y, w, h, col = ink) {
  c.fillStyle = col;
  c.fillRect(x, y, w, h);
}
function text(str, x, y, size, col = ink, align = "left") {
  c.font = size + 'px "Departure Mono"';
  c.fillStyle = col;
  c.textAlign = align;
  c.fillText(String(str), x, y);
}
const { first, again, record, threads } = proof;
function strip(x, y, w, h, bg, fg, shift = 0) {
  box(x, y, w, h, bg);
  for (let i = 0; i < h - 22; i += 36)
    for (const edge of [x + 16, x + w - 28]) {
      const yy = y + i + (shift % 36);
      if (yy < y + h - 20) box(edge, yy + 6, 12, 12, fg);
    }
}
async function draw(t) {
  const n = Math.floor(t / 4),
    u = t % 4,
    p = ease(u / 0.62);
  const dark = [1, 3, 4, 6].includes(n),
    f = dark ? white : ink,
    b = dark ? ink : white;
  box(0, 0, W, H, b);
  const line = (s, x, y, size, delay = 0, color = f) => {
    const q = ease((u - delay) / 0.63);
    c.globalAlpha = q;
    text(s, x + (1 - q) * 135, y, size, color);
    c.globalAlpha = 1;
  };
  const label = (s, x, y, z = 42) => {
    box(x, y - z - 13, s.length * z * 0.62 + 49, z + 36, f);
    text(s, x + 22, y, z, b);
  };
  if (!n) {
    c.drawImage(hero, -45 * u, -160, 2090 + 45 * u, 1394);

    line("Find the", 107, 401, 143);
    line("decision", 107, 575, 143, 0.13);
    line("in Slack.", 107, 749, 143, 0.25);
    if (u > 0.75) label("TotalRecall", 110, 870, 55);
  } else if (n === 1) {
    for (let j = -4; j < 6; j++) {
      const y = 440 + j * 159 + (1 - ease(u / 1.2)) * 803;
      strip(1150, y, 645, 148, white, ink);
      text(
        ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"][(j + 10) % 7],
        1250,
        y + 108,
        91,
      );
      for (let k = 0; k < 15; k++)
        box(1510 + k * 12, y + 34, 2 + ((k * 7) % 9), 80);
    }
    box(1090, 434, 40, 152, f);
    line("When can", 107, 410, 161);
    line("we ship?", 107, 609, 161, 0.16);
    line("What has to happen first?", 110, 819, 58, 1.28);
  } else if (n === 2) {
    line("3 Slack threads", 105, 295, 146);
    threads.forEach(({ channel, title, id }, i) => {
      let x = 108 + 1460 * (1 - ease((u - 0.23 * i) / 0.74)),
        y = 367 + i * 185;
      strip(x, y, 1704, 161, ink, white);
      text(id, x + 80, y + 104, 51, white);
      text("#" + channel, x + 514, y + 104, 53, white);
      text(title, x + 997, y + 104, 62, white);
    });
  } else if (n === 3) {
    c.save();
    c.translate(1124, 199);
    c.rotate(0.064);
    c.drawImage(
      await loadImage("frames/" + Math.min(32, Math.floor(u * 13)) + ".png"),
      0,
      0,
      1120,
      630,
    );
    c.restore();
    line("Import locally", 105, 332, 112);
    line("./scripts/totalrecall slack import", 110, 498, 47, 0.25);
    line("--config demo.conf --output json", 110, 578, 47, 0.38);
    label("project filter    platform", 110, 782, 51);
  } else if (n === 4) {
    const rows = [
      ["thread_a", "imported", first.imported],
      ["thread_b", "skipped_duplicates", first.skipped_duplicates],
      ["thread_c", "skipped_filtered", first.skipped_filtered],
    ];
    rows.forEach(([id, key, count], i) => {
      const y = 224 + i * 224,
        x = 101,
        q = ease((u - [0.2, 0.75, 2.05][i]) / 0.52);
      strip(x, y, 1718, 201, white, ink);
      text(id, x + 81, y + 125, 62);
      box(579, y + 17, 3, 167);
      c.save();
      c.beginPath();
      c.rect(598, y, 1150 * q, 201);
      c.clip();
      text(key, 661, y + 123, 67);
      text(count, 1631, y + 133, 94);
      c.restore();
    });
  } else if (n === 5) {
    line("Read one record.", 108, 289, 139);
    strip(109, 368, 1700, 506, ink, white, u * 45);
    line("jq -sr   /   local-index   /   JSON", 196, 477, 52, 0.12, white);
    box(196, 527, 1508 * p, 2, white);
    [
      ["title", record.title],
      ["source_id", record.source_id],
      ["tag", record.tags.at(-1)],
    ].forEach(([key, val], i) => {
      line(key, 196, 628 + 89 * i, 59, 0.3 + i * 0.18, gray);
      line(val, 735, 628 + 89 * i, 59, 0.38 + i * 0.18, white);
    });
  } else if (n === 6) {
    line("Maya    /    #platform", 110, 300, 56);
    const quote = proof.answer.split("\n").at(-1),
      split = quote.indexOf(" after");
    line(quote.slice(0, split), 105, 521, 172, 0.18);
    line(quote.slice(split + 1), 105, 714, 137, 0.83);
    box(112, 760, 1520 * ease((u - 1.26) / 0.8), 9, f);
    line(
      "Slack   /   " + record.source_id + "   /   2026-06-01",
      110,
      882,
      47,
      1.5,
    );
  } else if (n === 7) {
    line("Run it again.", 110, 292, 142);
    const q = ease((u - 0.62) / 0.88);
    for (let i = 0; i < 2; i++) {
      const x = 110 + i * 858;
      strip(x, 363, 839, 491, ink, white, u * 100);
      text(i ? "SECOND IMPORT" : "FIRST IMPORT", x + 65, 469, 50, white);
      c.save();
      c.beginPath();
      c.rect(x + 44, 504, 710, 310);
      c.clip();
      if (!i) text(first.imported, x + 82, 793, 325, white);
      else {
        text(first.imported, x + 82, 793 + 335 * q, 325, white);
        text(again.imported, x + 82, 458 + 335 * q, 325, white);
      }
      c.restore();
      text(i ? "new records" : "new record", x + 336, 758, 52, white);
    }
  } else {
    logo(c, 580, 262, 248);
    text("Kujo", 890, 467, 167);
    text("TotalRecall", 960, 664, 92, ink, "center");
    text("kujolang.ai/ecosystem/totalrecall/", 960, 790, 46, ink, "center");
  }
  if (n < 8) {
    box(0, 0, W, 131, b);
    box(0, 949, W, 131, b);
    text("KUJO   /   TotalRecall", 108, 85, 37, f);
    text(
      [
        "LOCAL KNOWLEDGE",
        "AGENT QUESTION",
        "SAMPLE EXPORT",
        "LOCAL CLI",
        "IMPORT REPORT",
        "AGENT LOOKUP",
        "SOURCE MESSAGE",
        "SAME LOCAL STATE",
      ][n],
      1810,
      85,
      36,
      f,
      "right",
    );
    for (let i = 0; i < 64; i++)
      box(110 + i * 26.7, 1002, 17, i < t * 2 ? 28 : 4, f);
    if (n && u < 0.23) strip(0, -H * ease(u / 0.23), W, H, f, b);
  }
}
if (process.argv.includes("preview")) {
  for (let i = 0; i < 9; i++) {
    await draw(i * 4 + 2.8);
    writeFileSync("shot" + i + ".png", canvas.toBuffer("image/png"));
  }
} else
  for (let i = 0; i < 864; i++) {
    await draw(i / 24);
    if (!process.stdout.write(canvas.data()))
      await once(process.stdout, "drain");
  }
