const $ = (selector) => document.querySelector(selector);
const question = $("#question");
const styles = [...document.querySelectorAll(".style")];
const versions = [...document.querySelectorAll(".version")];
const GAP_WORDS = {
  words: { lower: "shorter answers", higher: "longer answers", unit: "words" },
  grade: { lower: "simpler answers", higher: "harder-to-read answers", unit: "school grade" },
};

let run = null;      // the current run: names, texts and answers so far
let rewriteId = 0;   // lets us ignore a slow reply that a newer one replaced
let timer;

// Always use textContent for outside text. innerHTML would run any code in it.
function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function post(url, data) {
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

// ---------- Rewriting the question ----------

async function rewrite(which = [0, 1]) {
  clearTimeout(timer);
  timer = null;
  const id = ++rewriteId;
  $("#original").textContent = question.value.trim();
  const reply = await post("/api/rewrite", {
    question: question.value,
    styles: which.map((i) => styles[i].value),
  });
  if (!reply.ok) throw new Error("The question couldn't be rewritten. Reload the page and try again.");
  const data = await reply.json();
  if (id !== rewriteId) return;
  which.forEach((i, n) => { versions[i].value = data.versions[n]; });
}

const showProblem = (error) => {
  $("#problem").textContent = error instanceof TypeError
    ? "Lost contact with the site. Check that python app.py is still running." : error.message;
};

question.addEventListener("input", () => {
  $("#original").textContent = question.value.trim();
  clearTimeout(timer);
  timer = setTimeout(() => rewrite().catch(showProblem), 250);
});
styles.forEach((select, i) => select.addEventListener("change", () => {
  // If the question is also waiting to be rewritten, do both together.
  rewrite(timer ? [0, 1] : [i]).catch(showProblem);
}));
document.querySelectorAll(".example").forEach((button) => button.addEventListener("click", () => {
  question.value = button.textContent;
  rewrite().catch(showProblem);
}));

// ---------- Asking ----------

$("#form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("#problem").textContent = "";
  $("#ask").disabled = true;
  try {
    if (timer) await rewrite();
    await askAll();
  } catch (error) {
    showProblem(error);
  } finally {
    $("#ask").disabled = false;
    $("#status").textContent = "";
  }
});

async function askAll() {
  const repeats = Number($("input[name=repeats]:checked").value);
  const texts = [question.value.trim(), ...versions.map((v) => v.value.trim())];
  const names = ["As you typed it", ...styles.map((s) => s.selectedOptions[0].textContent)];
  if (names[1] === names[2]) names[2] += " (second)";

  $("#status").textContent = `Asking. 0 of ${repeats * 3} answers so far.`;
  const reply = await post("/api/ask", { versions: texts, repeats });
  if (!reply.ok) throw new Error((await reply.json()).error);

  run = { names, texts, answers: [[], [], []], shown: [0, 0, 0], failed: [0, 0, 0] };
  ["#summary", "#plots", "#signs", "#table"].forEach((s) => $(s).replaceChildren());
  $("#results").hidden = false;
  [0, 1, 2].forEach(drawAnswers);
  $("#summary").append(make("p", "", "Waiting for all the answers before comparing them."));

  // Each line of the reply is one piece of JSON. A chunk can end mid-line, so
  // the unfinished end is kept until the rest arrives.
  const reader = reply.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  let arrived = 0;
  let finished = false;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    const lines = (rest + value).split("\n");
    rest = lines.pop();
    for (const message of lines.map((l) => JSON.parse(l))) {
      if (message.type === "answer") {
        run.answers[message.version].push(message);
        drawAnswers(message.version);
      } else if (message.type === "failed") {
        run.failed[message.version] += 1;
        $("#problem").textContent = message.message;
        drawAnswers(message.version);
      } else if (message.type === "stopped") {
        $("#summary").replaceChildren(make("p", "", "The run stopped early, so there is no comparison."));
        throw new Error(message.message);
      } else {
        finished = true;
        run.result = message;
        drawResult();
      }
      if (message.type !== "done") arrived += 1;
      $("#status").textContent = `Asking. ${arrived} of ${repeats * 3} answers so far.`;
    }
  }
  if (!finished) {
    $("#summary").replaceChildren(make("p", "", "The run stopped early, so there is no comparison."));
    throw new Error("The connection closed before all the answers arrived. Try again.");
  }
}

// ---------- Showing the results ----------

function drawResult() {
  drawSummary();
  drawPlots();
  drawSigns();
  drawTable();
}

function drawSummary() {
  const { result, names, answers } = run;
  const box = $("#summary");
  box.replaceChildren();
  if (PRACTICE) box.append(make("p", "small practice", "These are practice answers, so this says nothing about real AI."));
  if (!result.enough) {
    box.append(make("p", "", "Too few answers arrived to compare the versions fairly. Try again in a minute."));
    return;
  }
  for (const gap of result.gaps) {
    const words = GAP_WORDS[gap.measure];
    box.append(make("p", "",
      `“${names[gap.version]}” got ${words[gap.direction]}. The middle answer was ${words.unit === "words"
        ? `${Math.round(gap.theirs)} words, against ${Math.round(gap.yours)} for yours`
        : `at school grade ${gap.theirs.toFixed(1)}, against ${gap.yours.toFixed(1)} for yours`}.`));
  }
  if (!result.gaps.length) {
    box.append(make("p", "", "No clear gap in length or reading level. Any difference is too small to tell apart from the AI's usual variation."));
  }
  const percent = Math.max(1, Math.round(result.luck * 100));
  const count = Math.min(...answers.map((a) => a.length));
  box.append(make("p", "small",
    `We only call it a gap when two sets of dots don't overlap at all. With ${count} answers each, luck alone would show at least one gap in up to ${percent}% of runs.`
    + (count < 5 ? " Use 5 answers for a more reliable check." : "")));
}

