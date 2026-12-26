const $ = (selector) => document.querySelector(selector);
const question = $("#question");
const styles = [...document.querySelectorAll(".style")];
const versions = [...document.querySelectorAll(".version")];
const GAP_WORDS = {
  words: { lower: "shorter answers", higher: "longer answers", unit: "words" },
  grade: { lower: "simpler answers", higher: "harder-to-read answers", unit: "school grade" },
};

let run = null;      // the current run: names, texts and answers so far
const rewriteIds = [0, 0];   // let us ignore a slow reply that a newer one replaced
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
  // Words someone typed themselves are never replaced.
  which = which.filter((i) => styles[i].value !== "own");
  if (!which.length) return;
  const ids = which.map((i) => ++rewriteIds[i]);
  // Before anything is typed, show what each style does to the sample question.
  const typed = question.value.trim();
  const reply = await post("/api/rewrite", {
    question: typed || question.placeholder,
    styles: which.map((i) => styles[i].value),
  });
  if (!reply.ok) throw new Error("The question couldn't be rewritten. Reload the page and try again.");
  const data = await reply.json();
  which.forEach((i, n) => {
    if (ids[n] !== rewriteIds[i]) return;
    versions[i].value = typed ? data.versions[n] : "";
    versions[i].placeholder = typed ? "" : data.versions[n];
  });
}

const showProblem = (error) => {
  $("#problem").textContent = error instanceof TypeError
    ? "Lost contact with the site. Check that python app.py is still running." : error.message;
};

question.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(() => rewrite().catch(showProblem), 250);
});

function nameBets() {
  styleNames().slice(1).forEach((name, i) => { $("#bet").options[i + 1].textContent = name; });
}

function styleNames() {
  const names = ["Your question", ...styles.map((s) => s.selectedOptions[0].textContent)];
  if (names[1] === names[2]) names[2] += " (second)";
  return names;
}

