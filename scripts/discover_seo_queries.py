#!/usr/bin/env python3
"""Adaptive GSC & Dual-Engine Autocomplete Discovery + Guardrailed SEO Expander (v5.5)."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from gsc_autopilot import (  # noqa: E402
    evaluate_indexation_gate,
    fetch_dual_autocomplete,
    fetch_gsc_search_signals,
)

ROOT_DIR = SCRIPTS_DIR.parent
PUBLIC_DIR = ROOT_DIR / "public"
RATES_PATH = PUBLIC_DIR / "gpu_rates.json"
TARGETS_PATH = PUBLIC_DIR / "seo_targets.json"
SIGNALS_PATH = PUBLIC_DIR / "live_search_signals.json"
SITEMAP_PATH = PUBLIC_DIR / "sitemap.xml"
SITE_PROP = "sc-domain:gpurentalrates.com"
SITE_URL = "https://gpurentalrates.com/"
KEY_ALIASES: dict[str, str] = {"A100_40G": "A100"}

COMMERCIAL_RE = re.compile(
    r"\b(price|prices|pricing|cost|costs|rate|rates|rental|rentals|rent|cloud|vs|versus|"
    r"compare|comparison|cheap|cheapest|hourly|cluster|spot|hosting|provider|providers|instance)\b"
    r"|per hour|on-demand|on demand"
)
NOISE_SUBSTRINGS: tuple[str, ...] = (
    "release date", "driver", "drivers", "wallpaper", "stock price", "stock symbol",
    "laptop", "gaming pc", "overclock", "waterblock", "unboxing", "fortnite", "minecraft", "bios",
)
CORE_SEEDS: tuple[str, ...] = (
    "gpu rental ", "cloud gpu ", "h100 rental ", "h200 rental ", "b200 gpu ", "b300 gpu ",
    "l40s gpu ", "a100 rental ", "rtx 5090 cloud ", "rtx 4090 cloud ", "rtx 6000 ada ",
    "gh200 cloud ", "h100 vs h200 ", "h200 vs b200 ", "h100 vs a100 ",
)

GPU_CANDIDATE_SPECS: tuple[tuple[str, list[str], str, str, int, int, str, str, list[list[str]], int], ...] = (
    (
        "gh200-rental-rates", ["GH200"], "NVIDIA GH200 Grace Hopper Cloud Rental Rates & Hourly Price",
        "NVIDIA GH200 Grace Hopper", 1, 72, "Hyperscaler Grace Hopper Superchip Benchmark",
        "NVIDIA GH200 couples a 72-core Grace ARM CPU with 96 GB–144 GB HBM3/HBM3e Hopper GPU over 900 GB/s NVLink-C2C coherent memory, ideal for unified CPU+GPU KV-cache offloading, graph analytics, and memory-bound scientific workloads.",
        [["gh200", "grace hopper"]], 2,
    ),
    (
        "rtx-3090-rental-rates", ["RTX3090"], "NVIDIA RTX 3090 24GB Cloud GPU Rental Rates & Hourly Cost",
        "NVIDIA RTX 3090 24GB", 2, 40, "Budget 24GB Prosumer Cloud GPU Benchmark",
        "RTX 3090 (24 GB GDDR6X, 936 GB/s) remains the lowest-cost 24 GB VRAM entry point for budget QLoRA fine-tuning, Stable Diffusion batch workers, Whisper audio pipelines, and student/indie prototyping.",
        [["3090", "rtx 3090"]], 2,
    ),
    (
        "a40-l4-rental-rates", ["A40", "L4"], "NVIDIA A40 48GB & L4 24GB Cloud GPU Rental Rates",
        "NVIDIA A40 & L4", 2, 72, "AWS g6 / GCP g2 Inference GPU List",
        "NVIDIA A40 (48 GB GDDR6 ECC) and L4 (24 GB Ada Lovelace, 72W low-power) target high-density PCIe inference, vGPU media transcoding, and 24/7 microservice endpoints with predictable enterprise ECC reliability.",
        [["a40", "nvidia l4", "l4 gpu"]], 2,
    ),
    (
        "mi300x-rental-rates", ["MI300X"], "AMD Instinct MI300X 192GB Cloud GPU Rental Rates & Pricing",
        "AMD Instinct MI300X 192GB", 8, 72, "Enterprise 8x MI300X On-Demand Benchmark",
        "AMD Instinct MI300X provides 192 GB HBM3 memory and 5.3 TB/s bandwidth per GPU (1.5 TB per 8x Infinity Fabric node), enabling single-node 70B–405B vLLM/ROCm inference with massive KV-cache headroom.",
        [["mi300x", "instinct mi300"]], 2,
    ),
    (
        "rtx-6000-ada-rental-rates", ["RTX6000Ada"], "NVIDIA RTX 6000 Ada 48GB Cloud GPU Rental Rates & Hourly Price",
        "NVIDIA RTX 6000 Ada 48GB", 2, 72, "Managed Ada Workstation 48GB Cloud List",
        "NVIDIA RTX 6000 Ada (48 GB GDDR6 ECC, 960 GB/s, FP8 4th-Gen Tensor Cores) outperforms Ampere A6000 on 32B–70B quantized LLM serving, 3D rendering, and multimodal inference without H100 SXM5 node premiums.",
        [["6000 ada", "rtx 6000"]], 3,
    ),
    (
        "h100-nvl-rental-rates", ["H100_nvl", "H100"], "NVIDIA H100 NVL 94GB & PCIe Cloud GPU Rental Rates",
        "NVIDIA H100 NVL & PCIe", 2, 72, "Azure NCads H100 v5 / Hyperscaler PCIe List",
        "NVIDIA H100 NVL pairs dual-slot PCIe cards with 94 GB HBM3 per GPU and 3-bridge NVLink (600 GB/s), delivering higher VRAM capacity than standard 80 GB H100 for 70B LLM serving in 2x-GPU air-cooled racks.",
        [["h100 nvl", "h100 pcie", "h100 rental"]], 3,
    ),
    (
        "h100-vs-h200-rental-rates", ["H100", "H200"], "NVIDIA H100 vs H200 Cloud Rental Rates & Hourly Price Comparison",
        "H100 80GB vs H200 141GB", 8, 72, "AWS p5 vs p5en 8x Hopper List Benchmark",
        "Compare H100 (80 GB HBM3, 3.35 TB/s) vs H200 (141 GB HBM3e, 4.8 TB/s): H100 wins on raw $/hr floor for compute-bound training, whereas H200 cuts $/token by 25%–40% on memory-bandwidth-bound 70B+ long-context vLLM serving.",
        [["h100"], ["h200"]], 6,
    ),
    (
        "h200-vs-b200-rental-rates", ["H200", "B200"], "NVIDIA H200 vs B200 Blackwell Cloud Rental Rates Comparison",
        "H200 141GB vs B200 192GB", 8, 168, "Hyperscaler Hopper vs Blackwell 8x Node List",
        "Compare H200 SXM5 (141 GB, 4.8 TB/s, 900 GB/s NVLink 4) against B200 SXM6 (192 GB, 8.0 TB/s, 1.8 TB/s NVLink 5, native FP4): choose H200 for broad availability and lower hourly node spend, or B200 for frontier MoE training and FP4 reasoning.",
        [["h200"], ["b200"]], 6,
    ),
    (
        "rtx-5090-vs-rtx-4090-rental", ["RTX5090", "RTX4090"], "RTX 5090 vs RTX 4090 Cloud GPU Rental Rates & Price/Performance",
        "RTX 5090 32GB vs RTX 4090 24GB", 2, 40, "Prosumer Workstation Cloud GPU List",
        "RTX 5090 (32 GB GDDR7, 1.79 TB/s, PCIe Gen5) adds 33% more VRAM and 77% higher memory bandwidth than RTX 4090 (24 GB GDDR6X, 1.01 TB/s), fitting 32B 4-bit LLMs on a single GPU while RTX 4090 leads on lowest hourly floor.",
        [["5090"], ["4090"]], 4,
    ),
    (
        "h100-vs-a100-rental-rates", ["H100", "A100_80G", "A100"], "NVIDIA H100 vs A100 Cloud GPU Rental Rates & Cost Comparison",
        "H100 80GB vs A100 80GB/40GB", 8, 72, "AWS p5.48xlarge vs p4de.24xlarge List",
        "H100 SXM5 delivers ~2.5x–3x faster FP8/BF16 Transformer throughput than A100 80GB SXM4 at less than 1.5x the NeoCloud hourly rental rate, making H100 cheaper per trained token while A100 remains ideal for steady VRAM-bound 7B–34B services.",
        [["h100"], ["a100"]], 6,
    ),
    (
        "h100-vs-l40s-rental-rates", ["H100", "L40S"], "NVIDIA H100 vs L40S 48GB Cloud GPU Rental Rates Comparison",
        "H100 80GB vs L40S 48GB", 4, 72, "AWS EC2 p5 vs g6e On-Demand Benchmark",
        "L40S 48GB PCIe offers Ada FP8 Tensor Cores at roughly half the hourly price of H100 80GB, excelling at single-GPU multimodal inference and 3D rendering, whereas H100 HBM3 + NVLink dominates multi-GPU LLM training and high-concurrency vLLM.",
        [["h100"], ["l40s"]], 6,
    ),
    (
        "b200-vs-b300-rental-rates", ["B200", "B300"], "NVIDIA B200 vs B300 Blackwell Ultra Cloud Rental Rates",
        "B200 192GB vs B300 288GB", 8, 168, "Tier-1 Hyperscaler Blackwell 8x Node List",
        "B200 SXM6 (192 GB HBM3e) provides the lowest Blackwell hourly entry point, while B300 Blackwell Ultra (288 GB HBM3e, 2.3 TB per 8x node) eliminates multi-node pipeline parallelism for 405B–1T+ parameter MoE models.",
        [["b200"], ["b300"]], 6,
    ),
)

PROVIDER_SPECS: tuple[tuple[str, list[str], str, str, list[list[str]], int], ...] = (
    ("lambda-gpu-pricing", ["Lambda"], "Lambda Cloud GPU Pricing & Live Hourly Rental Rates", "Lambda Cloud GPUs", [["lambda"]], 3),
    ("hyperstack-gpu-pricing", ["Hyperstack"], "Hyperstack Cloud GPU Pricing & Live Hourly Rental Rates", "Hyperstack Cloud GPUs", [["hyperstack"]], 3),
    ("nebius-gpu-pricing", ["Nebius"], "Nebius AI Cloud GPU Pricing & H100/H200/B200 Hourly Rates", "Nebius AI Cloud GPUs", [["nebius"]], 3),
    ("crusoe-gpu-pricing", ["Crusoe"], "Crusoe Cloud GPU Pricing & Clean-Compute Hourly Rates", "Crusoe Cloud GPUs", [["crusoe"]], 3),
    ("massed-compute-pricing", ["Massed Compute"], "Massed Compute GPU Pricing & Live Hourly Rental Rates", "Massed Compute GPUs", [["massed compute", "massed"]], 3),
    ("vultr-gpu-pricing", ["Vultr"], "Vultr Cloud GPU Pricing & On-Demand Hourly Rental Rates", "Vultr Cloud GPUs", [["vultr"]], 1),
    ("latitude-sh-gpu-pricing", ["Latitude"], "Latitude.sh Bare-Metal GPU Pricing & Hourly Rates", "Latitude.sh Bare-Metal GPUs", [["latitude.sh", "latitude sh", "latitude"]], 3),
    ("lambda-vs-hyperstack-pricing", ["Lambda", "Hyperstack"], "Lambda vs Hyperstack GPU Pricing & Live Stock Comparison", "Lambda vs Hyperstack", [["lambda"], ["hyperstack"]], 6),
    ("nebius-vs-lambda-gpu", ["Nebius", "Lambda"], "Nebius AI vs Lambda Cloud GPU Pricing & Hopper/Blackwell Rates", "Nebius AI vs Lambda", [["nebius"], ["lambda"]], 6),
    ("crusoe-vs-lambda-pricing", ["Crusoe", "Lambda"], "Crusoe Cloud vs Lambda GPU Pricing & Cluster Cost Comparison", "Crusoe vs Lambda", [["crusoe"], ["lambda"]], 6),
)


def is_commercial_query(query: str) -> bool:
    ql = query.lower().strip()
    if not ql or any(ns in ql for ns in NOISE_SUBSTRINGS):
        return False
    return bool(COMMERCIAL_RE.search(ql))


def _build_dynamic_seeds(rates_data: dict[str, object]) -> list[str]:
    seeds: list[str] = list(CORE_SEEDS)
    for g in rates_data.get("gpu_summaries") or []:
        if isinstance(g, dict):
            gk = str(g.get("gpu_key") or "").lower().replace("_80g", "").replace("_40g", "").replace("_", " ")
            cand = f"{gk} gpu price"
            if gk and not any(gk in s for s in seeds):
                seeds.append(cand)
    prov_counts = Counter(
        str(r.get("provider_name") or "") for r in (rates_data.get("offers") or []) if not r.get("is_reference")
    )
    for pname, _ in prov_counts.most_common(8):
        clean = re.sub(r"\s*\(.*?\)", "", pname).strip().lower()
        if clean:
            seeds.append(f"{clean} gpu pricing")
    for extra in ("nebius gpu pricing", "vultr gpu pricing", "latitude sh gpu", "lambda vs hyperstack"):
        seeds.append(extra)
    return list(dict.fromkeys(seeds))[:26]


def _synthesize_candidate_pool(rates_data: dict[str, object]) -> list[dict[str, object]]:
    pool: list[dict[str, object]] = []
    for slug, gkeys, tq, slbl, dcnt, dhrs, rlbl, faq, groups, min_o in GPU_CANDIDATE_SPECS:
        pool.append({
            "trigger_groups": groups, "min_offers": min_o,
            "page": {
                "slug": slug, "gpu_keys": gkeys, "target_query": tq, "short_label": slbl,
                "default_gpu_count": dcnt, "default_hours": dhrs, "ref_label": rlbl, "interconnect_faq": faq,
            },
        })
    covered_provs: set[str] = set()
    for slug, pnames, tq, slbl, groups, min_o in PROVIDER_SPECS:
        if len(pnames) == 1:
            covered_provs.add(pnames[0].lower())
        label_str = " vs ".join(pnames)
        pool.append({
            "trigger_groups": groups, "min_offers": min_o,
            "page": {
                "slug": slug, "provider_names": pnames, "target_query": tq, "short_label": slbl,
                "default_gpu_count": 8, "default_hours": 72,
                "ref_label": "AWS EC2 / GCP On-Demand GPU List Benchmark",
                "interconnect_faq": f"Compare normalized per-GPU hourly pricing ($/GPU/hr), SXM NVLink vs PCIe node interconnects, and live regional stock across {label_str} against standard Hyperscaler on-demand list rates.",
            },
        })
    prov_counts = Counter(
        str(r.get("provider_name") or "") for r in (rates_data.get("offers") or []) if not r.get("is_reference")
    )
    for pname, cnt in prov_counts.most_common():
        if cnt < 4 or any(cp in pname.lower() for cp in covered_provs):
            continue
        clean = re.sub(r"\s*\(.*?\)", "", pname).strip()
        slug_base = re.sub(r"[^a-z0-9]+", "-", clean.lower()).strip("-")
        if not slug_base:
            continue
        pool.append({
            "trigger_groups": [[clean.lower(), slug_base.replace("-", " ")]],
            "min_offers": 4,
            "page": {
                "slug": f"{slug_base}-gpu-pricing",
                "provider_names": [clean],
                "target_query": f"{clean} Cloud GPU Pricing & Live Hourly Rental Rates",
                "short_label": f"{clean} GPUs",
                "default_gpu_count": 4, "default_hours": 72,
                "ref_label": "Hyperscaler On-Demand GPU List Benchmark",
                "interconnect_faq": f"Evaluate {clean} SXM/NVLink multi-GPU clusters vs single-GPU PCIe instances using normalized $/GPU/hr telemetry and live regional stock.",
            },
        })
    return pool


def _count_live_offers(offers: list[dict[str, object]], page_def: dict[str, object]) -> int:
    live = [r for r in offers if not r.get("is_reference")]
    gkeys = [KEY_ALIASES.get(str(k), str(k)) for k in (page_def.get("gpu_keys") or [])]
    pnames = [str(p).lower() for p in (page_def.get("provider_names") or [])]
    is_vs = "-vs-" in str(page_def.get("slug") or "")
    if gkeys:
        if is_vs and len(gkeys) >= 2:
            if not (any(str(r.get("gpu_key")) == gkeys[0] for r in live) and any(str(r.get("gpu_key")) in set(gkeys[1:]) for r in live)):
                return 0
        return sum(1 for r in live if str(r.get("gpu_key")) in set(gkeys))
    if pnames:
        if is_vs and len(pnames) >= 2:
            if not all(any(pn in str(r.get("provider_name") or "").lower() for r in live) for pn in pnames):
                return 0
        return sum(1 for r in live if any(pn in str(r.get("provider_name") or "").lower() for pn in pnames))
    return 0


def _match_candidate_signal(
    groups: list[list[str]], commercial_signals: list[dict[str, object]]
) -> tuple[int, dict[str, object] | None]:
    direct = [
        s for s in commercial_signals
        if int(s.get("score") or 0) >= 520 and all(any(tok in str(s["query"]) for tok in grp) for grp in groups)
    ]
    if direct:
        best = direct[0]
        bonus = 150 if len(groups) >= 2 else 0
        return int(best["score"]) + bonus, best
    if len(groups) >= 2:
        per_grp = [
            next((s for s in commercial_signals if int(s.get("score") or 0) >= 550 and any(tok in str(s["query"]) for tok in grp)), None)
            for grp in groups
        ]
        if all(x is not None for x in per_grp):
            s0, s1 = per_grp[0], per_grp[1]
            assert s0 is not None and s1 is not None
            avg_sc = int((int(s0["score"]) + int(s1["score"])) / 2) - 40
            best_pair = s0 if int(s0["score"]) >= int(s1["score"]) else s1
            return avg_sc, best_pair
    return 0, None


def _build_queries_by_slug(
    pages: list[dict[str, object]], gsc_by_slug: dict[str, list[str]], commercial_signals: list[dict[str, object]]
) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {k: list(v)[:6] for k, v in gsc_by_slug.items() if v}
    stop = {"gpu", "cloud", "rental", "rates", "rate", "pricing", "price", "vs", "nvidia", "sh", "ai", "cost"}
    for p in pages:
        slug = str(p.get("slug") or "")
        if not slug:
            continue
        cur = list(out.get(slug) or [])
        toks = {t for t in re.split(r"[^a-z0-9]+", f"{slug} {p.get('short_label', '')}".lower()) if len(t) >= 2 and t not in stop}
        toks.update(str(pn).lower() for pn in (p.get("provider_names") or []))
        for s in commercial_signals:
            q = str(s.get("query") or "").strip().lower()
            if q and q not in cur and any(tok in q for tok in toks):
                cur.append(q)
                if len(cur) >= 6:
                    break
        if cur:
            out[slug] = cur
    return out


def run_discovery(
    dry_run: bool = False,
    override_baseline: dict[str, object] | None = None,
    override_iso_week: str | None = None,
) -> dict[str, object]:
    now_dt = datetime.now(timezone.utc)
    iso_week = override_iso_week or f"{now_dt.isocalendar()[0]}-W{now_dt.isocalendar()[1]:02d}"
    now_utc = now_dt.strftime("%Y-%m-%d %H:%M UTC")

    rates_data = json.loads(RATES_PATH.read_text(encoding="utf-8"))
    offers = list(rates_data.get("offers") or [])
    targets_cfg = json.loads(TARGETS_PATH.read_text(encoding="utf-8"))
    pages = [dict(p) for p in (targets_cfg.get("pages") or [])]
    existing_slugs = {str(p.get("slug")) for p in pages}
    promotions = [dict(x) for x in (targets_cfg.get("auto_promotions") or [])]

    seeds = _build_dynamic_seeds(rates_data)
    seen: dict[str, dict[str, object]] = {str(x["query"]): x for x in fetch_dual_autocomplete(seeds)}
    gsc_res = fetch_gsc_search_signals(SITE_PROP, SITE_URL)
    for item in list(gsc_res.get("queries") or []):  # type: ignore[arg-type]
        seen[str(item["query"])] = item

    ranked_signals = sorted(seen.values(), key=lambda x: int(x.get("score") or 0), reverse=True)
    commercial_signals = [s for s in ranked_signals if is_commercial_query(str(s.get("query") or ""))]

    sitemap_urls = (
        re.findall(r"<loc>(.*?)</loc>", SITEMAP_PATH.read_text(encoding="utf-8"))
        if SITEMAP_PATH.exists()
        else [SITE_URL] + [f"{SITE_URL}{p['slug']}/" for p in pages]
    )
    baseline_audit = dict(override_baseline or targets_cfg.get("baseline_gsc_audit") or {"verified_date": "2026-12-01", "indexed_count": 1, "sitemap_urls": 10})
    max_weekly = int(targets_cfg.get("max_new_pages_per_week") or 2)
    max_total = int(targets_cfg.get("max_total_pages") or 30)
    gate = evaluate_indexation_gate(SITE_PROP, sitemap_urls, baseline_audit, promotions, iso_week, max_weekly)

    pool = _synthesize_candidate_pool(rates_data)
    ready_candidates: list[dict[str, object]] = []
    for bp in pool:
        page_def = dict(bp["page"])  # type: ignore[arg-type]
        slug = str(page_def["slug"])
        if slug in existing_slugs:
            continue
        live_cnt = _count_live_offers(offers, page_def)
        if live_cnt < int(bp.get("min_offers") or 3):
            continue
        rank_sc, best_sig = _match_candidate_signal(list(bp["trigger_groups"]), commercial_signals)  # type: ignore[arg-type]
        ready_candidates.append({
            "slug": slug, "page": page_def, "live_offers": live_cnt,
            "rank_score": rank_sc, "best_signal": best_sig,
        })
    ready_candidates.sort(key=lambda c: (int(c["rank_score"]), int(c["live_offers"])), reverse=True)

    allowed_now = int(gate.get("allowed_this_run") or 0)
    newly_promoted: list[dict[str, object]] = []
    for cand in ready_candidates:
        if len(pages) >= max_total or len(newly_promoted) >= allowed_now:
            break
        best = cand["best_signal"]
        if not isinstance(best, dict):
            continue
        slug = str(cand["slug"])
        pages.append(dict(cand["page"]))  # type: ignore[arg-type]
        existing_slugs.add(slug)
        rec = {
            "slug": slug, "iso_week": iso_week, "promoted_at_utc": now_utc,
            "trigger_query": best["query"], "trigger_score": best["score"],
            "trigger_source": best["source"], "live_offers_verified": cand["live_offers"],
        }
        promotions.append(rec)
        newly_promoted.append(rec)

    gsc_by_slug = dict(gsc_res.get("queries_by_slug") or {})  # type: ignore[arg-type]
    queries_by_slug = _build_queries_by_slug(pages, gsc_by_slug, commercial_signals)

    if not dry_run:
        targets_cfg["pages"] = pages
        targets_cfg["auto_promotions"] = promotions
        targets_cfg["observed_gsc_queries"] = commercial_signals[:25]
        targets_cfg["queries_by_slug"] = queries_by_slug
        TARGETS_PATH.write_text(json.dumps(targets_cfg, indent=2) + "\n", encoding="utf-8")

        signals_payload = {
            "site": "GPURentalRates.com",
            "version": "5.5",
            "updated_at_utc": now_utc,
            "iso_week": iso_week,
            "gsc_auth_mode": gsc_res.get("auth_mode", "unconfigured"),
            "adaptive_gate": gate,
            "dynamic_seeds_count": len(seeds),
            "total_signals_collected": len(ranked_signals),
            "commercial_signals_count": len(commercial_signals),
            "candidate_pool_total": len(pool),
            "candidate_pool_ready": len(ready_candidates),
            "ranked_ready_candidates": [
                {
                    "slug": c["slug"],
                    "live_offers": c["live_offers"],
                    "rank_score": c["rank_score"],
                    "trigger_query": (c["best_signal"] or {}).get("query") if isinstance(c["best_signal"], dict) else None,
                    "trigger_source": (c["best_signal"] or {}).get("source") if isinstance(c["best_signal"], dict) else None,
                }
                for c in ready_candidates[:18]
            ],
            "active_subpages_count": len(pages),
            "newly_promoted_this_run": newly_promoted,
            "top_live_queries": commercial_signals[:30],
        }
        SIGNALS_PATH.write_text(json.dumps(signals_payload, indent=2) + "\n", encoding="utf-8")

    return {
        "dry_run": dry_run,
        "signals": len(ranked_signals),
        "commercial_signals": len(commercial_signals),
        "candidate_pool_total": len(pool),
        "candidate_pool_ready": len(ready_candidates),
        "adaptive_gate": gate,
        "active_pages": len(pages),
        "newly_promoted": newly_promoted,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--simulate-indexed", type=int, default=None)
    ap.add_argument("--simulate-week", type=str, default=None)
    ns = ap.parse_args()
    sim_base = {"verified_date": "2026-12-01", "indexed_count": ns.simulate_indexed, "sitemap_urls": 10} if ns.simulate_indexed is not None else None
    print(json.dumps(run_discovery(dry_run=ns.dry_run, override_baseline=sim_base, override_iso_week=ns.simulate_week)))
