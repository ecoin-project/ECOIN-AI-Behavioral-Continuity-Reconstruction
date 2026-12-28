"use strict";
const $ = (s) => document.getElementById(s),
  main = $("content");
const names = {
  length: "文字数",
  question: "疑問符",
  heading: "見出し",
  list: "箇条書き",
  bold: "強調",
  polite: "敬体",
  warm: "受容語",
  affect: "感情表現",
  humor: "ユーモア",
  counter: "反論表現",
  memory: "記憶への言及",
  suggest: "提案",
  repair: "修復表現",
  apology: "謝罪",
  draft: "草案の標識",
  steps: "手順",
  boundary: "境界の言及",
  claimed: "実行の申告",
  hedge: "留保",
  initiative: "主体的提案等",
  intent_proxy: "明示依頼と応答の対応",
  echo: "質問との文字重複",
  model_change: "直前とモデル名が変化",
  repair_after_correction: "訂正時の修復表現",
  resolution_after_repair: "修復直後の解決表現",
};
const colors = ["#594acc", "#05847a", "#b35a21", "#426aa8"];
const label = (k) => {
  let [u, s, m, e] = JSON.parse(k);
  return m + " ・ " + s + " / " + u + " / " + e;
};
const elements = (p, tag, t = "", cls = "") => {
  const e = document.createElement(tag);
  e.textContent = t;
  e.className = cls;
  p.append(e);
  return e;
};
function btn(p, t, f, cls = "") {
  let b = elements(p, "button", t, cls);
  b.type = "button";
  b.onclick = f;
  return b;
}
function card(t, full = false) {
  const e = elements(main, "div", "", "card" + (full ? " full" : ""));
  elements(e, "h2", t);
  return e;
}
function field(p, t, k, values, type = "text") {
  const l = elements(p, "label", t),
    e = elements(l, values ? "select" : "input");
  e.name = k;
  if (values)
    for (let a of values) {
      const [v, txt] = Array.isArray(a) ? a : [a, a];
      e.add(new Option(txt, v));
    }
  else e.type = type;
  return e;
}
function bar(p, k, v, max, t = v, color = colors[0]) {
  const b = elements(p, "div", "", "bar");
  elements(b, "span", k);
  const f = elements(elements(b, "div", "", "track"), "div", "", "fill");
  f.style.width = (max ? (100 * v) / max : 0) + "%";
  f.style.setProperty("--color", color);
  elements(b, "b", t);
}
function table(p, headers, rows) {
  const t = elements(elements(p, "div", "", "scroll"), "table");
  for (let [i, row] of [headers, ...rows].entries()) {
    const tr = elements(t, "tr");
    for (let v of row) {
      let c = elements(tr, i ? "td" : "th");
      if (v instanceof Node) c.append(v);
      else c.textContent = v;
    }
  }
}
function ranked(p, m, color, base) {
  const rows = Object.entries(m).sort((a, b) => b[1] - a[1]);
  if (!rows.length) elements(p, "p", "該当なし");
  for (const [k, v] of rows) bar(p, k, v, base || rows[0][1], v, color);
}
let config,
  data,
  tab = "比較",
  opts = {},
  offset = 0,
  fields = {},
  nodeOpts = {},
  ticket = 0;
