"""RQ2: which skill properties are associated with how widely a skill is reused?

Joins the copy-count table (one row per unique SKILL.md, copy_count = distinct repos) with
the representative copy's properties from `artifacts` (dedup_primary = 1), then compares
"widely copied" (copy_count >= a cutoff) with "never copied" (copy_count = 1).

Properties:
    body_chars, description_length   skill and description length
    heading_count, list_item_count, code_block_count   structure of the body
    flesch_reading_ease              readability of the prose (code stripped, English only)
    has_bundled_files                sibling_count > 0 (representative copy only)

Each property gets a Mann-Whitney U test with Cliff's delta (bundled files: chi-square test
with an odds ratio). Holm correction is applied across all properties tested for one cutoff.
Results are associations, not causes.

Usage (from the repo root):
    python src/rq2_features.py                                  # sample (SQLite), 90th-percentile cutoff
    python src/rq2_features.py --min-copies 2 3                 # fixed cutoffs, one output set each
    python src/rq2_features.py --dataset full --parquet-dir data/full \
        --copy-counts data/full/copy_counts_full.csv --min-copies 2 3 --readability-fraction 0.05
    python src/rq2_features.py --mock                           # synthetic data, for testing
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DEFAULT_DB = ROOT / "data" / "sample" / "agent_skills_sample.db"
TOP_FRACTION = 0.10
CHUNK = 20_000
LENGTH_PROPS = ["body_chars", "description_length", "heading_count",
                "list_item_count", "code_block_count", "flesch_reading_ease"]
TEXT_COLS = ["heading_count", "list_item_count", "code_block_count", "flesch_reading_ease"]

PROPERTIES_SQL = """
SELECT file_sha, body_chars, LENGTH(description) AS description_length,
       frontmatter_valid, sibling_count, composition_truncated,
       CASE WHEN frontmatter_valid = 1 THEN 'ok'
            WHEN content LIKE '---%' THEN 'malformed'
            ELSE 'missing' END AS frontmatter_status,
       content
FROM artifacts
WHERE dedup_primary = 1
"""

# --- text measures ---------------------------------------------------------------------

FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n.*?\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*\1[ \t]*$|\Z)", re.S | re.M)
HEADING = re.compile(r"^#{1,6}[ \t]+\S", re.M)
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+\S", re.M)
INLINE_CODE = re.compile(r"`[^`\n]*`")
URL = re.compile(r"https?://\S+")
HTML_TAG = re.compile(r"<[^>\n]+>")
MD_LINK = re.compile(r"\[([^\]\n]*)\]\([^)\n]*\)")
LINE_MARKER = re.compile(r"^[ \t]*(?:#{1,6}|[-*+]|\d{1,3}[.)]|>)[ \t]+", re.M)
STOPWORDS = frozenset(
    "the a an and or of to in is are for with on as by this that it be at from you your "
    "if when use can will not but have has do does should must any all each".split())
MIN_WORDS = 50
MIN_ASCII_SHARE = 0.90
MIN_STOPWORD_SHARE = 0.15


def split_body(content):
    """Return the text after the front matter block (all of it if there is none)."""
    m = FRONTMATTER.match(content)
    return content[m.end():] if m else content


def structure_counts(body):
    """Headings, list items and fenced code blocks; headings and lists inside code don't count."""
    blocks = sum(1 for _ in FENCE.finditer(body))
    prose = FENCE.sub(" ", body)
    return len(HEADING.findall(prose)), len(LIST_ITEM.findall(prose)), blocks, prose


