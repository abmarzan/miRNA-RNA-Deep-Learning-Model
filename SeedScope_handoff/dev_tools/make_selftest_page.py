import pathlib
root = pathlib.Path(r"E:/1. Github/3. portfolio-source/seedscope")
bench = (root / "benchmark/index.html").read_text(encoding="utf-8")
data = (root / "datasets/index.html").read_text(encoding="utf-8")
style = bench[bench.index("<style>"):bench.index("</style>") + 8]
# card / check styles from the data library page
extra = data[data.index("<style>", data.index("</style>")):]
extra = extra[:extra.index("</style>") + 8]
head = bench[:bench.index("<style>")]
head = head.replace("<title>SeedScope benchmark</title>", "<title>SeedScope self-test</title>")
i = head.index('<meta name="description"'); j = head.index("/>", i) + 2
head = head[:i] + '<meta name="description" content="Run every SeedScope calculation module\'s built-in self-test in your own browser: statistics against R and SciPy reference values, planted-signal and null data." />' + head[j:]
head = head.replace("https://marzan.org/seedscope/benchmark/", "https://marzan.org/seedscope/selftest/")
body = """<body>
<main>
  <a class="back" href="../">&larr; Back to SeedScope</a>
  <section class="hero">
    <div class="eyebrow">Verification &middot; runs in your browser</div>
    <h1>Live <span class="grad">self-test</span></h1>
    <p class="lede">Every calculation in the SeedScope Pro tools ships with its own checks. This page runs all of them here, on your device, with the same code the tools use: statistics against R and SciPy reference values and textbook examples, planted signals that must be found, and shuffled data that must stay silent.</p>
    <div class="kpis" id="kpis"></div>
    <p class="muted" id="status" aria-live="polite">Running&hellip;</p>
    <button class="dl" type="button" id="run">Run again</button>
  </section>
  <div id="list"></div>
  <p class="foot">Nothing leaves your browser. Results depend only on the code, not on the server. Browser: <span id="ua"></span>. See also the <a href="../validation/">tool validation</a>, the <a href="../benchmark/">benchmark</a> and the <a href="../datasets/">data library</a>.</p>
</main>
<script type="module" src="selftest.js"></script>
</body>
</html>
"""
(root / "selftest").mkdir(exist_ok=True)
(root / "selftest/index.html").write_text(head + "  " + style + "\n  " + extra + "\n</head>\n" + body, encoding="utf-8", newline="\n")
print("ok")
