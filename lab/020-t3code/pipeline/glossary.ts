import { mkdirSync, writeFileSync } from "node:fs";
const { workflow, agent, ask, step, stop, title } = T3;
const project = process.cwd(); // the folder `t3 serve` runs in: holds fixtures/ and out/

workflow(
  "glossary",
  { version: 1, payload: Schema.Struct({ term: Schema.String }) },
  Effect.fn(function* ({ term }) {
    yield* title(`Glossary: ${term}`);
    let feedback = "";
    for (const attempt of [1, 2]) {
      const { value: draft } = yield* agent(`writer-${attempt}`, {
        project,
        brief: `Write a glossary page in Markdown for the marketing term ${term}: a "# " heading, a definition under 60 words, one worked example with numbers, and three related terms. Do not read or write files; submit the page text. ${feedback}`,
        returns: Schema.Struct({ page: Schema.String }),
        timeout: "5 minutes",
      });
      const { value: check } = yield* agent(`checker-${attempt}`, {
        project,
        brief: `Read fixtures/existing.md. Reject the draft below if it defines the same term as a page there or repeats its text; sharing only the layout is fine. Change no files.\n\n${draft.page}`,
        returns: Schema.Struct({ approved: Schema.Boolean, reason: Schema.String }),
        timeout: "5 minutes",
      });
      if (!check.approved) {
        feedback = `A checker rejected the last draft: ${check.reason}`;
        continue;
      }
      const answer = yield* ask("publish", { title: `Publish ${term}?`, choices: ["publish", "hold"], data: draft });
      if (Option.isNone(answer) || answer.value.choice !== "publish") return yield* stop("not approved");
      return yield* step("publisher", { returns: Schema.String }, Effect.sync(() => {
        const file = `out/${term.toLowerCase()}.md`;
        mkdirSync(`${project}/out`, { recursive: true });
        writeFileSync(`${project}/${file}`, draft.page.trim() + "\n");
        return file;
      }));
    }
    return yield* stop(`rejected twice. ${feedback}`);
  }),
);