def clean_prose(prose):
    """Strip markdown and code so readability formulas see sentences, one per line."""
    text = INLINE_CODE.sub(" ", prose)
    text = MD_LINK.sub(r"\1", text)
    text = URL.sub(" ", text)
    text = HTML_TAG.sub(" ", text)
    text = LINE_MARKER.sub("", text)
    text = re.sub(r"[*_|~]", " ", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "\n".join(ln if ln[-1] in ".!?:;" else ln + "." for ln in lines)


def looks_english(text):
    """Cheap, deterministic check: mostly ASCII letters and a normal share of English function words."""
    alpha = sum(ch.isalpha() for ch in text)
    if alpha == 0:
        return False
    ascii_letters = sum("a" <= ch.lower() <= "z" for ch in text)
    words = re.findall(r"[A-Za-z']+", text)
    if len(words) < MIN_WORDS or ascii_letters / alpha < MIN_ASCII_SHARE:
        return False
    return sum(w.lower() in STOPWORDS for w in words) / len(words) >= MIN_STOPWORD_SHARE


def flesch_score(prose):
    """Flesch Reading Ease of the prose, or NaN if it is not English or too short."""
    import textstat

    text = clean_prose(prose)
    return textstat.flesch_reading_ease(text) if looks_english(text) else np.nan


def in_fraction(file_sha, fraction):
    """Deterministic subsample by hash prefix, so reruns pick the same skills."""
    return fraction >= 1 or int(file_sha[:8], 16) / 16 ** 8 < fraction


def text_features(content, with_readability):
    if not isinstance(content, str):
        return dict.fromkeys(TEXT_COLS, np.nan)
    headings, items, blocks, prose = structure_counts(split_body(content))
    flesch = flesch_score(prose) if with_readability else np.nan
    return {"heading_count": headings, "list_item_count": items,
            "code_block_count": blocks, "flesch_reading_ease": flesch}


# --- loading ---------------------------------------------------------------------------

def load_properties(db, parquet_dir, readability_fraction=1.0):
    """Stream the representative rows, keeping numbers only (the full text never sits in memory)."""
    import duckdb

    con = duckdb.connect()
    if parquet_dir:
        glob = str(Path(parquet_dir) / "artifacts" / "*.parquet")
        con.execute(f"CREATE VIEW artifacts AS SELECT * FROM read_parquet('{glob}')")
    else:
        con.execute("INSTALL sqlite; LOAD sqlite")
        con.execute(f"ATTACH '{db}' AS s (TYPE sqlite, READ_ONLY); USE s")
    cur = con.execute(PROPERTIES_SQL)
    names = [d[0] for d in cur.description if d[0] != "content"]
    cols = {n: [] for n in names + TEXT_COLS}
    while True:
        chunk = cur.fetchmany(CHUNK)
        if not chunk:
            break
        for row in chunk:
            rec = dict(zip([d[0] for d in cur.description], row))
            feats = text_features(rec.pop("content"), in_fraction(rec["file_sha"], readability_fraction))
            for k, v in {**rec, **feats}.items():
                cols[k].append(v)
    return pd.DataFrame(cols)


def build_table(copy_counts, props):
    """Left-join on file_sha; every skill in the copy-count table must have a representative."""
    df = copy_counts[["file_sha", "copy_count"]].merge(props, on="file_sha", how="left", validate="1:1")
    assert df["frontmatter_status"].notna().all(), "skills without a representative row"
    for col in ("body_chars", "description_length", "sibling_count"):
        df[col] = pd.to_numeric(df[col])
    df["has_bundled_files"] = np.where(df["sibling_count"].isna(), np.nan, df["sibling_count"] > 0)
    return df


# --- statistics ------------------------------------------------------------------------

def label_groups(df, min_copies=None):
    """Return df with a 'group' column ('wide', 'never' or '') and the cutoff used.

    The cutoff is `min_copies` if given, else the 90th percentile of copy_count.
    """
    cutoff = float(min_copies) if min_copies else float(df["copy_count"].quantile(1 - TOP_FRACTION))
    out = df.copy()
    out["group"] = np.where(out["copy_count"] == 1, "never", "")
    if cutoff <= 1:
        print(f"WARNING: cutoff is {cutoff:g}; 'wide' and 'never' overlap. Raise with team.")
    else:
        out.loc[out["copy_count"] >= cutoff, "group"] = "wide"
    return out, cutoff


def cliffs_delta(x, y):
    """Cliff's delta = 2U/(n1*n2) - 1, positive when x tends to be larger than y."""
    u = stats.mannwhitneyu(x, y, alternative="two-sided").statistic
    return 2 * u / (len(x) * len(y)) - 1


def effect_label(delta):
    """Romano et al. thresholds for |Cliff's delta|."""
    d = abs(delta)
    return "negligible" if d < 0.147 else "small" if d < 0.33 else "medium" if d < 0.474 else "large"


def holm_adjust(pvalues):
    """Holm step-down adjusted p-values, in the input order."""
    p = np.asarray(pvalues, dtype=float)
    adj = np.empty(len(p))
    running = 0.0
    for rank, i in enumerate(np.argsort(p)):
        running = max(running, (len(p) - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def compare_length(df, col):
    wide = df.loc[df["group"] == "wide", col].dropna()
    never = df.loc[df["group"] == "never", col].dropna()
    test = stats.mannwhitneyu(wide, never, alternative="two-sided")   # one test gives U and p
    delta = 2 * test.statistic / (len(wide) * len(never)) - 1         # same formula as cliffs_delta
    return {
        "property": col, "n_wide": len(wide), "n_never": len(never),
        "median_wide": wide.median(), "median_never": never.median(),
        "mean_wide": wide.mean(), "mean_never": never.mean(),
        "cliffs_delta": delta, "effect": effect_label(delta), "p_value": test.pvalue,
    }


def compare_bundled(df, name="has_bundled_files"):
    sub = df[df["group"].isin(["wide", "never"]) & df["has_bundled_files"].notna()]
    t = pd.crosstab(sub["group"], sub["has_bundled_files"].astype(bool)).reindex(
        index=["wide", "never"], columns=[True, False], fill_value=0)
    a, b = t.loc["wide", True], t.loc["wide", False]
    c, d = t.loc["never", True], t.loc["never", False]
    odds = ((a + 0.5) * (d + 0.5)) / ((b + 0.5) * (c + 0.5))  # +0.5 avoids zero cells
    return {
        "property": name, "n_wide": a + b, "n_never": c + d,
        "share_wide": a / (a + b), "share_never": c / (c + d),
        "odds_ratio": odds, "p_value": stats.chi2_contingency(t.values)[1],
    }


def final_table(df):
    """One row per property, Holm-adjusted across the family, plus a sensitivity row."""
    rows = [compare_length(df, c) for c in LENGTH_PROPS if df[c].notna().any()]
    rows.append(compare_bundled(df))
    res = pd.DataFrame(rows)
    res["p_holm"] = holm_adjust(res["p_value"])
    # Sensitivity: truncated folder listings undercount bundled files. Not part of the Holm family.
    sens = pd.DataFrame([compare_bundled(df[df["composition_truncated"] != 1],
                                         "has_bundled_files_excl_truncated")])
    return pd.concat([res, sens], ignore_index=True)


# --- outputs ---------------------------------------------------------------------------

def mock_table(n=5000, seed=0):
    """Synthetic table with the real columns, so the pipeline can be tested offline."""
    rng = np.random.default_rng(seed)
    status = rng.choice(["ok", "missing", "malformed"], n, p=[0.9, 0.06, 0.04])
    sib = rng.poisson(1.0, n).astype(float)
    return pd.DataFrame({
        "file_sha": [f"{i:040x}" for i in range(n)],
        "copy_count": np.minimum(rng.zipf(1.8, n), 500),
        "body_chars": rng.lognormal(6, 1, n).astype(int),
        "description_length": np.where(status == "ok", rng.lognormal(4, 0.5, n).astype(int), np.nan),
        "frontmatter_valid": (status == "ok").astype(int),
        "sibling_count": sib,
        "composition_truncated": (rng.random(n) < 0.13).astype(int),
        "frontmatter_status": status,
        "heading_count": rng.poisson(5, n), "list_item_count": rng.poisson(12, n),
        "code_block_count": rng.poisson(3, n),
        "flesch_reading_ease": np.where(rng.random(n) < 0.8, rng.normal(40, 15, n), np.nan),
        "has_bundled_files": sib > 0,
    })


def make_chart(df, label, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Structure counts (headings, code blocks) carry the clearest signal, so show them
    # alongside the size and readability panels rather than length and readability alone.
    panels = [("body_chars", "Skill length (chars)", True),
              ("heading_count", "Headings", False),
              ("code_block_count", "Code blocks", False),
              ("description_length", "Description length (chars)", True),
              ("list_item_count", "List items", False),
              ("flesch_reading_ease", "Flesch Reading Ease", False)]
    fig, axes = plt.subplots(2, 3, figsize=(10, 6))
    for ax, (col, title, log) in zip(axes.ravel(), panels):
        data = [df.loc[df["group"] == g, col].dropna() for g in ("never", "wide")]
        if log:
            data = [d.clip(lower=1) for d in data]
        if any(len(d) == 0 for d in data):
            ax.set_title(f"{title}\n(no data)", fontsize=9)
            continue
        ax.boxplot(data, tick_labels=["never copied", "widely copied"], showfliers=False)
        if log:
            ax.set_yscale("log")
        ax.set_title(title, fontsize=9)
    fig.suptitle(f"Data: {label}", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def analyse(df, label, min_copies, out_dir, log):
    df, cutoff = label_groups(df, min_copies)
    tag = f"ge{int(cutoff)}"
    log(f"[{label}] cutoff: widely copied = copy_count >= {cutoff:g}")
    log(df["group"].value_counts().rename({"": "(in between)"}).to_string())
    res = final_table(df)
    res.insert(0, "data", label)
    res["cutoff"] = cutoff
    res.to_csv(out_dir / f"rq2_comparison_{label}_{tag}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        log(res.to_string(index=False))
    make_chart(df, label, out_dir / f"rq2_lengths_{label}_{tag}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["sample", "full"], default="sample")
    ap.add_argument("--copy-counts", default=str(RESULTS / "copy_counts_sample.csv"))
    ap.add_argument("--db", default=str(DEFAULT_DB), help="sample SQLite file")
    ap.add_argument("--parquet-dir", help="full-dataset Parquet mirror (artifacts/ subfolder)")
    ap.add_argument("--min-copies", type=int, nargs="+",
                    help="widely copied = copy_count >= each value (default: 90th percentile)")
    ap.add_argument("--readability-fraction", type=float, default=1.0,
                    help="share of skills scored for readability, picked by hash prefix (default 1)")
    ap.add_argument("--out-dir", default=str(RESULTS))
    ap.add_argument("--mock", action="store_true", help="use synthetic data (label 'mock')")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = []

    def log(msg):
        print(msg)
        lines.append(msg)

    if args.mock:
        df, label = mock_table(), "mock"
    else:
        label = args.dataset
        cc = pd.read_csv(args.copy_counts)
        assert cc["file_sha"].notna().all() and cc["file_sha"].is_unique, "need one row per SKILL.md"
        assert (cc["copy_count"] >= 1).all(), "copy_count must be >= 1"
        props = load_properties(args.db, args.parquet_dir, args.readability_fraction)
        df = build_table(cc, props)

    log(f"[{label}] {len(df):,} unique skills")
    # Count, don't drop, skills with missing or malformed frontmatter.
    fm = df["frontmatter_status"].value_counts().rename_axis("frontmatter_status").reset_index(name="n")
    fm["share"] = fm["n"] / len(df)
    fm.insert(0, "data", label)
    fm.to_csv(out_dir / f"rq2_frontmatter_{label}.csv", index=False)
    log(fm.to_string(index=False))
    log(f"[{label}] skills with no description: {df['description_length'].isna().sum():,}; "
        f"no folder listing: {df['sibling_count'].isna().sum():,}")
    scored = df["flesch_reading_ease"].notna().sum()
    log(f"[{label}] readability scored for {scored:,} skills (English, prose only; "
        f"fraction sampled = {args.readability_fraction:g})")

    for k in (args.min_copies or [None]):
        analyse(df, label, k, out_dir, log)
    (out_dir / f"rq2_summary_{label}.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