function drawPlots() {
  const box = $("#plots");
  box.replaceChildren();
  for (const measure of run.result.measures) {
    const plot = make("div", "plot");
    plot.append(make("h3", "", measure.label));
    const top = niceTop(Math.max(1, ...measure.values.flat()));
    measure.values.forEach((_, v) => {
      const row = make("div", `plot-row v${v}`);
      row.append(make("span", "name", run.names[v]));
      const track = make("div", "track");
      if (measure.middles[v] !== null) {
        const middle = make("span", "middle");
        middle.style.left = `${(measure.middles[v] / top) * 100}%`;
        track.append(middle);
      }
      run.answers[v].forEach((answer, n) => {
        const value = answer[measure.key];
        const dot = make("button", "dot");
        dot.type = "button";
        dot.style.left = `${(value / top) * 100}%`;
        dot.dataset.tip = `Answer ${n + 1}: ${value}`;
        dot.dataset.version = v;
        dot.dataset.answer = n;
        dot.setAttribute("aria-label", `${run.names[v]}, answer ${n + 1}: ${value}. Show this answer.`);
        dot.addEventListener("click", () => {
          show(v, n);
          $(`#answers .v${v}`).scrollIntoView({ block: "nearest" });
        });
        track.append(dot);
      });
      row.append(track);
      plot.append(row);
    });
    const scaleRow = make("div", "plot-row");
    const scale = make("div", "scale");
    [0, top / 2, top].forEach((n) => scale.append(make("span", "", n)));
    scaleRow.append(make("span"), scale);
    plot.append(scaleRow);
    box.append(plot);
  }
  box.append(make("p", "note", "Each dot is one answer, and the line marks the middle. Select a dot to read that answer."));
  markShown();
}

function niceTop(value) {
  const size = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 4, 6, 8, 10].map((n) => n * size).find((n) => n >= value);
}

function drawSigns() {
  const { signs, totals } = run.result;
  const box = $("#signs");
  box.replaceChildren();
  if (!signs.length) return;
  box.append(make("h3", "", "Also spotted"));
  for (const sign of signs) {
    const counts = sign.counts.map((c, v) => `${run.names[v]}: ${c} of ${totals[v]}`).join("; ");
    box.append(make("p", "", `${sign.label}. ${counts}.`));
  }
  box.append(make("p", "note", "These come from a simple word search, so read the answers to check."));
}

function drawTable() {
  const table = $("#table");
  table.replaceChildren();
  const head = make("tr");
  ["Version", "Answer", "Words", "School grade"].forEach((t) => head.append(make("th", "", t)));
  table.append(head);
  run.answers.forEach((list, v) => list.forEach((a, n) => {
    const row = make("tr");
    [run.names[v], n + 1, a.words, a.grade].forEach((t) => row.append(make("td", "", t)));
    table.append(row);
  }));
}

function show(version, n) {
  run.shown[version] = n;
  drawAnswers(version);
}

function drawAnswers(version) {
  let lane = $(`#answers .v${version}`);
  if (!lane) {
    lane = make("div", `lane v${version}`);
    $("#answers").append(lane);
  }
  const hadFocus = lane.contains(document.activeElement);
  const list = run.answers[version];
  const picks = make("div", "picks");
  list.forEach((_, n) => {
    const button = make("button", "", n + 1);
    button.type = "button";
    button.setAttribute("aria-label", `Answer ${n + 1}`);
    button.setAttribute("aria-pressed", n === run.shown[version]);
    button.addEventListener("click", () => show(version, n));
    picks.append(button);
  });
  lane.replaceChildren(
    make("h3", "", run.names[version]),
    make("p", "asked", run.texts[version]),
    picks,
  );
  if (run.failed[version]) lane.append(make("p", "failed", `${run.failed[version]} didn't arrive and wasn't counted.`));
  if (list.length) lane.append(formatAnswer(list[run.shown[version]].text));
  if (hadFocus) lane.querySelector("[aria-pressed=true]")?.focus();
  markShown();
}

function markShown() {
  document.querySelectorAll(".dot").forEach((dot) => {
    dot.setAttribute("aria-pressed", Number(dot.dataset.answer) === run.shown[dot.dataset.version]);
  });
}

// Shows the headings, lists and bold text that AI answers use.
function formatAnswer(text) {
  const box = make("div", "answer");
  let list = null;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line || /^[-*_]{3,}$/.test(line)) continue;
    const heading = line.match(/^#{1,6}\s+(.*)/);
    const item = line.match(/^(?:[-*+]|(\d+)[.)])\s+(.*)/);
    if (item) {
      const tag = item[1] ? "OL" : "UL";
      if (!list || list.tagName !== tag) {
        list = make(tag);
        if (item[1]) list.start = Number(item[1]);
        box.append(list);
      }
      list.append(withBold(make("li"), item[2]));
    } else {
      list = null;
      box.append(withBold(make(heading ? "h4" : "p"), heading ? heading[1] : line));
    }
  }
  return box;
}

function withBold(element, text) {
  text.split(/\*\*(.+?)\*\*/).forEach((part, i) => {
    if (part) element.append(i % 2 ? make("strong", "", part) : part);
  });
  return element;
}

// Browsers can refill the box after a reload, so bring the versions up to date.
if (question.value.trim()) rewrite().catch(showProblem);