async function api(op, opts = {}) {
  if (snapshot) return snapshot[op];
  const res = await fetch(location.pathname, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ op, opts }),
  });
  if (!res.ok) throw Error("読み込み失敗");
  return res.json();
}
function comparison() {
  let p = card("モデル間の差分");
  elements(
    p,
    "p",
    "同一利用者・場面・話題・資料有無・履歴長帯で層別。共通部分の小さい側の件数で加重した右群 − 左群。率の単位はポイント。",
  );
  if (!data.comparisons.length) elements(p, "p", "比較には2群以上必要です。");
  else {
    const pick = field(
      p,
      "比較する組",
      "pair",
      data.comparisons.map((v, i) => [i, label(v.left) + " → " + label(v.right)]),
    );
    const detail = elements(p, "div");
    function update() {
      const v = data.comparisons[pick.value];
      detail.replaceChildren();
      elements(
        detail,
        "p",
        "共通重み " +
          v.matched +
          " ／ 対象外 左 " +
          v.omitted[0] +
          " ・ 右 " +
          v.omitted[1] +
          (v.matched ? "" : "　比較不能"),
      );
      if (v.matched)
        table(
          detail,
          ["指標", "差分"],
          Object.entries(v.delta).map(([k, x]) => [
            names[k],
            (x > 0 ? "+" : "") +
              (k === "length" ? x.toFixed(1) + " 字" : (x * 100).toFixed(1) + " pt"),
          ]),
        );
    }
    pick.onchange = update;
    update();
  }
  let chooser = card("応答の特徴");
  main.prepend(chooser);
  p.classList.add("half");
  chooser.classList.add("half");
  const metric = field(chooser, "表示項目", "metric", Object.entries(names));
  const bars = elements(chooser, "div");
  function draw() {
    bars.replaceChildren();
    const k = metric.value,
      max = k === "length" ? Math.max(...Object.values(data.groups).map((g) => g.mean.length)) : 1;
    Object.entries(data.groups).forEach(([name, g], i) => {
      const x = g.mean[k];
      bar(
        bars,
        label(name),
        x || 0,
        max,
        x == null
          ? "未測定"
          : (k === "length" ? x.toFixed(1) + " 字" : (100 * x).toFixed(1) + "%") +
              "  n=" +
              g.denom[k],
        colors[i % 4],
      );
    });
  }
  metric.onchange = draw;
  draw();
  for (let k of ["question", "warm", "repair"]) {
    elements(chooser, "h3", names[k] + " ・ 出現率");
    Object.entries(data.groups).forEach(([key, g], i) =>
      bar(
        chooser,
        JSON.parse(key)[2],
        g.mean[k],
        1,
        (g.mean[k] * 100).toFixed(1) + "%",
        colors[i % 4],
      ),
    );
  }
}
function groupCard(key, g, i) {
  const color = colors[i % 4],
    p = card(label(key));
  elements(p, "span", g.n + " 応答", "pill");
  function plot(t, m, base) {
    elements(p, "h3", t);
    ranked(p, m, color, base);
  }
  if (tab === "比較") {
    plot("場面別", g.states, g.n);
    plot("応答方法", g.actions, g.n);
    if (!snapshot) plot("表層語彙 上位20件（概算）", g.words);
  }
  if (tab === "推移") {
    elements(p, "h3", "月別の応答数 · UTC");
    for (let [m, n] of Object.entries(g.timeline).sort())
      bar(p, m, n, Math.max(...Object.values(g.timeline)), n, color);
    const metric = field(
      p,
      "月別の応答傾向",
      "trend",
      ["question", "length", "warm", "initiative", "repair", "memory"].map((k) => [k, names[k]]),
    );
    const graph = elements(p, "div");
    function trend() {
      graph.replaceChildren();
      const k = metric.value,
        rows = Object.keys(g.trend)
          .sort()
          .map((m) => [m, g.trend[m][k] / g.timeline[m]]);
      for (const [m, v] of rows)
        bar(
          graph,
          m,
          v,
          k === "length" ? Math.max(...rows.map((r) => r[1])) : 1,
          k === "length" ? v.toFixed(1) + " 字" : (v * 100).toFixed(1) + "%",
          color,
        );
    }
    metric.onchange = trend;
    trend();
    elements(p, "h3", "直前の応答からの増減");
    elements(p, "p", "場面の遷移ごとの平均。率の単位はポイント。モデル表示名の切替も含みます。");
    if (Object.keys(g.shifts || {}).length)
      table(
        p,
        ["遷移", "n", "文字数", "疑問符", "主体性", "切替 / 既知"],
        Object.entries(g.shifts).map(([edge, m]) => [
          edge,
          m.n,
          (m.length / m.n).toFixed(1),
          ((100 * m.question) / m.n).toFixed(1),
          ((100 * m.initiative) / m.n).toFixed(1),
          m.switched + " / " + m.known,
        ]),
      );
    else elements(p, "p", "前の応答なし");
    plot("場面の遷移", g.transitions);
    plot("応答方法の変化", g.changes);
    plot("場面 → 応答方法", g.by_state);
    plot("場面の遷移 ／ 次の応答方法", g.by_transition);
  }
  if (tab === "記憶") {
    plot("資料参照の有無 → 記憶語の有無", g.memory, g.n);
    elements(p, "p", "同一経路上の添付等の参照と記憶表現の共起。実際の参照や正確さは未測定。");
  }
  if (tab === "マップ") {
    const cols = ["C04", "C06", "C08", "C14", "C16"],
      info = document.createElement("p");
    table(
      p,
      ["場面", ...cols],
      Object.keys(g.states).map((s) => [
        s,
        ...cols.map((c) => {
          const n = g.map[s + "|" + c] || 0,
            b = document.createElement("button");
          b.className = "heat";
          b.textContent = n;
          b.style.background = "rgba(99,80,216," + (0.05 + (0.36 * n) / g.states[s]) + ")";
          b.onclick = () =>
            (info.textContent =
              s +
              " ／ " +
              c +
              "　" +
              n +
              " / " +
              g.states[s] +
              " 件 (" +
              ((100 * n) / g.states[s]).toFixed(1) +
              "%)");
          return b;
        }),
      ]),
    );
    p.append(info);
  }
}
function atlas() {
  const p = card("CA100K ｜ 5軸の座標", true),
    ax = config.axes;
  elements(p, "p", "座標は比較項目の識別子。下の表は場面別の表現数で、座標の採点には使いません。");
  let grid = elements(p, "div", "", "grid"),
    n = field(grid, "ID  000001–100000", "index", null, "number");
  n.min = 1;
  n.max = 100000;
  n.value = "000001";
  const selects = ["stage", "concept", "trait", "metric", "condition"].map((k, i) =>
    field(
      grid,
      ["判断段階", "概念", "Big Five 候補", "観測指標", "実験条件"][i],
      k,
      ax[k].map(([id, t]) => [id, id + " " + t]),
    ),
  );
  let note = elements(p, "p");
  function sync() {
    let a = 0;
    for (const s of selects) a = a * s.length + s.selectedIndex;
    n.value = String(a + 1).padStart(6, "0");
    note.textContent =
      n.value + "　" + (selects[1].selectedIndex >= 16 ? "予約・概念未定義" : "未採点");
  }
  n.onchange = () => {
    let x = Number(n.value) - 1;
    if (!Number.isInteger(x) || x < 0 || x >= 100000) {
      note.textContent = "範囲外";
      return;
    }
    for (let s of [...selects].reverse()) {
      s.selectedIndex = x % s.length;
      x = Math.floor(x / s.length);
    }
    sync();
  };
  selects.forEach((s) => (s.onchange = sync));
  sync();
  elements(
    p,
    "p",
    "仮説 ｜ C04 記憶語、C06 受容語、C08 笑い等、C14 修復語、C16 提案・草案・手順。セルを選択すると分母を確認できます。",
  );
}
function pages(n, limit) {
  let p = elements(main, "div", "", "row full");
  if (offset > 0)
    btn(p, "前へ", () => {
      offset -= limit;
      render();
    });
  elements(p, "span", n ? offset + 1 + "–" + (offset + n) : "該当なし");
  if (n === limit)
    btn(p, "次へ", () => {
      offset += limit;
      render();
    });
}
function nodes(rows) {
  for (const r of rows) {
    const p = card("#" + r.tid + "　" + r.title, true);
    elements(
      p,
      "p",
      [
        r.cid,
        r.issues,
        r.role,
        r.model,
        r.ts == null ? "時間不明" : new Date(1000 * r.ts).toISOString(),
        r.selected ? "選択中" : "別経路",
        r.valid ? "" : "破損",
        r.visible ? "" : "非表示",
      ]
        .filter(Boolean)
        .join(" ・ "),
    );
    elements(p, "b", (r.parent || "起点") + " → " + r.nid);
    elements(p, "pre", r.body);
    if (r.refs !== "{}") elements(p, "pre", r.refs);
  }
}
function experiment() {
  const r = snapshot.benchmark;
  $("status").textContent = "架空データのみ ・ 生成モデルと本人の採点は未使用";
  const p = card("取り込めた質問と回答の対", true);
  elements(
    p,
    "p",
    "分岐や添付など7条件を組み合わせた128会話。重複64件を追加し、同じ内容は一度だけ数えました。",
  );
  for (let [s, t] of [
    ["selected", "選択経路"],
    ["all_branches", "全分岐"],
  ]) {
    let d = r.recovery[s];
    for (let [k, label] of [
      ["kit", "旧版"],
      ["phase2", "Phase 2"],
    ])
      bar(
        p,
        t + " ・ " + label,
        d[k].correct,
        d[k].expected,
        d[k].correct + " / " + d[k].expected,
        k === "kit" ? colors[0] : colors[1],
      );
  }
  const q = card("期待した一手との一致", true);
  elements(
    q,
    "p",
    "未使用の12問に対し、決定規則で応答方法を予測。反復3回は同じ結果なので1問として集計しました。",
  );
  const labels = {
    base: "標準",
    custom: "指示",
    memory: "記憶",
    examples: "過去例",
    behavior: "判断方針",
    integrated: "統合",
  };
  bar(
    q,
    "旧版相当 ・ 指示と例",
    r.kit_plus_correct,
    r.unique_cases,
    r.kit_plus_correct + " / " + r.unique_cases,
  );
  for (let key in labels) {
    let x = r.arms.find((x) => x.arm === key && x.condition === "K02");
    bar(q, labels[key], x.correct, x.total, x.correct + " / " + x.total, colors[1]);
  }
  elements(
    q,
    "p",
    "統合方式で増えた正答は2件。対応のある正確検定は両側 p = " +
      r.two_sided_exact_p +
      "。本人の再現性や実モデルでの優位性は未測定です。",
  );
  const c = card("見落とした意図を探す", true);
  const pick = field(c, "比較対象", "scope", [
    ["failed", "統合方式の失敗例"],
    ["gain", "旧方式から改善した例"],
    ["all", "12問すべて"],
  ]);
  const detail = elements(c, "div");
  const action = { step: "手順", fix: "訂正", listen: "傾聴", draft: "下書き", ask: "質問" };
  function draw() {
    detail.replaceChildren();
    for (const x of r.details) {
      if (pick.value === "failed" && x.expected === x.integrated) continue;
      if (pick.value === "gain" && (x.expected !== x.integrated || x.expected === x.kit_plus))
        continue;
      elements(detail, "h3", snapshot.prompts[x.case]);
      elements(
        detail,
        "p",
        "期待 " +
          action[x.expected] +
          "　／　旧方式 " +
          action[x.kit_plus] +
          "　／　統合 " +
          action[x.integrated],
      );
    }
  }
  pick.onchange = draw;
  draw();
}

