import { execFileSync } from "node:child_process";
import {
  mkdtempSync,
  readFileSync,
  writeFileSync,
  readdirSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import assert from "node:assert/strict";
const dir = mkdtempSync(join(tmpdir(), "recall-film-"));
const thread = (id, hour, title, channel, text) => ({
  id,
  title,
  channel,
  created_at: "2026-06-01T" + hour + ":00:00Z",
  participants: ["Maya"],
  messages: [{ user: "Maya", text }],
});
const release = [
  "Release window",
  "platform",
  "Ship Thursday after QA signs off.",
];
const threads = [
  thread("thread_a", 10, ...release),
  thread("thread_b", 11, ...release),
  thread("thread_c", 12, "Logo review", "design", "Use the square mark."),
];
try {
  writeFileSync(dir + "/slack.json", JSON.stringify({ threads }));
  writeFileSync(
    dir + "/demo.conf",
    `TOTALRECALL_PROVIDER=slack
TOTALRECALL_DESTINATION=local-index
TOTALRECALL_SLACK_EXPORT_PATH=${dir}/slack.json
TOTALRECALL_LOCAL_INDEX_DIR=${dir}/index
TOTALRECALL_STATE_PATH=${dir}/state.json
TOTALRECALL_FILTER_PROJECTS=platform
TOTALRECALL_TAG_PROFILE=engineering
TOTALRECALL_TAG_FROM_PROJECTS=1
`,
  );
  function run() {
    const r = JSON.parse(
      execFileSync(
        "bash",
        [
          resolve("../../scripts/totalrecall"),
          "slack",
          "import",
          "--config",
          "demo.conf",
          "--output",
          "json",
        ],
        {
          cwd: dir,
          env: {
            PATH: process.env.PATH,
            HOME: dir,
            KUJO_BIN: process.env.KUJO_BIN || "kujo",
          },
        },
      ),
    );
    return r.counts;
  }
  const first = run(),
    again = run();
  const files = readdirSync(dir + "/index").filter((f) => f.endsWith(".json"));
  assert.equal(files.length, 1);
  const record = JSON.parse(readFileSync(dir + "/index/" + files[0]));
  assert.deepEqual(
    [
      first.imported,
      first.skipped_duplicates,
      first.skipped_filtered,
      again.imported,
    ],
    [1, 1, 1, 0],
  );
  const { title, body, source, source_id, tags } = record;
  assert.ok(body.includes(release[2]) && tags.includes("project:platform"));
  const query =
    '.[] | select(.tags | index("project:platform")) | .source_id, .body';
  const answer = execFileSync(
    "jq",
    ["-sr", query, dir + "/index/" + files[0]],
    { encoding: "utf8" },
  ).trim();
  assert.equal(answer, source_id + "\n" + body.trim());
  const proof = {
    threads,
    first,
    again,
    record: { title, body, source, source_id, tags },
    query,
    answer,
  };
  if (process.argv.includes("--record"))
    writeFileSync("proof.json", JSON.stringify(proof, null, 2) + "\n");
  assert.deepEqual(proof, JSON.parse(readFileSync("proof.json")));
  console.log("Verified Slack fixture, two imports, local index and jq lookup");
} finally {
  rmSync(dir, { recursive: true, force: true });
}
