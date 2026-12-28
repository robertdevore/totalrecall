# TotalRecall · Find the decision in Slack

[Watch the film](https://kujo-totalrecall-d79b2b3.devio-digital.workers.dev/) · [Read the transcript](transcript.txt) · [Inspect the results](proof.json)

An agent needs to know when a team can ship. The answer depends on QA approval. This 36-second film follows the original wording from a sample Slack export into a local JSON record.

## Replay the example

Run `node check.mjs` from this directory with Kujo, Bash, Node, jq, FFmpeg and ffprobe on PATH. Set KUJO_BIN to the absolute path of the Kujo executable if needed. The [replay](replay.mjs) writes a sample export and demo.conf in a temporary directory, invokes the real CLI twice with shared state and removes the directory on exit. No Slack account is involved.

The platform filter excludes the design discussion. Two matching platform threads produce one record. The agent uses jq to read the source ID and body by project tag. TotalRecall performs the import, filtering and duplicate detection. The agent reads the resulting file separately. The second run imports zero records. The film animates selected fields. Run IDs and import timestamps are omitted from the saved results.

## Production

The moving calendar, perforated tickets and counters build on the [Eval Bloodshot paper feed](https://github.com/kujolang/eval/tree/main/docs/media/eval). The opening uses the [TotalRecall hero](https://kujolang.ai/images/totalrecall-global-memory-97c41526d9ee.webp). Departure Mono and the original Kujo mark follow the Kujo site. Nine ElevenLabs Siren v4 takes play over an original Sound instrumental.

Run `npm ci` and `bash render.sh preview` for stills. For a full rebuild, restore the private takes folder or copy script.json to voice.json and explicitly authorize paid speech generation with `node narrate.mjs --allow-tts`. Run `bash render.sh`, then `node check.mjs`. An authenticated `bash share/deploy.sh` publishes the player.