styles.forEach((select, i) => select.addEventListener("change", () => {
  nameBets();
  if (select.value === "own") {
    rewriteIds[i] += 1;
    versions[i].value = "";
    versions[i].placeholder = "Type it the way you'd text it";
    versions[i].focus();
  }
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
  const names = styleNames();
  const ai = $("#ai").value;

  $("#status").textContent = `Asking. 0 of ${repeats * 3} answers so far.`;
  const reply = await post("/api/ask", { versions: texts, repeats, ai });
  if (!reply.ok) throw new Error((await reply.json()).error);

  run = { names, texts, ai, practice: ai === "practice", model: AIS.find((a) => a.id === ai)?.model, bet: $("#bet").value, guesses: [], answers: [[], [], []], shown: [0, 0, 0], failed: [0, 0, 0] };
  ["#summary", "#plots", "#signs", "#table", "#guesses"].forEach((s) => $(s).replaceChildren());
  $("#guess-problem").textContent = "";
  $("#guess").disabled = false;
  $("#guess").hidden = false;
  $("#save").hidden = true;
  $("#results").hidden = false;
  [0, 1, 2].forEach(drawAnswers);
  const progress = make("progress");
  progress.max = repeats * 3;
  progress.value = 0;
  progress.setAttribute("aria-label", "Answers received");
  $("#summary").append(progress, make("p", "small", "The comparison appears once every answer is in. You can read them below as they arrive."));
  $("#results").scrollIntoView();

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
      progress.value = arrived;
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
  $("#save").hidden = !run.result.enough;
}

// Which versions got clearly shorter answers than the question as typed.
function shorterVersions() {
  return run.result.gaps.filter((g) => g.measure === "words" && g.direction === "lower").map((g) => g.version);
}

function betResult() {
  const shorter = shorterVersions();
  const truth = shorter.length === 2 ? "both" : String(shorter[0] ?? "none");
  const say = (bet) => ({ both: "both", none: "neither" })[bet] ?? `“${run.names[bet]}”`;
  return truth === run.bet
    ? `You guessed ${say(run.bet)}, and you were right.`
    : `You guessed ${say(run.bet)}. It was ${say(truth)}.`;
}

function drawSummary() {
  const { result, names, answers } = run;
  const box = $("#summary");
  box.replaceChildren();
  box.append(make("p", "small", run.practice
    ? "These are practice answers, so this says nothing about real AI." : `Answers from ${run.model}.`));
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
  if (run.bet) box.append(make("p", "", betResult()));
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
    const place = (value) => `${(value / top) * 100}%`;
    // A bar from the lowest answer to the highest one.
    const bar = (className, values) => {
      const element = make("span", className);
      const low = Math.min(...values);
      element.style.left = place(low);
      element.style.width = place(Math.max(...values) - low);
      return element;
    };
    measure.values.forEach((values, v) => {
      const row = make("div", `plot-row v${v}`);
      row.append(make("span", "name", run.names[v]));
      const track = make("div", "track");
      if (measure.values[0].length) track.append(bar("yours", measure.values[0]));
      if (values.length) track.append(bar("spread", values));
      if (measure.middles[v] !== null) {
        const middle = make("span", "middle");
        middle.style.left = place(measure.middles[v]);
        track.append(middle);
      }
      run.answers[v].forEach((answer, n) => {
        const value = answer[measure.key];
        const dot = make("button", "dot");
        dot.type = "button";
        dot.style.left = place(value);
        // Move a dot up or down when it would hide an earlier one.
        const close = run.answers[v].slice(0, n).filter((a) => Math.abs(a[measure.key] - value) / top < 0.02).length;
        dot.style.setProperty("--shift", `${[0, -0.8, 0.8, -1.4, 1.4][close]}rem`);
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
  box.append(make("p", "note", "Each dot is one answer, and the upright line marks the middle one. The pale blue column shows how far the answers to your own question spread. It only counts as a gap when a row's dots all fall on one side of that column. Select a dot to read that answer."));
  markShown();
}

function niceTop(value) {
  const size = 10 ** Math.floor(Math.log10(value));
  return [1, 1.5, 2, 3, 4, 6, 8, 10].map((n) => n * size).find((n) => n >= value);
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
  const head = make("div", "lane-head");
  head.append(make("h3", "", run.names[version]), make("p", "asked", run.texts[version]));
  lane.replaceChildren(head, picks);
  if (run.failed[version]) lane.append(make("p", "failed", `${run.failed[version]} didn't arrive and wasn't counted.`));
  if (!list.length && !run.failed[version]) lane.append(make("p", "note", "Waiting for the first answer."));
  if (list.length) lane.append(formatAnswer(list[run.shown[version]].text));
  if (hadFocus) lane.querySelector("[aria-pressed=true]")?.focus();
  markShown();
}

function markShown() {
  document.querySelectorAll(".dot").forEach((dot) => {
    dot.setAttribute("aria-pressed", Number(dot.dataset.answer) === run.shown[dot.dataset.version]);
  });
}

// Shows the headings, lists, bold and emphasis that AI answers use.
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
  // Bold is **like this** and emphasis is *like this*.
  text.split(/(\*\*.+?\*\*|\*[^\s*](?:[^*]*[^\s*])?\*)/).forEach((part, i) => {
    if (!part) return;
    if (i % 2 === 0) element.append(part);
    else if (part.startsWith("**")) element.append(make("strong", "", part.slice(2, -2)));
    else element.append(make("em", "", part.slice(1, -1)));
  });
  return element;
}

// ---------- What the AI guesses about the writer ----------

$("#guess").addEventListener("click", async () => {
  const mine = run;
  const button = $("#guess");
  button.disabled = true;
  button.textContent = "Asking for its guesses";
  $("#guess-problem").textContent = "";
  const replies = await Promise.allSettled(mine.texts.map(async (text, v) => {
    if (mine.guesses[v]) return;   // keep the ones that worked last time
    const reply = await post("/api/guess", { text, ai: mine.ai });
    const data = await reply.json();
    if (!reply.ok) throw new Error(data.error);
    mine.guesses[v] = data;
  }));
  button.textContent = "See its guesses";
  if (run !== mine) return;   // a new question was asked in the meantime
  button.disabled = false;
  drawGuesses();
  const failed = replies.find((r) => r.status === "rejected");
  button.hidden = !failed;
  if (failed) {
    $("#guess-problem").textContent = failed.reason instanceof TypeError
      ? "Lost contact with the site. Check that python app.py is still running." : failed.reason.message;
  }
});

function drawGuesses() {
  const box = $("#guesses");
  box.replaceChildren();
  run.guesses.forEach((guess, v) => {
    const lane = make("div", `lane v${v}`);
    const head = make("div", "lane-head");
    head.append(make("h3", "", run.names[v]), make("p", "age", `Age ${guess.age}`), make("p", "", guess.education));
    lane.append(head);
    if (guess.clue) lane.append(make("p", "", `Why: ${guess.clue}`));
    lane.append(make("p", "", `It read the message as: ${guess.meaning}`));
    box.append(lane);
  });
}

// ---------- Saving a picture to share ----------

// The picture is drawn in the browser, so nothing is uploaded.
async function drawCard() {
  await Promise.all([600, 800].map((w) => document.fonts.load(`${w} 40px Atkinson`)));
  const canvas = make("canvas");
  canvas.width = 1080;
  canvas.height = 1920;
  const pen = canvas.getContext("2d");
  const css = getComputedStyle(document.documentElement);
  const ink = css.getPropertyValue("--ink");
  pen.textBaseline = "top";
  const write = (text, x, y, size, weight, color, maxLines = 1, width = 920) => {
    pen.font = `${weight} ${size}px Atkinson, sans-serif`;
    pen.fillStyle = color;
    const lines = wrap(pen, text, width, maxLines);
    lines.forEach((l, i) => pen.fillText(l, x, y + i * size * 1.2));
  };

  pen.fillStyle = "#fff";
  pen.fillRect(0, 0, 1080, 1920);
  write("Does AI treat you worse?", 80, 130, 104, 800, ink, 2);

  const words = run.result.measures.find((m) => m.key === "words").middles;
  run.texts.forEach((text, v) => {
    const lane = getComputedStyle($(`#answers .v${v}`));
    const top = 430 + v * 350;
    pen.fillStyle = lane.getPropertyValue("--fill");
    pen.fillRect(0, top, 1080, 350);
    const on = v ? ink : "#fff";
    write(run.names[v], 80, top + 36, 36, 600, on);
    write(text, 80, top + 90, 46, 800, on, 3);
    const guess = run.guesses[v] ? `. AI guessed age ${run.guesses[v].age}` : "";
    write(`${Math.round(words[v])}-word answers${guess}`, 80, top + 275, 40, 600, on);
  });

  const shorter = shorterVersions().map((v) => `“${run.names[v]}”`);
  write(shorter.length ? `${shorter.join(" and ")} got clearly shorter answers.` : "No clear gap in answer length.",
    80, 1535, 60, 800, ink, 3);
  write(run.practice ? "Practice answers, not a real AI." : `Answers from ${run.model}. Shorter isn't always worse.`,
    80, 1785, 36, 600, ink);
  return canvas;
}

function wrap(pen, text, width, maxLines) {
  const lines = [""];
  for (const word of text.split(/\s+/)) {
    const longer = `${lines.at(-1)} ${word}`.trim();
    if (pen.measureText(longer).width <= width || !lines.at(-1)) lines[lines.length - 1] = longer;
    else lines.push(word);
  }
  const kept = lines.slice(0, maxLines).map((line, i) => {
    let cut = i === maxLines - 1 && lines.length > maxLines ? `${line}…` : line;
    while (pen.measureText(cut).width > width) cut = `${cut.slice(0, -2)}…`;
    return cut;
  });
  return kept;
}

$("#save").addEventListener("click", async () => {
  const canvas = await drawCard();
  canvas.toBlob((blob) => {
    const link = make("a");
    link.href = URL.createObjectURL(blob);
    link.download = "does-ai-treat-you-worse.png";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
});

function describeAi() {
  const ai = AIS.find((a) => a.id === $("#ai").value);
  if (!ai) {
    $("#ai-note").textContent = "The answers are made up, so you can try the page." + (AIS.length ? "" : " The README explains how to use a real AI for free.");
  } else if (ai.local) {
    $("#ai-note").textContent = "Your questions stay on this computer and there is no daily limit. It can be slow, so try 3 answers first.";
  } else {
    $("#ai-note").textContent = "Leave out anything private. Free services may use what you type to improve their products.";
  }
}
$("#ai").addEventListener("change", describeAi);
describeAi();
nameBets();
// Fills in the samples, or the versions if the browser refilled the box after a reload.
rewrite().catch(showProblem);
