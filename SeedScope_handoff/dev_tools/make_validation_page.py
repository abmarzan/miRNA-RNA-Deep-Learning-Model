import pathlib
root = pathlib.Path(r"E:/1. Github/3. portfolio-source/seedscope")
src = (root / "benchmark/index.html").read_text(encoding="utf-8")
style = src[src.index("<style>"):src.index("</style>") + 8]
style = style.replace("--bar-ts: #b45309; }", "--bar-ts: #b45309; --bar-bad: #b91c1c; }").replace("--bar-ts: #fbbf24; }", "--bar-ts: #fbbf24; --bar-bad: #f87171; }")
body = """<body>
<main>
  <a class="back" href="../">&larr; Back to SeedScope</a>
  <section class="hero">
    <div class="eyebrow">Validation &middot; 164 public experiments</div>
    <h1>Tool <span class="grad">validation</span></h1>
    <p class="lede">Does SeedScope find the right miRNA when the answer is known? We collected 164 published experiments in which one miRNA was added to or removed from human cells, fixed the rules before looking at any result, and asked the expression tools to name the miRNA &mdash; with negative controls run the same way.</p>
    <div class="kpis" id="kpis"></div>
  </section>
  <nav class="secnav" aria-label="Sections"><a href="#top1">Right miRNA on top</a><a href="#controls">Negative controls</a><a href="#learned">What we changed</a><a href="#spot">Spot checks</a><a href="#scope">Scope and gaps</a><a href="#methods">Methods</a></nav>
  <div class="explain reveal">
    <div><b>Seed-family rank</b>All 2,183 human miRNA seed families are scored on the same expression data. Rank 1 = the transfected miRNA explains the data better than every other family.</div>
    <div><b>Sylamer rank</b>All 16,384 seven-letter words are tested for enrichment among the most repressed genes. Rank 1 = the miRNA's own seed match is the single most enriched word.</div>
    <div><b>Negative control</b>The same test on data where the answer should be &ldquo;nothing&rdquo;: unrelated seeds, shuffled genes, and real transfections with a non-human control duplex.</div>
    <div><b>95% confidence interval</b>Wilson interval for a proportion: the range the true rate plausibly lies in, given n.</div>
  </div>
  <div class="note ok"><b>In one sentence:</b> across 164 independent experiments the transfected miRNA's seed family ranked first among 2,183 families in 51.2% of cases (95% CI 43.6&ndash;58.8%; 55.6% for gain-of-function), and no unrelated seed or shuffled data set ever reached rank 1 (0 of 164 each).</div>

  <h2 id="top1"><span class="n">1</span>Does the right miRNA come out on top?</h2>
  <div class="card"><div class="card-head"><h3>Share of experiments in which the true miRNA ranks first (or in the top 5)</h3><button class="dl" type="button" data-dl="chart-top1">Download figure (SVG)</button></div>
    <div class="chart" id="chart-top1"></div>
    <p class="muted">Bars: proportion with 95% Wilson CI. <b>Primary set</b>: one contrast per study, seed, cell line and direction (n = 85), so studies with many time points do not dominate. <b>All contrasts</b>: n = 164. <b>Gain of function</b>: mimics, duplexes and expression vectors (n = 151).</p>
  </div>
  <div class="card"><div class="card-head"><h3>Results by experiment type</h3></div>
    <div class="tbl"><table><thead><tr><th>Set</th><th class="num">n</th><th class="num">Family rank 1</th><th class="num">Family rank &le; 5</th><th class="num">Sylamer rank 1</th><th class="num">Median family rank</th></tr></thead><tbody id="tbl-sets"></tbody></table></div>
    <p class="muted">Loss-of-function experiments (inhibitors, sponges, knockouts; n = 13) are much weaker, as expected: an inhibitor only de-represses targets of a miRNA the cells already express, so the signal is small.</p>
  </div>

  <h2 id="controls"><span class="n">2</span>Negative controls</h2>
  <div class="card"><div class="card-head"><h3>How often a test fires when it should not</h3><button class="dl" type="button" data-dl="chart-controls">Download figure (SVG)</button></div>
    <div class="chart" id="chart-controls"></div>
    <p class="muted">Rank-based read-outs never placed an unrelated seed or shuffled data first (0 of 164; 95% CI 0&ndash;2.3%). The classic cumulative-distribution (CDF) shift test, in contrast, reached P &lt; 0.05 for 22.1% of random seeds on 17 real control-duplex arrays (340 tests) and for 24.4% of unrelated seeds on real experiments &mdash; about four times the nominal 5%. It is well calibrated only on shuffled data (4.9%).</p>
  </div>

  <h2 id="learned"><span class="n">3</span>What we changed because of this</h2>
  <ul>
    <li><b>The CDF-shift P is not enough on its own.</b> Gene&ndash;gene correlation and 3&prime;UTR-length effects make it over-reject on real data. The Expression integration tool now says so next to the result and reports a <b>calibrated seed-family rank</b>: where the chosen miRNA stands among all 2,183 families on your own data, with an empirical p.</li>
    <li><b>Rank first, then interpret.</b> The read-outs that proved specific here &mdash; seed-family rank and the Sylamer landscape &mdash; are the ones to report; the CDF plot remains as a visual.</li>
    <li><b>Inhibitor experiments are low-power.</b> With loss-of-function data, a weak or absent signal is the expected outcome, not evidence against the miRNA.</li>
  </ul>

  <h2 id="spot"><span class="n">4</span>Spot checks on known biology</h2>
  <div class="explain reveal" id="spot-cards"></div>
  <p class="muted">Single, well-known examples run through the live tools on the server's reference data. They illustrate behaviour; the 164-experiment results above are the evidence.</p>

  <h2 id="scope"><span class="n">5</span>Scope and honest gaps</h2>
  <ul>
    <li><b>siRNA off-targets are not validated here.</b> Public siRNA expression studies (e.g. Jackson et al. 2006) name their siRNAs only internally; no GEO record gives the guide sequences, so the true seed cannot be known. Those data sets were excluded by a rule set in advance rather than guessed.</li>
    <li><b>Many contrasts come from three large studies</b> (Linsley 2007, He 2007, Grimson 2007). The primary set (one contrast per study, seed, cell line and direction) corrects for this; its numbers are lower and are the ones to quote.</li>
    <li><b>Microarray era.</b> Most usable public perturbation data are two-colour or Affymetrix arrays; several RNA-seq series could not be used because GEO holds no processed matrix for them.</li>
    <li><b>Predictions remain predictions.</b> Ranking the right miRNA first in about half of experiments is strong evidence that the signal is real, not a guarantee for any single data set.</li>
  </ul>

  <h2 id="methods"><span class="n">6</span>How the validation was built</h2>
  <ul>
    <li><b>Pre-registered rules.</b> Inclusion and exclusion criteria (human cells; one miRNA perturbed; matched control on the same platform; processed GEO matrix; &ge; 5,000 genes mapped) were written down before any result was inspected and applied by script.</li>
    <li><b>Data.</b> 164 contrasts from 26 NCBI GEO series, 59 miRNAs (38 distinct seeds), 29 cell backgrounds, 12 platforms; per-gene log2 fold changes against matched controls; sign conventions taken from each sample's own value definition.</li>
    <li><b>Reference.</b> MANE Select v1.5 3&prime;UTRs built from the NCBI GTF (stop codon verified for every transcript); miRBase human mature miRNAs grouped into 2,183 seed families (nucleotides 2&ndash;8).</li>
    <li><b>Tests.</b> Seed-family scan (Mann&ndash;Whitney z of genes with a &ge; 7mer site vs genes without a site, every family ranked); Sylamer-style word enrichment (van Dongen et al. 2008; hypergeometric over leading cut-offs, 16,384 seven-mers); CDF shift (Lim et al. 2005; Grimson et al. 2007). Negative controls: unrelated seed, label shuffle, control-duplex arrays.</li>
    <li><b>Implementation check.</b> <span id="crosscheck">The website's JavaScript implementations are being cross-checked against the independent Python reference on all 164 experiments.</span></li>
    <li><b>Studies included</b> (first author, year, GEO): <span id="studies"></span>.</li>
  </ul>
  <p class="foot">Source: SeedScope independent tool validation, 2026-10-01 (public data only: NCBI GEO, NCBI RefSeq MANE, miRBase). Summary figures are shown here; the per-experiment tables, scripts and report are kept outside the public code repository and are available on request: <a href="mailto:marzansust16@gmail.com">marzansust16@gmail.com</a>. See also the <a href="../benchmark/">benchmark</a> and the <a href="../datasets/">data library</a>.</p>
</main>
<script type="module" src="validation.js"></script>
</body>
</html>
"""
head = src[:src.index("<style>")]
head = head.replace("<title>SeedScope benchmark</title>", "<title>SeedScope tool validation</title>")
i = head.index('<meta name="description"'); j = head.index("/>", i) + 2
head = head[:i] + '<meta name="description" content="SeedScope expression tools tested on 164 public miRNA perturbation experiments from NCBI GEO: how often the true miRNA ranks first, with negative controls and confidence intervals." />' + head[j:]
head = head.replace("https://marzan.org/seedscope/benchmark/", "https://marzan.org/seedscope/validation/")
(root / "validation").mkdir(exist_ok=True)
(root / "validation/index.html").write_text(head + "  " + style + "\n</head>\n" + body, encoding="utf-8", newline="\n")
print("ok")