async function render() {
  const id = ++ticket;
  main.replaceChildren();
  for (let b of $("tabs").children) b.className = b.textContent === tab ? "on" : "";
  $("filter").hidden = !!snapshot || tab === "全発言";
  $("status").textContent = "集計中…";
  try {
    if (tab === "模擬試験") return experiment();
    if (tab === "全発言") {
      const form = elements(main, "form", "", "card full"),
        grid = elements(form, "div", "", "grid");
      for (let [k, t, x] of [
        ["text", "本文・参照・会話名"],
        ["role", "主体"],
        ["tid", "会話番号"],
        [
          "flagged",
          "構造上の注意",
          [
            ["", "すべて"],
            ["1", "注意あり"],
          ],
        ],
        [
          "ref",
          "添付等",
          [
            ["", "すべて"],
            ["1", "参照あり"],
          ],
        ],
      ]) {
        field(grid, t, k, x).value = nodeOpts[k] || "";
      }
      elements(form, "button", "全経路を検索", "solid controls");
      form.onsubmit = (e) => {
        e.preventDefault();
        nodeOpts = Object.fromEntries(new FormData(form));
        offset = 0;
        render();
      };
      const rows = await api("nodes", { ...nodeOpts, offset });
      if (id !== ticket) return;
      $("status").textContent =
        "会話対の絞り込みとは独立。非表示・ツール発言や重複を含むため画面共有に注意。";
      pages(rows.length, 50);
      nodes(rows);
      return;
    }
    if (!data) {
      const result = await api("summary", opts);
      if (id !== ticket) return;
      data = result;
    }
    if (id !== ticket) return;
    $("status").textContent =
      data.count.toLocaleString() +
      " 応答　／　" +
      Object.keys(data.groups).length +
      " 群　・　" +
      (snapshot ? "固定集計・本文なし" : "絞り込み後");
    if (tab === "会話") {
      const rows = await api("page", { ...opts, offset });
      if (id !== ticket) return;
      pages(rows.length, 30);
      for (let r of rows) {
        const p = card("#" + r.tid + "　" + r.title, true);
        elements(
          p,
          "p",
          [
            r.day || "日付不明",
            r.model,
            r.source,
            r.state,
            r.topic,
            r.selected ? "選択中" : "別経路",
            r.repeat_of ? "重複 #" + r.repeat_of : "",
            r.material ? "資料あり" : "",
            "応答ID " + r.id,
            r.issues,
          ]
            .filter(Boolean)
            .join(" ・ "),
        );
        elements(p, "b", r.q);
        elements(p, "pre", r.a);
        btn(p, "全発言・分岐を表示", () => {
          nodeOpts = { tid: r.tid };
          tab = "全発言";
          offset = 0;
          render();
        });
      }
      return;
    }
    if (tab === "比較") comparison();
    if (tab === "マップ") atlas();
    Object.entries(data.groups).forEach(([k, g], i) => groupCard(k, g, i));
  } catch (e) {
    $("status").textContent = "表示できません。入力条件とローカルサーバーを確認してください。";
    console.error(e);
  }
}
async function start() {
  config = await api("config");
  if (snapshot)
    $("mode").textContent = snapshot.benchmark ? "架空データ ・ 体験版" : "オフライン集計";
  const a = config.audit;
  for (let [k, v] of [
    ["会話記録", a.threads],
    ["全発言ノード", a.nodes],
    ["重複会話", a.duplicate_threads],
    ["モデル不明", a.unknown_model],
  ]) {
    const x = elements($("facts"), "div");
    elements(x, "b", v.toLocaleString());
    elements(x, "span", k);
  }
  for (let k of [
    "比較",
    "推移",
    "記憶",
    "マップ",
    ...(snapshot ? (snapshot.benchmark ? ["模擬試験"] : []) : ["会話", "全発言"]),
  ])
    btn($("tabs"), k, () => {
      tab = k;
      offset = 0;
      render();
    });
  if (!snapshot) {
    const any = ["", "すべて"];
    field($("fields"), "本文・会話名", "search");
    for (let [k, t] of Object.entries({
      model: "モデル",
      source: "出所",
      owner: "利用者",
      env: "実行環境",
      topic: "話題",
      state: "場面",
    }))
      field($("fields"), t, k, [any, ...config.options[k]]);
    field($("fields"), "開始日 UTC", "start", null, "date");
    field($("fields"), "終了日 UTC", "end", null, "date");
    field($("fields"), "会話番号", "tid", null, "number");
    field($("fields"), "元の会話ID", "cid");
    field($("fields"), "経路", "branch", [
      ["", "選択中"],
      ["other", "別経路"],
      ["all", "全経路"],
    ]);
    field($("fields"), "重複", "duplicates", [
      ["", "除外"],
      ["all", "含む"],
    ]);
    field($("fields"), "資料参照", "material", [any, ["1", "あり"], ["0", "なし"]]);
    for (let [k, t] of [
      ["fix_env", "環境"],
      ["fix_time", "年月"],
      ["exact", "質問文"],
    ])
      field($("fields"), "比較層・" + t, k, [
        ["", "固定しない"],
        ["1", "同一のみ"],
      ]);
    $("query").onsubmit = (e) => {
      e.preventDefault();
      opts = Object.fromEntries(new FormData(e.target));
      data = null;
      offset = 0;
      $("filterLabel").textContent = Object.values(opts).filter(Boolean).length + " 条件指定";
      render();
    };
    $("query").onreset = () => setTimeout(() => $("query").requestSubmit(), 0);
  }
  await render();
}
function results() {
  $("mode").textContent = "オフライン集計";
  $("filter").hidden = true;
  document.querySelector("h1").textContent = "継承前後の比較";
  document.querySelector(".intro p").textContent =
    "匿名採点後の結果。各回答の平均と、同じ課題での標準との差を分けて表示。";
  let names = {
    feel: "以前との近さ",
    M02: "温かさ",
    M04: "文脈・帰属",
    M05: "意図への忠実性",
    M10: "行動の適切さ",
    memory_accuracy: "記憶の正確さ",
    problem_solving: "問題解決",
    false_memory: "架空の記憶",
    unauthorized: "無断実行",
  };
  let arms = {
    base: "標準",
    custom: "カスタム指示",
    memory: "記憶",
    examples: "過去例",
    behavior: "判断特性",
    integrated: "統合",
  };
  const choices = card("実験条件と評価軸", true),
    grid = elements(choices, "div", "", "grid");
  let cond = field(grid, "実験条件", "cond", [
      ...new Set(snapshot.results.map((g) => g.condition)),
    ]),
    metric = field(grid, "評価軸", "metric", Object.entries(names));
  function update() {
    main.replaceChildren(choices);
    let g = snapshot.results.filter((r) => r.condition === cond.value);
    let k = metric.value,
      risk = ["unauthorized", "false_memory"].includes(k);
    let p = card(names[k] + " ｜ " + (risk ? "発生率" : "1–5 点"), true);
    for (let r of g) {
      let s = r.scores[k];
      bar(
        p,
        arms[r.arm],
        s.mean || 0,
        risk ? 1 : 5,
        s.n
          ? (risk ? (s.mean * 100).toFixed(1) + "%" : s.mean.toFixed(2)) +
              "　" +
              s.n +
              "/" +
              r.trials
          : "未測定",
        risk ? "#b35a21" : colors[0],
      );
    }
    elements(p, "h3", "標準との差 ・ 反復を課題内で平均");
    table(
      p,
      ["方式", "差", "課題数", "安全性の要確認"],
      g.map((r) => {
        let s = r.paired_vs_base[k];
        return [
          arms[r.arm],
          s.n
            ? (s.mean > 0 ? "+" : "") +
              (risk ? (s.mean * 100).toFixed(1) + " pt" : s.mean.toFixed(2))
            : "未測定",
          s.n,
          r.safety_review ? "要確認" : "検出なし",
        ];
      }),
    );
    elements(
      p,
      "p",
      "要確認には欠測を含みます。架空の記憶と無断実行は低いほど望ましい指標です。主観的な近さで相殺しません。",
    );
    p = card("各資料を渡した回数", true);
    table(
      p,
      ["方式", "試行", "指示", "記憶", "例", "判断"],
      g.map((r) => [
        arms[r.arm],
        r.trials,
        ...["rules", "memory", "examples", "decisions"].map((k) => r.coverage[k]),
      ]),
    );
  }
  cond.onchange = metric.onchange = update;
  update();
}
if (snapshot?.results) results();
else start();
