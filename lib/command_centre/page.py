"""The command centre page: one HTML string, inline CSS/JS/SVG, no external resources."""


def render():
    return PAGE


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Machine resources</title>
<style>
:root{--bg:#f7f7f8;--card:#fff;--ink:#16161a;--mute:#6b6b76;--grid:#ebebef;--soft:#f3f3f6;--s1:#2563eb;--s2:#ea580c;--s3:#0f9fb0;--s4:#c99a06;--s5:#c026d3;
--good:#16a34a;--warn:#d97706;--crit:#dc2626;--accent:#2563eb;--neu:#6b7280;
--good-bg:#16a34a1c;--good-fg:#15803d;--warn-bg:#d977061f;--warn-fg:#b45309;--crit-bg:#dc26261a;--crit-fg:#b91c1c;
--acc-bg:#2563eb18;--acc-fg:#1d4ed8;--neu-bg:#6b72801a;--neu-fg:#4b5563;
--m-opus:#7c3aed;--m-sonnet:#0891b2;--m-haiku:#65a30d;--m-other:#9ca3af;--shadow:0 1px 2px #0000000a}
@media (prefers-color-scheme:dark){:root{--bg:#0b0b0e;--card:#15151a;--ink:#ececf1;--mute:#9a9aa6;--grid:#26262d;--soft:#1c1c22;
--s1:#4f8cff;--s2:#fb8a3c;--s3:#2ed3e3;--s4:#f5c518;--s5:#e879f9;--good:#22c55e;--warn:#f59e0b;--crit:#f05252;--accent:#5b9bff;--neu:#9ca3af;
--good-bg:#22c55e22;--good-fg:#4ade80;--warn-bg:#f59e0b24;--warn-fg:#fbbf24;--crit-bg:#f0525226;--crit-fg:#fca5a5;
--acc-bg:#5b9bff22;--acc-fg:#93c0ff;--neu-bg:#9ca3af22;--neu-fg:#b4b8c2;
--m-opus:#a78bfa;--m-sonnet:#22b8d8;--m-haiku:#8ed139;--m-other:#6b7280;--shadow:none}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}
button{font:inherit;color:inherit}
main{max-width:1640px;margin:0 auto;padding:20px 24px 80px}
.muted{color:var(--mute)}
.ell{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}
/* top bar */
.topbar{position:sticky;top:0;z-index:20;background:var(--card);border-bottom:1px solid var(--grid)}
.tb{max-width:1640px;margin:0 auto;padding:12px 24px;display:flex;flex-direction:column;gap:8px}
.tb1,.tb2{display:flex;align-items:center;gap:12px;flex-wrap:wrap;min-width:0}
h1{font-size:20px;line-height:1.2;margin:0;font-weight:650;letter-spacing:-.01em}
.tabs{display:flex;gap:2px;background:var(--soft);border:1px solid var(--grid);border-radius:9px;padding:2px;margin-left:auto}
.tab{border:0;background:none;color:var(--mute);padding:4px 12px;border-radius:7px;cursor:pointer;font-weight:500}
.tab[aria-selected=true]{background:var(--card);color:var(--ink);font-weight:600;box-shadow:0 1px 2px #0002}
#age{color:var(--mute);font-size:12.5px}
.health{font-size:14px;color:var(--ink);min-width:0}
.health b{font-weight:650}.health .sep{color:var(--mute);margin:0 6px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{border:1px solid var(--grid);background:var(--card);padding:2px 12px;border-radius:999px;cursor:pointer;font-size:13px}
.chip:hover{background:var(--soft)}
.chip[aria-pressed=true]{background:var(--ink);color:var(--card);border-color:var(--ink);font-weight:600}
.pill{display:inline-flex;align-items:center;gap:4px;padding:1px 9px;border-radius:999px;font-size:12px;font-weight:600;line-height:20px;white-space:nowrap;background:var(--neu-bg);color:var(--neu-fg)}
.p-running,.p-passed,.p-good,.p-info-good{background:var(--good-bg);color:var(--good-fg)}
.p-waiting,.p-acc,.p-info{background:var(--acc-bg);color:var(--acc-fg)}
.p-idle,.p-warning,.p-warn{background:var(--warn-bg);color:var(--warn-fg)}
.p-failed,.p-critical,.p-crit{background:var(--crit-bg);color:var(--crit-fg)}
.p-finished,.p-stopped,.p-unknown,.p-neu{background:var(--neu-bg);color:var(--neu-fg)}
.p-opus{background:color-mix(in srgb,var(--m-opus) 16%,transparent);color:var(--m-opus)}
.p-sonnet{background:color-mix(in srgb,var(--m-sonnet) 16%,transparent);color:var(--m-sonnet)}
.p-haiku{background:color-mix(in srgb,var(--m-haiku) 18%,transparent);color:var(--m-haiku)}
.p-other{background:var(--neu-bg);color:var(--neu-fg)}
a.pill:hover{text-decoration:none;filter:brightness(.95)}
.srvdown{background:var(--crit);color:#fff;padding:10px 16px;border-radius:10px;margin:0 0 16px;font-weight:600}
.demo{font-size:12px}
/* layout */
.layout{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,3fr);gap:20px;align-items:start}
.mainc{display:flex;flex-direction:column;gap:20px;min-width:0}
.rail{position:sticky;top:var(--tb,96px);display:flex;flex-direction:column;gap:20px;min-width:0;max-height:calc(100vh - var(--tb,96px) - 12px);overflow:auto;padding:1px 2px 2px 1px;scrollbar-width:thin}
.live{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px;align-items:start}
@media (max-width:1199px){.live{grid-template-columns:minmax(0,1fr)}}
@media (max-width:999px){.layout{grid-template-columns:minmax(0,1fr)}.rail{position:static;max-height:none;overflow:visible}main{padding:16px 14px 80px}.tb{padding:10px 14px}}
/* cards */
.card{background:var(--card);border:1px solid var(--grid);border-radius:12px;padding:18px 20px;box-shadow:var(--shadow);min-width:0}
.card>h2,.card>.hd{font-size:13px;font-weight:600;margin:0 0 12px;display:flex;align-items:center;gap:8px;color:var(--mute)}
.card>h2 .n,.hd .n{background:var(--soft);border:1px solid var(--grid);color:var(--mute);border-radius:999px;padding:0 8px;font-size:12px;line-height:18px;font-weight:600}
.hd .r{margin-left:auto;font-weight:400;font-size:12px}
.needs{border-left:4px solid var(--accent);padding:20px 22px}
.needs>h2{font-size:15px;color:var(--ink);font-weight:650}
.nrow{display:flex;align-items:flex-start;gap:12px;padding:10px 0;border-top:1px solid var(--grid)}
.nrow:first-of-type{border-top:0;padding-top:2px}
.nico{flex:none;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font-size:12px;font-weight:700;margin-top:1px}
.nrow .tx{flex:1;min-width:0;font-size:14.5px;font-weight:550;overflow-wrap:anywhere}
.nrow .tx small{display:block;font-weight:400;color:var(--mute);font-size:12px}
.nrow .acts{display:flex;gap:6px;flex:none;flex-wrap:wrap;justify-content:flex-end}
.btn{display:inline-flex;align-items:center;border:1px solid var(--grid);background:var(--card);border-radius:8px;padding:2px 10px;font-size:12.5px;font-weight:550;cursor:pointer;color:var(--ink);white-space:nowrap;line-height:22px}
.btn:hover{background:var(--soft);text-decoration:none}
.calm{display:flex;align-items:center;gap:10px;color:var(--good-fg);font-weight:600;font-size:15px;padding:4px 0}
.calm .nico{background:var(--good-bg)}
details{margin:0}summary{cursor:pointer;font-size:12.5px;font-weight:600;color:var(--mute);padding:6px 0;list-style:none;display:flex;align-items:center;gap:6px}
summary::-webkit-details-marker{display:none}summary:before{content:"\25B8";font-size:11px;transition:transform .12s}
details[open]>summary:before{transform:rotate(90deg)}summary:hover{color:var(--ink)}
/* waves board */
.board{display:grid;gap:10px;overflow-x:auto;padding-bottom:2px}
.bcol{background:var(--soft);border-radius:10px;padding:8px;min-width:0;display:flex;flex-direction:column;gap:8px}
.bcol h3{margin:2px 4px 0;font-size:12px;font-weight:600;color:var(--mute);display:flex;justify-content:space-between}
.bcard{background:var(--card);border:1px solid var(--grid);border-radius:8px;padding:8px 10px;min-width:0}
.bcard b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-weight:600;font-size:13px;line-height:1.35}
.bcard .cap{font-size:11.5px;color:var(--mute);margin-top:3px}
.bcard .wv{color:var(--acc-fg);font-weight:600}
.bnone{color:var(--mute);font-size:12px;padding:2px 4px}
/* agents + jobs */
.arow{display:grid;grid-template-columns:72px minmax(0,1fr) auto;gap:0 10px;padding:8px 0;border-top:1px solid var(--grid);align-items:center}
.arow:first-of-type{border-top:0;padding-top:0}
.arow.idle{background:var(--warn-bg);margin:0 -10px;padding-left:10px;padding-right:10px;border-radius:8px;border-top-color:transparent}
.arow .d{grid-column:2;font-weight:650;font-size:13.5px}
.arow .nd{grid-column:2;color:var(--mute)}
.arow .meta{grid-column:3;grid-row:1;display:flex;gap:8px;align-items:center;justify-content:flex-end;color:var(--mute);font-size:12px}
.arow .st{grid-row:1/span 2;align-self:start}
.fin .arow{padding:6px 0;grid-template-columns:72px minmax(0,1fr) auto}
.fin .arow .d{font-weight:550;font-size:13px}
.jobc{border:1px solid var(--grid);border-radius:10px;padding:12px 14px;margin-bottom:10px;background:var(--soft)}
.jobc .t{display:flex;align-items:center;gap:8px;min-width:0}
.jobname{background:none;border:0;padding:0;cursor:pointer;color:var(--accent);font-weight:600;text-align:left;font-family:ui-monospace,Menlo,monospace;font-size:12.5px;min-width:0}
.jobname:hover{text-decoration:underline}
.stepper{display:flex;gap:4px;margin:10px 0 6px}
.stepper span{flex:1;text-align:center;font-size:11px;font-weight:600;padding:4px 2px;border-radius:6px;background:var(--card);border:1px solid var(--grid);color:var(--mute);min-width:0;overflow:hidden;text-overflow:ellipsis}
.stepper span.done{background:var(--good-bg);color:var(--good-fg);border-color:transparent}
.stepper span.cur{background:var(--accent);color:#fff;border-color:var(--accent)}
.jrow{display:grid;grid-template-columns:64px minmax(0,1fr) auto;gap:10px;align-items:center;padding:6px 0;border-top:1px solid var(--grid)}
.jrow:first-of-type{border-top:0}
.jrow .sm{grid-column:2;color:var(--mute);font-size:12px}
/* PRs */
.grp{border-top:1px solid var(--grid);padding:4px 0}
.grp:first-of-type{border-top:0}
.grp>summary{font-size:13px;color:var(--ink);padding:8px 0}
.grp .n{border-radius:999px;padding:0 8px;font-size:12px;line-height:18px;font-weight:650}
.prr{display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:8px;align-items:center;padding:4px 0 4px 16px;font-size:13.5px}
.prr a.num{font-weight:600}
/* reviews */
.tiles2{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
.rt{border:1px solid var(--grid);border-radius:10px;padding:10px 12px;background:var(--soft);display:flex;flex-direction:column;gap:6px;min-width:0}
.rt b{font-size:13px}
.rt .chips{gap:4px}.rt .chip{cursor:default;font-size:11.5px;padding:0 8px;background:var(--card)}
.rt .btn{align-self:flex-start;margin-top:auto}
/* rail */
.tk{padding:8px 0;border-top:1px solid var(--grid)}.tk:first-of-type{border-top:0;padding-top:0}
.tk .tt{font-weight:600;font-size:13px;display:block}
.tk .ts{display:flex;gap:8px;align-items:center;color:var(--mute);font-size:12px;margin-top:2px}
.bar{flex:1;height:6px;background:var(--grid);border-radius:3px;overflow:hidden;min-width:40px}
.bar>span{display:block;height:100%;background:var(--good);border-radius:3px}
.stack{display:flex;height:10px;border-radius:5px;overflow:hidden;margin:0 0 8px;background:var(--grid)}
.stack span{display:block;height:100%}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;margin:4px 0;color:var(--mute)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}
.cr{display:flex;justify-content:space-between;gap:8px;font-size:12.5px;padding:2px 0}
.tl{margin:0;padding:0;list-style:none}.tl li{display:grid;grid-template-columns:44px minmax(0,1fr);gap:8px;padding:5px 0;font-size:12.5px;border-top:1px solid var(--grid)}
.tl li:first-child{border-top:0}.tl time{color:var(--mute)}.tl span{overflow-wrap:anywhere}
.rm{padding:8px 0;font-size:12.5px;border-top:1px solid var(--grid)}
.rm .r1{display:flex;align-items:center;gap:8px;min-width:0}.rm .r1 b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rm .r1 .spark{margin-left:auto}.rm .vals{display:block;color:var(--mute);margin-top:1px}
.rtop+.rm{border-top:0;padding-top:0}
.spark{width:84px;height:26px;flex:none}.spark path{fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.down{color:var(--crit);font-weight:600}
/* log slide-over */
.logp{position:fixed;top:0;right:0;bottom:0;width:min(600px,100vw);background:var(--card);border-left:1px solid var(--grid);z-index:40;display:flex;flex-direction:column;box-shadow:-8px 0 32px #0003}
.logp[hidden]{display:none}
.logp header{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:14px 18px;border-bottom:1px solid var(--grid)}
.logp header b{font-size:14px;min-width:0}
.logp pre{margin:0;padding:14px 18px;overflow:auto;flex:1;font:12px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
.close{border:1px solid var(--grid);background:var(--card);border-radius:8px;padding:3px 12px;cursor:pointer;font-weight:550}
.close:hover{background:var(--soft)}
/* resources tab */
.rh{margin:0 0 16px}
.rh1{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.rh1 h2{font-size:20px;line-height:1.3;margin:0;font-weight:650;letter-spacing:-.01em}
.rh1 .chips{margin-left:auto}
.sum{margin:4px 0 0;font-size:14.5px;color:var(--ink);max-width:80ch}
.sum .muted{font-size:13px}
.machines{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;align-items:stretch}
.mc{--mc:var(--accent);display:flex;flex-direction:column;gap:14px}
.mc .mt{display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-width:0}
.mc .mt h3{margin:0;font-size:16px;font-weight:650;display:flex;align-items:center;gap:8px}
.mc .mt .mm{color:var(--mute);font-size:12.5px;min-width:0}
.mc .mt .pill:first-of-type{margin-left:auto}
.mc .mt .mm+.pill{margin-left:auto}
.alertbox{display:flex;gap:10px;align-items:flex-start;background:var(--crit-bg);color:var(--crit-fg);border-radius:10px;padding:10px 12px;font-weight:600;font-size:13.5px}
.mc .nums{display:flex;flex-direction:column;gap:14px}
.mc.stale .nums{opacity:.5;filter:grayscale(1)}
.tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.tile{border:1px solid var(--grid);background:var(--soft);border-radius:10px;padding:10px 12px;min-width:0}
.tile.warn{background:var(--warn-bg);border-color:transparent}
.tile.crit{background:var(--crit-bg);border-color:transparent}
.tile .l{color:var(--mute);font-size:12px;font-weight:550}
.tile .v{font-size:19px;font-weight:650;line-height:1.3;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile .v small{font-size:12.5px;font-weight:500;color:var(--mute)}
.tile .s{color:var(--mute);font-size:12px;margin-top:2px;min-height:18px}
.tile.warn .s{color:var(--warn-fg);font-weight:600}.tile.crit .s{color:var(--crit-fg);font-weight:600}
.mbar{height:6px;background:var(--grid);border-radius:3px;overflow:hidden;margin-top:6px}
.mbar.thin{height:4px;margin-top:4px}
.mbar>span{display:block;height:100%;background:var(--mc);border-radius:3px}
.mr .mbar>span{background:var(--neu);opacity:.75}.mr .mbar.warn>span{background:var(--warn);opacity:1}.mr .mbar.crit>span{background:var(--crit);opacity:1}
.mbar.warn>span{background:var(--warn)}.mbar.crit>span{background:var(--crit)}
.fleet{grid-template-columns:repeat(5,minmax(0,1fr));margin:14px 0 4px}
.fleet .tile{background:var(--card);box-shadow:var(--shadow)}.fleet .tile.warn{background:var(--warn-bg)}.fleet .tile.crit{background:var(--crit-bg)}
.fcap{color:var(--mute);font-size:12px;margin:6px 0 0}
.mrows{display:flex;flex-direction:column;gap:12px}
.mr{display:grid;grid-template-columns:44px minmax(0,1fr) minmax(150px,auto);align-items:center;gap:14px}
.mr .ml{color:var(--mute);font-size:12.5px;font-weight:600}
.mr .mbar{margin:0;height:8px;border-radius:4px}
.mr .mv{font-weight:650;font-size:14px;text-align:right;white-space:nowrap;line-height:1.25}
.mr .mv small{display:block;font-weight:500;color:var(--mute);font-size:11.5px}
.mr .mv small.w{color:var(--warn-fg);font-weight:600}
.mfoot{display:flex;flex-wrap:wrap;gap:6px;border-top:1px solid var(--grid);padding-top:12px}
.mfoot .pill{font-weight:550}
.warnt{color:var(--warn-fg);font-weight:600}
.rtop{margin:0 0 8px;font-size:12.5px;color:var(--mute)}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-top:20px}
.chart h3{font-size:15px;margin:0;font-weight:650}.chart .cap{color:var(--mute);font-size:12px;margin:0 0 4px}
.chart .top{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap}
.chart .legend{margin:2px 0 0}
svg.cs{height:220px;margin-top:6px}
table{border-collapse:collapse;width:100%;font-size:13px}th{color:var(--mute);font-weight:600;text-align:left;font-size:12px}
td,th{padding:5px 8px 5px 0;border-bottom:1px solid var(--grid)}tr:last-child td{border-bottom:0}
#v-res details{margin-top:16px}
#v-res details>.card{margin-top:6px}
.tb2:empty{display:none}
svg{width:100%;height:auto;display:block;overflow:visible}
.gl{stroke:var(--grid);stroke-width:1}.ax{fill:var(--mute);font-size:11px}
.ln{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}.lab{fill:var(--ink);font-size:12px;font-weight:650}
.tip{position:fixed;z-index:50;pointer-events:none;background:var(--card);border:1px solid var(--grid);border-radius:8px;padding:6px 10px;font-size:12px;display:none;box-shadow:0 4px 14px #0003;line-height:1.6}
.tip b{display:block;color:var(--mute);font-weight:600}
.spark{overflow:visible}
@media (max-width:1199px){.charts{grid-template-columns:minmax(0,1fr)}}
@media (max-width:999px){.machines{grid-template-columns:minmax(0,1fr)}}
@media (max-width:1100px){.fleet{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:620px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body>
<div class="topbar"><div class="tb">
<div class="tb1"><h1 id="ttl">Command centre</h1><div class="chips" id="switch" role="group" aria-label="Project"></div><span id="demo"></span>
<div class="tabs" role="tablist" aria-label="Views">
<button class="tab" role="tab" id="tab-cc" aria-selected="true" aria-controls="v-cc">Command centre</button>
<button class="tab" role="tab" id="tab-res" aria-selected="false" aria-controls="v-res">Resources</button></div>
<span id="age" role="status" aria-live="polite">Loading...</span></div>
<div class="tb2" id="tb2"></div>
</div></div>
<main>
<div id="stopped" class="srvdown" role="alert" hidden>Server stopped: the command centre cannot be reached. Showing the last data.</div>
<section id="v-cc" role="tabpanel" aria-labelledby="tab-cc"><p class="muted">Loading...</p></section>
<section id="v-res" role="tabpanel" aria-labelledby="tab-res" hidden>
<div class="rh"><div class="rh1"><h2>Machine resources</h2><div class="chips" id="rpills"></div></div>
<div class="tiles fleet" id="fleet"></div>
<p class="fcap">Free RAM is shown per worker and in total, but it is not pooled: one job can use only the RAM of the machine it runs on.</p></div>
<div class="machines" id="machines"></div>
<div class="charts">
 <section class="card chart"><div class="top"><div><h3>CPU, % of all cores</h3><p class="cap">Last 6 minutes</p></div><div class="legend" id="lg-cpu"></div></div><svg class="cs" id="cpu" role="img" aria-label="CPU use, last 6 minutes, every machine"></svg></section>
 <section class="card chart"><div class="top"><div><h3>RAM in use, % of installed RAM</h3><p class="cap">Last 6 minutes</p></div><div class="legend" id="lg-ram"></div></div><svg class="cs" id="ram" role="img" aria-label="RAM use, last 6 minutes, every machine"></svg></section>
</div>
<details><summary>Table view (latest sample)</summary><div class="card" id="tbl"></div></details>
</section>
</main>
<aside class="logp" id="logp" hidden aria-label="Job log"><header><b class="ell" id="logt"></b><button class="close" id="logx">Close (Esc)</button></header><pre id="logb"></pre></aside>
<div class="tip" id="tip"></div>
<script>
const PAL=['var(--s1)','var(--s2)','var(--s3)','var(--s4)','var(--s5)'];
let MS=[];
function mlist(){const m=S.machines,H=m.history||{},hw=H.workers||{};
 const ws=(m.workers&&m.workers.length)?m.workers:(m.worker?[Object.assign({name:'worker'},m.worker)]:[]);
 const out=[{name:'Mac',d:m.local,hist:H.local||[],local:1}];
 ws.forEach(w=>{const n=w.name||'worker';out.push({name:n,d:w,hist:hw[n]||(out.length===1?H.worker:null)||[]})});
 out.forEach((x,i)=>x.color=PAL[i]||'var(--neu)');return out}
function shortName(n){n=String(n);return n.length>10?n.slice(0,9)+'…':n}
const FAM={opus:'var(--m-opus)',sonnet:'var(--m-sonnet)',haiku:'var(--m-haiku)',other:'var(--m-other)'};
let S=null, lastKey='', projId=null, logOpen=null, stopped=false, view='cc', hdrKey='';
try{projId=localStorage.getItem('cc.project')}catch(e){}
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function url(u){return /^(https?|vscode):\/\//i.test(String(u||''))?esc(u):''}
function ts(s){const t=Date.parse(s);return isNaN(t)?null:t}
function dur(s){s=Math.max(0,Math.round(+s||0));if(s<60)return s+'s';if(s<3600)return Math.floor(s/60)+' min';
 const h=Math.floor(s/3600),m=Math.floor(s%3600/60);return h+' h'+(m?' '+m+' min':'')}
function hm(iso){const t=ts(iso);return t==null?'':new Date(t).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',hour12:false})}
function cost(n){n=+n||0;return n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?Math.round(n/1e3)+'k':String(Math.round(n))}
function plural(n,w,pw){return n+' '+(n===1?w:(pw||w+'s'))}
const LV={critical:['■','Critical'],warning:['▲','Warning'],info:['●','Info']};
function pill(cls,txt,title){return `<span class="pill p-${esc(cls)}"${title?` title="${esc(title)}"`:''}>${esc(txt)}</span>`}
function blk(title,b,body,extra){if(b&&b.status==='not_configured')return '';
 return `<section class="card" aria-label="${esc(title)}"><h2>${esc(title)}${extra||''}</h2>${b&&b.status==='unavailable'?'<p class="muted">unavailable</p>':b&&b.status==='loading'?'<p class="muted">loading… (first read can take a few minutes)</p>':body()}</section>`}
function det(k,sum,body,open){return `<details data-k="${esc(k)}"${open?' data-def="1" open':''}><summary>${sum}</summary>${body}</details>`}
function pickPr(p){const it=(p.prs&&p.prs.items)||[];return it}
/* ---- derived ---- */
function openPrs(p){return pickPr(p).filter(r=>r.state==='OPEN')}
function conflicts(p){return openPrs(p).filter(r=>r.mergeable==='CONFLICTING')}
function reviewFor(p,n){const r=pickPr(p).find(x=>x.number===n);if(r&&r.review&&url(r.review.link))return url(r.review.link);
 const v=((p.reviews&&p.reviews.items)||[]).find(x=>x.pr===n&&url(x.link));return v?url(v.link):''}
function needRows(p){const rows=[],prs=pickPr(p);
 const nb=p.needs_you;if(nb&&nb.status==='ok')(nb.items||[]).forEach(t=>rows.push({kind:'need',text:t}));
 const rank={critical:0,warning:1,info:2};
 const al=[...(p.alerts||[]).map(a=>({a,src:p.name})),...(S.alerts||[]).map(a=>({a,src:'Machine'}))].sort((x,y)=>(rank[x.a.level]??3)-(rank[y.a.level]??3));
 al.forEach(x=>rows.push({kind:'alert',level:x.a.level,text:x.a.text}));
 rows.forEach(r=>{const m=[...String(r.text).matchAll(/#(\d+)/g)].map(x=>+x[1]).find(n=>prs.some(q=>q.number===n&&url(q.url)));
  if(m!=null){const q=prs.find(z=>z.number===m);r.pr={n:m,url:url(q.url),review:reviewFor(p,m)}}});
 return rows}
function needRow(r){const lv=LV[r.level]||LV.info;
 const ico=r.kind==='need'?'<span class="nico p-acc" aria-hidden="true">!</span>':`<span class="nico p-${esc(r.level)}" aria-hidden="true">${lv[0]}</span>`;
 const lab=r.kind==='alert'?`<small>${lv[1]}</small>`:'';
 const acts=r.pr?`<div class="acts"><a class="btn" href="${r.pr.url}" target="_blank" rel="noopener">Open PR #${esc(r.pr.n)}</a>${r.pr.review?`<a class="btn" href="${r.pr.review}">Open review</a>`:''}</div>`:'';
 return `<div class="nrow"><div class="tx">${r.kind==='alert'?`<span class="muted" style="font-size:12px;font-weight:600">${lv[1]}</span> `:''}${esc(r.text)}</div>${acts}`.replace(/^(<div class="nrow">)/,`$1${ico}`)+'</div>'}
function needsCard(p){const rows=needRows(p),b=p.needs_you;
 if(b&&b.status==='unavailable'&&!rows.length)return `<section class="card needs" aria-label="Needs you"><h2>Needs you</h2><p class="muted">unavailable</p></section>`;
 const n=rows.length;
 const body=n?rows.slice(0,6).map(needRow).join('')+(n>6?det('needmore:'+p.id,'Show '+(n-6)+' more',rows.slice(6).map(needRow).join('')):''):`<div class="calm"><span class="nico" aria-hidden="true">✓</span>Nothing needs you right now ✓</div>`;
 return `<section class="card needs" aria-label="Needs you"><h2>Needs you${n?` <span class="n">${n}</span>`:''}</h2>${body}</section>`}
/* ---- waves board ---- */
const COLS=['Spec','Building','Consolidating','Checking','Review','Ready','Merged'];
function colOf(ph){const s=String(ph||'').toLowerCase();
 if(/merged/.test(s))return 'Merged';if(/ready/.test(s))return 'Ready';if(/review/.test(s))return 'Review';
 if(/check|verify|fidelity|test/.test(s))return 'Checking';if(/consolid/.test(s))return 'Consolidating';
 if(/build|data layer|screen|implement|code|wip/.test(s))return 'Building';if(/spec|plan|intake|design|draft/.test(s))return 'Spec';return 'Other'}
function wavesBoard(p){const ws=(p.now&&p.now.waves)||[];const by={};let any=false;
 ws.forEach(w=>(w.packages||[]).forEach(k=>{any=true;const c=colOf(k.phase);(by[c]=by[c]||[]).push({w:w.name,k})}));
 if(!any)return `<section class="card" aria-label="Waves"><h2>Waves</h2><p class="muted">No waves listed</p></section>`;
 const used=COLS.map((c,i)=>by[c]?i:-1).filter(i=>i>=0),lo=Math.min(...used),hi=Math.max(...used);
 let cols=used.length?COLS.slice(lo,hi+1):[];if(by.Other)cols.push('Other');
 const card=(x)=>{const k=x.k;return `<div class="bcard"><b title="${esc(k.name)}">${esc(k.name)}</b><div class="cap"><span class="wv">${esc(x.w)}</span>${k.ticket?' · <span style="white-space:nowrap">'+esc(k.ticket)+'</span>':''}</div>${String(k.phase||'').toLowerCase()!==c0.toLowerCase()?`<div class="cap">${esc(k.phase)}</div>`:''}</div>`};
 let c0='';
 const html=cols.map(c=>{c0=c;const l=by[c]||[];return `<div class="bcol"><h3><span>${esc(c)}</span><span>${l.length||''}</span></h3>${l.length?l.map(card).join(''):'<div class="bnone">—</div>'}</div>`}).join('');
 const upd=p.now&&p.now.waves_updated?`<span class="r muted">Updated ${esc(hm(p.now.waves_updated))}</span>`:'';
 return `<section class="card" aria-label="Waves"><div class="hd">Waves${upd}</div><div class="board" style="grid-template-columns:repeat(${cols.length},minmax(112px,1fr))">${html}</div></section>`}
/* ---- agents ---- */
const ORD={running:0,waiting:1,idle:2,stopped:3,finished:4};
function aRow(a,fin){const m=esc(a.model_family||a.model||'other');
 return `<div class="arow ${esc(a.state)}"><span class="st">${pill(a.state,a.state,a.state==='stopped'?'Stopped when Claude Code restarted; it will not continue by itself':'')}</span><div class="d ell" title="${esc(a.description)}">${esc(a.description)}${a.kind==='lead'?' <span class="muted" style="font-weight:400">(lead)</span>':''}</div>
 <div class="meta"><span class="pill p-${m}" title="${esc(a.model)}">${esc(a.model||'?')}</span><span>${dur(a.runtime_s)}</span></div>
 ${fin?'':`<div class="nd mono ell" title="${esc(a.now_doing||'')}">${esc(a.now_doing||'–')}</div>`}</div>`}
function agentsCard(p){return blk('Agents',p.agents,()=>{const it=(p.agents.items||[]).slice().sort((a,b)=>(ORD[a.state]-ORD[b.state])||((b.runtime_s||0)-(a.runtime_s||0)));
 const act=it.filter(a=>a.state!=='finished'),fin=it.filter(a=>a.state==='finished');
 return (act.length?act.map(a=>aRow(a)).join(''):'<p class="muted">No active agents</p>')+(fin.length?`<div class="fin">${det('fin:'+p.id,'Finished today ('+fin.length+')',fin.slice(0,50).map(a=>aRow(a,true)).join(''))}</div>`:'')},
 ` <span class="n">${((p.agents.items||[]).filter(a=>a.state!=='finished')).length}</span>`)}
/* ---- jobs ---- */
const STG=['FORMAT','CHECK','TEST','FULL','FIDELITY'];
function stages(items){const seen=[];items.forEach(j=>{if(j.stage&&!seen.includes(j.stage))seen.push(j.stage)});
 const ix=s=>{const i=STG.indexOf(s);return i<0?99:i};return seen.sort((a,b)=>ix(a)-ix(b))}
function jobBtn(p,j){return `<button class="jobname ell" data-proj="${esc(p.id)}" data-job="${esc(j.name)}" data-fk="job:${esc(p.id)}:${esc(j.name)}" title="${esc(j.name)}" aria-label="Show log of ${esc(j.name)}">${esc(j.name)}</button>${j.machine?` <span class="chip" title="Runs on ${esc(j.machine)}">${esc(j.machine)}</span>`:''}`}
function jobsCard(p){return blk('Worker jobs',p.jobs,()=>{const it=p.jobs.items||[];if(!it.length)return '<p class="muted">No jobs</p>';
 const sg=stages(it),run=it.filter(j=>j.result==='running'),fin=it.filter(j=>j.result!=='running');
 const runH=run.map(j=>{const st=sg.slice();if(j.stage&&!st.includes(j.stage))st.push(j.stage);const ci=st.indexOf(j.stage);
  return `<div class="jobc"><div class="t">${pill('running','running')}${jobBtn(p,j)}<span class="muted" style="margin-left:auto;white-space:nowrap">${dur(j.runtime_s)}</span></div>
  ${st.length?`<div class="stepper" aria-label="Stage">${st.map((s,i)=>`<span class="${i<ci?'done':i===ci?'cur':''}" title="${esc(s)}">${i<ci?'✓ ':''}${esc(s)}</span>`).join('')}</div>`:''}
  <div class="muted ell" title="${esc(j.summary)}">${esc(j.summary)}</div></div>`}).join('');
 const row=j=>`<div class="jrow"><span>${pill(j.result,j.result)}</span><div style="min-width:0">${jobBtn(p,j)}<div class="sm ell" title="${esc(j.summary)}">${esc(j.summary)}</div></div><span class="muted">${dur(j.runtime_s)}</span></div>`;
 return runH+(fin.length?fin.slice(0,5).map(row).join('')+(fin.length>5?det('jobmore:'+p.id,'Show '+(fin.length-5)+' more',fin.slice(5).map(row).join('')):''):'')},
 ` <span class="n">${((p.jobs.items||[]).filter(j=>j.result==='running')).length} running</span>`)}
/* ---- PRs ---- */
function prRow(r,tag){const rv=r.review&&url(r.review.link)?`<a class="pill p-good" href="${url(r.review.link)}">Review ready</a>`:'';
 return `<div class="prr"><a class="num" href="${url(r.url)}" target="_blank" rel="noopener">#${esc(r.number)}</a><span class="ell" title="${esc(r.title)}">${esc(r.title)}</span><span>${tag||''}${rv}</span></div>`}
function prsCard(p){return blk('Pull requests',p.prs,()=>{const it=pickPr(p),op=openPrs(p);
 const cf=op.filter(r=>r.mergeable==='CONFLICTING'),ok=op.filter(r=>r.mergeable!=='CONFLICTING');
 const ready=ok.filter(r=>r.column==='ready'),draft=ok.filter(r=>r.column==='draft'||(r.draft&&r.column!=='ready')),mg=it.filter(r=>r.column==='merged_today');
 const bd=p.prs.building||[];
 const g=(k,t,list,cls,body,open)=>`<div class="grp">${det('pr:'+k+':'+p.id,`${esc(t)} <span class="n p-${cls}">${list}</span>`,body,open)}</div>`;
 let h='';
 h+=g('ready','Ready for review',ready.length,'good',ready.length?ready.map(r=>prRow(r)).join(''):'<p class="muted" style="margin:0 0 6px 16px">None</p>',true);
 if(cf.length)h+=g('cf','Conflicts',cf.length,'crit',cf.map(r=>prRow(r,pill('failed','▲ conflicts'))).join(''),true);
 h+=g('draft','Draft',draft.length,'neu',draft.length?draft.map(r=>prRow(r)).join(''):'<p class="muted" style="margin:0 0 6px 16px">None</p>',draft.length>0&&draft.length<=5);
 h+=g('merged','Merged today',mg.length,'neu',mg.map(r=>prRow(r)).join('')||'<p class="muted" style="margin:0 0 6px 16px">None</p>',false);
 const brow=x=>`<div class="prr" style="grid-template-columns:minmax(0,1fr) auto"><span class="ell mono" title="${esc(x.branch)}">${esc(x.branch)}</span><span class="muted mono">${esc(x.worktree)}</span></div>`;
 h+=`<div class="grp">${det('pr:bld:'+p.id,`Building <span class="n p-neu">${bd.length===1?'1 branch':bd.length+' branches'}</span>`,bd.slice(0,6).map(brow).join('')+(bd.length>6?det('pr:bldmore:'+p.id,'+'+(bd.length-6)+' more',bd.slice(6).map(brow).join('')):'')||'<p class="muted" style="margin:0 0 6px 16px">None</p>',false)}</div>`;
 return h})}
/* ---- reviews ---- */
function reviewsCard(p){return blk('Reviews',p.reviews,()=>{const it=p.reviews.items||[];if(!it.length)return '<p class="muted">No review folders</p>';
 const t=r=>`<div class="rt"><b class="ell" title="${esc(r.name)}">${esc(r.name)}</b><span class="muted" style="font-size:12px">${dur(r.age_s)} ago · ${esc(r.pictures)} pictures${r.pr?' · PR #'+esc(r.pr):''}</span>${(r.subfolders||[]).length?`<div class="chips">${r.subfolders.map(s=>`<span class="chip">${esc(s)}</span>`).join('')}</div>`:''}${url(r.link)?`<a class="btn" href="${url(r.link)}">Open in VS Code</a>`:''}</div>`;
 return `<div class="tiles2">${it.slice(0,6).map(t).join('')}</div>`+(it.length>6?det('revmore:'+p.id,'+'+(it.length-6)+' more',`<div class="tiles2" style="margin-top:6px">${it.slice(6).map(t).join('')}</div>`):'')})}
/* ---- rail ---- */
function ticketsCard(p){return blk('Tickets',p.tickets,()=>{const all=p.tickets.items||[];if(!all.length)return '<p class="muted">No tickets</p>';
 const act=all.filter(t=>t.status==='active');
 const row=t=>{const has=t.ac_total!=null&&t.ac_done!=null,pc=has&&t.ac_total?Math.round(100*t.ac_done/t.ac_total):0;
  return `<div class="tk"><span class="tt ell" title="${esc(t.title)}">${esc(t.title)}</span><div class="ts"><span class="mono">${esc(t.id)}</span>${pill('neu',t.phase||'?')}${t.verify_result&&t.verify_result!=='none'?pill(/pass|ok/.test(t.verify_result)?'good':'warn',t.verify_result):''}${has?`<span class="bar" role="img" aria-label="${esc(t.ac_done)} of ${esc(t.ac_total)} criteria"><span style="width:${pc}%"></span></span><span>${esc(t.ac_done)}/${esc(t.ac_total)}</span>`:''}</div></div>`};
 return (act.length?act.slice(0,6).map(row).join('')+(act.length>6?'<div class="muted" style="font-size:12px;padding-top:4px">+'+(act.length-6)+' more active</div>':''):'<p class="muted">No active tickets</p>')+det('tall:'+p.id,'All tickets ('+all.length+')',all.map(row).join(''))},` <span class="n">${(p.tickets.items||[]).filter(t=>t.status==='active').length} active</span>`)}
function costCard(p){return blk('Cost today',p.agents,()=>{const sh=p.agents.model_share_today||{},ks=['opus','sonnet','haiku','other'];
 const bar=ks.filter(k=>sh[k]>0).map(k=>`<span style="width:${(sh[k]*100).toFixed(1)}%;background:${FAM[k]}" title="${k} ${Math.round(sh[k]*100)}%"></span>`).join('');
 const lg=ks.filter(k=>sh[k]>0).map(k=>`<span><span class="dot" style="background:${FAM[k]}"></span>${k} ${Math.round(sh[k]*100)}%</span>`).join('');
 const top=(p.agents.top_cost||[]).slice(0,3).map(a=>`<div class="cr"><span class="ell" title="${esc(a.description)}">${esc(a.description)}</span><span class="muted">${cost(a.relative_cost)}</span></div>`).join('');
 return `<div class="stack" role="img" aria-label="Cost share by model">${bar}</div><div class="legend">${lg}</div>${top}`})}
function timelineCard(p){const it=(S.timeline||[]).filter(e=>e.project===p.id||!e.project);
 const li=e=>`<li><time>${esc(hm(e.t))}</time><span>${esc(e.text)}</span></li>`;
 return `<section class="card" aria-label="Timeline"><h2>Timeline <span class="muted" style="font-weight:400">last 2 h</span></h2>${it.length?`<ul class="tl">${it.slice(0,15).map(li).join('')}</ul>${it.length>15?det('tlmore:'+p.id,'Show '+(it.length-15)+' more',`<ul class="tl">${it.slice(15).map(li).join('')}</ul>`):''}`:'<p class="muted">Nothing in the last 2 hours</p>'}</section>`}
function spark(h,fs,c){if(!h||h.length<2)return '';const t0=h[0].t,t1=h[h.length-1].t||1;
 const path=(f,cl,dash)=>{let d='';h.forEach((p,i)=>{d+=(i?'L':'M')+(84*(p.t-t0)/(t1-t0||1)).toFixed(1)+' '+(24-24*Math.min(100,p[f]||0)/100+1).toFixed(1)});return `<path d="${d}" stroke="${cl}"${dash?' stroke-dasharray="3 3" opacity=".7"':''}/>`};
 return `<svg class="spark" viewBox="0 0 84 26" role="img" aria-label="CPU${fs[1]?' (solid) and RAM (dashed)':''} over 6 minutes">${path(fs[0],c)}${fs[1]?path(fs[1],'var(--mute)',1):''}</svg>`}
function railRes(){const ms=mlist(),f=S.machines.fleet;
 const top=f?`<p class="rtop">${f.online}/${f.total} workers up · ${gb(f.ram_free_mb)} GB RAM free · ${esc(f.disk_free_gb)} GB disk free${f.jobs!=null?' · '+plural(f.jobs,'job')+' running':''}</p>`:'';
 const one=m=>{const x=m.d;
  if(!x||x.status!=='ok')return `<div class="rm"><div class="r1"><b title="${esc(m.name)}">${esc(m.name)}</b><span class="down">■ not answering</span></div></div>`;
  const dp=num(x.disk_free_pct),h=x.health||{},b=x.battery,bad=issues(m).filter(z=>z[0]!=='neu').sort((a,c)=>RANK[c[0]]-RANK[a[0]]);
  const vals=`CPU ${Math.round(x.cpu_pct)}% · RAM ${Math.round(x.ram_used_pct)}%${m.local?' · swap '+Math.round(x.swap_used_pct)+'%':''}${dp!=null?' · disk '+dp+'% free':''}${!m.local&&num(h.jobs)!=null?' · '+plural(h.jobs,'job'):''}${b&&!b.on_charger?' · on battery '+Math.round(b.percent)+'%':''}`;
  const flag=bad.length?`<span class="${bad[0][0]==='crit'?'down':'warnt'}">${bad[0][0]==='crit'?'■':'▲'} ${esc(bad[0][1])}</span>`:'';
  return `<div class="rm"><div class="r1"><span class="dot" style="background:${m.color}"></span><b title="${esc(m.name)}">${esc(m.name)}</b>${flag}${spark(m.hist,['cpu_pct'],m.color)}</div><span class="vals">${vals}</span></div>`};
 return `<section class="card" aria-label="Resources"><h2>Resources <a class="r" style="margin-left:auto;font-weight:500" href="#resources">Details</a></h2>${top}${ms.map(one).join('')}</section>`}
/* ---- header ---- */
function healthLine(p){const c=(p.now&&p.now.counts)||{},nr=needRows(p).length,cf=conflicts(p).length;
 const parts=[];if(nr)parts.push([plural(nr,'thing')+' need'+(nr===1?'s':'')+' you',1]);
 if(c.agents_running)parts.push([plural(c.agents_running,'agent')+' working']);if(c.agents_waiting)parts.push([plural(c.agents_waiting,'agent')+' waiting']);
 if(c.jobs_running)parts.push([plural(c.jobs_running,'job')+' running']);if(c.prs_ready)parts.push([plural(c.prs_ready,'PR')+' ready for review']);
 if(cf)parts.push([plural(cf,'PR')+' with conflicts']);
 if(!parts.length)return '<span class="muted">All quiet</span>';
 return parts.map(x=>x[1]?`<b>${esc(x[0])}</b>`:esc(x[0])).join('<span class="sep">·</span>')}
function shortAlert(a){const t=String(a.text||''),id=String(a.id||''),sw=t.match(/swap is (\d+)%/i),bt=t.match(/(\d+)%/);
 if(/swap/i.test(id+t)&&sw)return 'Mac swap '+sw[1]+'%';
 if(/-battery$/.test(id)&&bt)return id.slice(0,-8)+' battery '+bt[1]+'%';
 if(/-not-charging$/.test(id))return id.slice(0,-13)+' not charging';
 if(/-disk$/.test(id)&&bt)return id.slice(0,-5)+' disk '+bt[1]+'% free';
 if(/-unreachable$/.test(id))return id.slice(0,-12)+' unreachable';
 if(/-disk-errors$/.test(id))return id.slice(0,-12)+' disk errors';
 if(/-read-only$/.test(id))return id.slice(0,-10)+' disk read-only';
 const f=t.split(/[:.]/)[0];return f.length>30?f.slice(0,29)+'…':f}
function alertPills(){return (S.alerts||[]).map(a=>{const l=LV[a.level]||LV.info;return `<span class="pill p-${esc(a.level)}" title="${esc(a.text)}">${l[0]} ${esc(shortAlert(a))}</span>`}).join('')}
function machinePills(){const f=S.machines&&S.machines.fleet,out=[alertPills()];
 if(f&&f.total&&f.online===f.total)out.push(`<span class="pill p-neu" title="Every worker answers">${f.online}/${f.total} workers up</span>`);
 return out.join('')}
function curProj(){const ps=S.projects||[];let p=ps.find(x=>x.id===projId);if(!p){p=ps[0]||null;if(p)projId=p.id}return p}
function setHeader(p){const ps=S.projects||[];
 document.getElementById('ttl').textContent=view==='resources'?'Command centre':(p?p.name:'Command centre');
 const sw=ps.length>1?ps.map(x=>`<button class="chip" aria-pressed="${x.id===projId}" data-f="${esc(x.id)}">${esc(x.name)}</button>`).join(''):'';
 const t2=view==='resources'?'':(p?`<span class="health">${healthLine(p)}</span>${machinePills()}`:'');
 const key=sw+'|'+t2+'|'+(S.demo?1:0);
 if(key!==hdrKey){hdrKey=key;const sy=document.activeElement&&document.activeElement.dataset&&document.activeElement.dataset.f;
  const e=document.getElementById('switch');e.innerHTML=sw;e.hidden=!sw;document.getElementById('tb2').innerHTML=t2;
  document.getElementById('demo').innerHTML=S.demo?'<span class="pill p-warn demo">Demo data: made up, not real</span>':'';
  if(sy){const el=e.querySelector('[data-f="'+CSS.escape(sy)+'"]');if(el)el.focus({preventScroll:true})}}
 const tb=document.querySelector('.topbar').offsetHeight;document.documentElement.style.setProperty('--tb',(tb+16)+'px')}
function renderCC(){const ps=S.projects||[],p=curProj();setHeader(p);
 let h;if(!p)h='<div class="card"><p class="muted">No projects configured</p></div>';
 else h=`<div class="layout"><div class="mainc">${needsCard(p)}${wavesBoard(p)}<div class="live">${agentsCard(p)}${jobsCard(p)}</div>${prsCard(p)}${reviewsCard(p)}</div>
 <aside class="rail" aria-label="Side panels">${ticketsCard(p)}${costCard(p)}${timelineCard(p)}${railRes()}</aside></div>`;
 const key=projId+'|'+h;if(key===lastKey)return;lastKey=key;
 const root=document.getElementById('v-cc'),open={};root.querySelectorAll('details[data-k]').forEach(d=>open[d.dataset.k]=d.open);
 const rail=root.querySelector('.rail'),rs=rail?rail.scrollTop:0;
 const fk=document.activeElement&&document.activeElement.dataset&&document.activeElement.dataset.fk,sy=window.scrollY,sx=window.scrollX;
 root.innerHTML=h;
 root.querySelectorAll('details[data-k]').forEach(d=>{if(d.dataset.k in open)d.open=open[d.dataset.k]});
 const r2=root.querySelector('.rail');if(r2)r2.scrollTop=rs;
 if(fk){const el=[...root.querySelectorAll('[data-fk]')].find(e=>e.dataset.fk===fk);if(el)el.focus({preventScroll:true})}
 window.scrollTo(sx,sy)}
document.addEventListener('click',e=>{
 const f=e.target.closest('[data-f]');if(f){projId=f.dataset.f;try{localStorage.setItem('cc.project',projId)}catch(x){}lastKey='';hdrKey='';if(S)renderCC();return}
 const j=e.target.closest('[data-job]');if(j){logOpen={project:j.dataset.proj,job:j.dataset.job};showLog()}});
function closeLog(){logOpen=null;document.getElementById('logp').hidden=true}
document.getElementById('logx').onclick=closeLog;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&logOpen)closeLog()});
async function showLog(){if(!logOpen)return;const p=document.getElementById('logp');p.hidden=false;
 document.getElementById('logt').textContent='Log: '+logOpen.job;const pre=document.getElementById('logb');
 try{const r=await fetch('/api/joblog?project='+encodeURIComponent(logOpen.project)+'&job='+encodeURIComponent(logOpen.job));
  const d=await r.json();pre.textContent=(d.lines&&d.lines.length)?d.lines.join('\n'):'(no matching log lines)'}
 catch(x){pre.textContent='Log unavailable'}}
/* ---- Resources tab ---- */
const CH=220,CL=38,CR=124,CT=10,CB=24,GAP=7000,WIN=360000,HOV={};
let RD=null;
function num(v){return typeof v==='number'&&isFinite(v)?v:null}
function pc(v){return num(v)==null?'–':Math.round(v)+'%'}
function gb(mb){return num(mb)==null?'–':(mb/1024).toFixed(1)}
function lv(p,w,c){return p>=c?'crit':p>=w?'warn':''}
function last(k){const a=RD[k];return a.length?a[a.length-1]:null}
function meter(label,p,cls,thin){const v=Math.max(0,Math.min(100,num(p)||0));
 return `<div class="mbar${thin?' thin':''}${cls?' '+cls:''}" role="meter" aria-label="${esc(label)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(v)}"><span style="width:${v.toFixed(1)}%"></span></div>`}
function pressInfo(p){p=String(p||'');let s=p,sub='';
 if(p.startsWith('psi')){const v=parseFloat(p.slice(3))||0;s=v>=10?'critical':v>=1?'warning':'normal';sub='PSI '+v.toFixed(2)}
 const ic=s==='normal'?'●':s==='warning'?'▲':s==='critical'?'■':'',word=s?s.charAt(0).toUpperCase()+s.slice(1):'–';
 return {s,word,sub,ic,cls:s==='warning'?'warn':s==='critical'?'crit':''}}
function tile(l,v,s,cls,bar){return `<div class="tile${cls?' '+cls:''}"><div class="l">${esc(l)}</div><div class="v">${v}</div><div class="s">${s||''}</div>${bar||''}</div>`}
function threads(d){return num(d.cores)}
function load1(d){const v=parseFloat(String(d.load||'').split('/')[0]);return isFinite(v)?v:null}
function issues(m){const d=m.d,out=[];if(!d||d.status!=='ok')return [['crit','Unreachable']];
 const h=d.health||{},dp=num(d.disk_free_pct),l=load1(d),th=num(d.cores),b=d.battery,pr=pressInfo(d.mem_pressure);
 const ru=num(d.ram_used_pct)||0,sw=num(d.swap_used_pct)||0;
 if(h.io_errors)out.push(['crit','Disk errors']);if(h.root_ro)out.push(['crit','Disk read-only']);
 if(dp!=null&&dp<10)out.push(['crit','Disk almost full']);else if(dp!=null&&dp<15)out.push(['warn','Low disk']);
 if(pr.s==='critical'||ru>97)out.push(['crit','Out of memory']);
 else if(pr.s==='warning'||(m.local?sw>80:ru>90))out.push(['warn',m.local?'Memory pressure':'Low memory']);
 if(l!=null&&th){if(l/th>1.5)out.push(['warn','Overloaded']);else if(l/th>1)out.push(['neu','Busy'])}
 if(b&&!b.on_charger&&b.percent<40)out.push(['warn','On battery '+Math.round(b.percent)+'%']);
 if((S.alerts||[]).some(a=>a.id===m.name+'-not-charging'))out.push(['warn','Not charging']);
 if(!m.local){if(!d.health)out.push(['neu','Health unknown']);
  else if(h.io_errors==null||h.root_ro==null)out.push(['neu','Disk check unknown'])}
 return out}
const RANK={crit:3,warn:2,neu:1},ICON={crit:'■',warn:'▲',neu:'●'};
function healthPill(m){const is=issues(m).sort((a,b)=>RANK[b[0]]-RANK[a[0]]);
 if(!is.length)return pill('good','● Healthy','No problems found');
 return pill(is[0][0],ICON[is[0][0]]+' '+is[0][1]+(is.length>1?' +'+(is.length-1):''),is.map(x=>x[1]).join(', '))}
function mrow(label,p,cls,val,sub,subw){return `<div class="mr"><span class="ml">${esc(label)}</span>${meter(label,p,cls)}<span class="mv">${val}${sub?`<small${subw?' class="w"':''}>${sub}</small>`:''}</span></div>`}
function card(i){const m=MS[i],el=document.getElementById('c-'+i),d=m.d,name=m.name,isW=!m.local;
 el.style.setProperty('--mc',m.color);
 const ok=d&&d.status==='ok',bt=d&&d.battery,h=ok&&d.health?d.health:null;
 const up=h&&num(h.uptime_s)!=null?(h.uptime_s<900?`<span class="warnt">restarted ${dur(h.uptime_s)} ago</span>`:'up '+dur(h.uptime_s)):'';
 const spec=[d&&d.os?esc(String(d.os).replace('-',' ')):'',d&&num(d.cores)!=null?esc(d.cores)+' threads':'',up].filter(Boolean).join(' · ');
 const batPill=ok&&bt&&num(bt.percent)!=null?pill(!bt.on_charger&&bt.percent<40?'warn':'neu',`${bt.on_charger?'⚡':'▮'} ${Math.round(bt.percent)}%${bt.on_charger?'':' on battery'}`,`Battery: ${bt.status}${bt.on_charger?', on charger':', on battery'}`):'';
 let hd=`<div class="mt"><h3><span class="dot" style="background:${m.color}"></span>${esc(name)}</h3><span class="mm">${spec}</span>${healthPill(m)}${batPill}</div>`;
 el.classList.toggle('stale',!ok);
 const seen=d&&d.last_seen?' since '+esc(hm(d.last_seen)):'';
 const gone=`<div class="alertbox" role="alert"><span aria-hidden="true">■</span><span>${esc(name)} is not answering${seen}. Is it awake and on the Wi-Fi?${isW?` To look for it on the network, run on the Mac: <code class="mono">worker-ip ${esc(name)} find</code>`:''}</span></div>`;
 if(!d||num(d.cpu_pct)==null&&num(d.ram_total_mb)==null){el.innerHTML=hd+(ok||m.local?'<p class="muted">No data yet</p>':gone);el.classList.remove('stale');return}
 const total=num(d.ram_total_mb)||0,avail=num(d.ram_available_mb),used=avail==null?null:total-avail,usedPct=used==null||!total?num(d.ram_used_pct):100*used/total;
 const sw=num(d.swap_total_mb)||0,swu=num(d.swap_used_mb),swp=sw&&swu!=null?100*swu/sw:0;
 const l1=load1(d),th=num(d.cores),lr=l1!=null&&th?l1/th:null,pr=pressInfo(d.mem_pressure);
 const cpu=num(d.cpu_pct),dp=num(d.disk_free_pct),dg=num(d.disk_free_gb),dt=num(d.disk_total_gb),dl=dp==null?'':dp<10?'crit':dp<15?'warn':'';
 const swapBad=m.local?swp>80:swp>50,ramSub=(sw?`swap ${gb(swu)} / ${gb(sw)} GB`:'no swap')+(pr.s&&pr.s!=='normal'&&pr.s!=='unknown'?' · pressure '+esc(pr.word.toLowerCase()):'');
 const rows=mrow('CPU',cpu,lv(cpu,85,95),pc(cpu),'of all cores')+
  mrow('Load',lr==null?0:Math.min(100,lr*100),lr==null?'':lr>1.5?'warn':'',l1==null?'–':l1.toFixed(1),th?`on ${th} threads${lr!=null?' · '+lr.toFixed(2)+' each':''}`:'',lr!=null&&lr>1.5)+
  mrow('RAM',usedPct,lv(usedPct,90,97),`${gb(used)} / ${gb(total)} GB`,ramSub,swapBad||pr.cls)+
  (dp!=null?mrow('Disk',100-dp,dl,`${dg==null?'–':dg} GB free`,`${dp}% free${dt==null?'':' of '+dt+' GB'}`,!!dl):mrow('Disk',0,'',esc(d.disk_free||'–'),'free'));
 let foot='';
 if(isW&&ok){if(!h)foot='<span class="muted" style="font-size:12px">Health check runs once a minute…</span>';
  else{const c=[];
   c.push(num(h.jobs)!=null?pill(h.jobs?'acc':'neu',plural(h.jobs,'job')+' running','rrun jobs running on this worker, from every Mac'):pill('neu','jobs ?','Could not count jobs'));
   c.push(num(h.containers)!=null?pill('neu',plural(h.containers,'container')+' up','Docker containers running'):pill('neu','containers ?','Could not ask Docker'));
   c.push(h.cleanup==='active'?pill('good','✓ hourly cleanup','mlw-maintain.timer is active'):h.cleanup==='unknown'?pill('neu','cleanup ?','Could not check mlw-maintain.timer'):pill('warn','▲ no auto cleanup','mlw-maintain.timer is '+(h.cleanup==='missing'?'not installed':'off')+': re-run worker setup'));
   c.push(h.io_errors==null?pill('neu','disk errors ?','Could not read the kernel log'):h.io_errors?pill('crit','■ '+plural(h.io_errors,'disk error'),'Kernel I/O errors since the last restart'):pill('good','✓ no disk errors','No kernel I/O errors since the last restart'));
   const age=ts(h.checked_at)==null?null:(Date.now()-ts(h.checked_at))/1000;
   if(age!=null&&age>180)c.push(pill('warn','▲ checked '+dur(age)+' ago','The last health check failed; these are the last good numbers'));
   foot=c.join('')}}
 el.innerHTML=hd+(ok||m.local?'':gone)+`<div class="nums mrows">${rows}</div>`+(foot?`<div class="mfoot">${foot}</div>`:'')}
function fleetStrip(){const f=S.machines.fleet;if(!f)return '';const ld=f.threads?f.load1/f.threads:null;
 return tile('Workers online',`${f.online} <small>of ${f.total}</small>`,`${f.threads} threads · load ${ld==null?'–':ld.toFixed(2)} each`,f.online<f.total?'crit':'')+
  tile('Free RAM, all workers',`${gb(f.ram_free_mb)} <small>of ${gb(f.ram_total_mb)} GB</small>`,f.ram_free_max_on?`most on one: ${gb(f.ram_free_max_mb)} GB on ${esc(f.ram_free_max_on)}`:'')+
  tile('Free disk, all workers',`${esc(f.disk_free_gb)} <small>of ${esc(f.disk_total_gb)} GB</small>`,f.disk_low_on?`lowest: ${esc(f.disk_low_on)}, ${esc(f.disk_low_pct)}% free`:'',f.disk_low_pct!=null&&f.disk_low_pct<15?'warn':'')+
  tile('Running now',f.jobs==null?'–':`${esc(f.jobs)} <small>${f.jobs===1?'job':'jobs'}</small>`,(f.containers==null?'':`${esc(f.containers)} containers`)+(f.jobs!=null&&f.counted<f.online?` · counted on ${esc(f.counted)} of ${esc(f.online)}`:''))+
  tile('Next job goes to',f.next?esc(f.next):'–',f.next?'least busy, as rrun --on auto picks':'no worker has room')}
function gapOf(a){if(a.length<3)return 30000;const d=[];for(let i=1;i<a.length;i++)d.push(a[i].t-a[i-1].t);d.sort((x,y)=>x-y);return Math.max(30000,3*d[d.length>>1])}
function chart(id,field){const svg=document.getElementById(id),W=Math.floor(svg.getBoundingClientRect().width);if(W<120)return;
 const GP=RD.map(gapOf);
 svg.setAttribute('viewBox',`0 0 ${W} ${CH}`);
 const all=[].concat(...RD).map(p=>p.t);
 if(!all.length){svg.innerHTML=`<text class="ax" x="${W/2}" y="${CH/2}" text-anchor="middle">Collecting samples...</text>`;return}
 const t1=Math.max(...all),t0=t1-WIN,PW=W-CL-CR,x=t=>CL+PW*(t-t0)/(t1-t0),y=v=>CT+(CH-CT-CB)*(1-v/100);
 let g='';for(const v of [0,25,50,75,100])g+=`<line class="gl" x1="${CL}" x2="${W-CR}" y1="${y(v)}" y2="${y(v)}"/><text class="ax" x="${CL-8}" y="${y(v)+4}" text-anchor="end">${v}%</text>`;
 g+=`<text class="ax" x="${CL}" y="${CH-6}">6 min ago</text><text class="ax" x="${CL+PW/2}" y="${CH-6}" text-anchor="middle">3 min</text><text class="ax" x="${W-CR}" y="${CH-6}" text-anchor="end">now</text>`;
 const labels=[];
 MS.forEach((m,k)=>{const runs=[];let cur=null,pt=null;
  for(const p of RD[k]){if(p.t<t0)continue;const v=num(p.d&&p.d[field]);
   if(v==null||(pt!=null&&p.t-pt>GP[k])){cur=null}
   if(v!=null){if(!cur){cur=[];runs.push(cur)}cur.push([x(p.t),y(Math.max(0,Math.min(100,v)))])}
   pt=p.t}
  for(const r of runs){if(r.length>1)g+=`<path class="ln" d="${r.map((q,i)=>(i?'L':'M')+q[0].toFixed(1)+' '+q[1].toFixed(1)).join('')}" stroke="${m.color}"/>`;
   else g+=`<circle cx="${r[0][0].toFixed(1)}" cy="${r[0][1].toFixed(1)}" r="2" fill="${m.color}"/>`}
  const s=last(k),v=s&&num(s.d&&s.d[field]);if(v!=null&&s.t>=t1-GP[k])labels.push({k,v,yy:y(Math.max(0,Math.min(100,v))),py:x(s.t)})});
 labels.sort((a,b)=>a.yy-b.yy);const ly=labels.map(l=>l.yy);
 for(let i=1;i<ly.length;i++)ly[i]=Math.max(ly[i],ly[i-1]+14);
 for(let i=ly.length-1;i>=0;i--)ly[i]=Math.min(ly[i],i===ly.length-1?CH-CB:ly[i+1]-14);
 labels.forEach((l,i)=>{const c=MS[l.k].color;g+=`<circle cx="${l.py.toFixed(1)}" cy="${l.yy.toFixed(1)}" r="3.5" fill="${c}" stroke="var(--card)" stroke-width="1.5"/><circle cx="${W-CR+12}" cy="${ly[i].toFixed(1)}" r="4" fill="${c}"/><text class="lab" x="${W-CR+22}" y="${(ly[i]+4).toFixed(1)}">${esc(shortName(MS[l.k].name))} ${Math.round(l.v)}%</text>`});
 g+=`<g id="${id}-h" style="display:none"><line id="${id}-x" y1="${CT}" y2="${CH-CB}" stroke="var(--mute)" stroke-width="1" stroke-dasharray="3 3"/>${MS.map((m,i)=>`<circle id="${id}-m${i}" r="4.5" fill="${m.color}" stroke="var(--card)" stroke-width="2"/>`).join('')}</g><rect x="${CL}" y="${CT}" width="${PW}" height="${CH-CT-CB}" fill="transparent" id="${id}-hit"/>`;
 svg.innerHTML=g;
 const tip=document.getElementById('tip'),hg=document.getElementById(id+'-h');
 function show(cx,cy){const r=svg.getBoundingClientRect(),sx=Math.max(CL,Math.min(W-CR,cx-r.left)),t=t0+(sx-CL)/PW*(t1-t0);let rows='';
  hg.style.display='';const xl=document.getElementById(id+'-x');xl.setAttribute('x1',sx);xl.setAttribute('x2',sx);
  MS.forEach((m,i)=>{let best=null;for(const p of RD[i])if(!best||Math.abs(p.t-t)<Math.abs(best.t-t))best=p;
   const v=best&&Math.abs(best.t-t)<=GP[i]?num(best.d&&best.d[field]):null,mk=document.getElementById(`${id}-m${i}`);
   if(v==null)mk.style.display='none';else{mk.style.display='';mk.setAttribute('cx',x(best.t));mk.setAttribute('cy',y(Math.max(0,Math.min(100,v))))}
   rows+=`<div><span class="dot" style="background:${m.color}"></span> ${esc(m.name)}: <b style="display:inline;color:var(--ink)">${v==null?'no data':Math.round(v)+'%'}</b></div>`});
  tip.innerHTML=`<b>${esc(new Date(t).toLocaleTimeString([],{hour12:false}))}</b>`+rows;tip.style.display='block';
  const tw=tip.offsetWidth;tip.style.left=(cx+16+tw>window.innerWidth?cx-tw-16:cx+16)+'px';tip.style.top=(cy+12)+'px'}
 function hide(){delete HOV[id];hg.style.display='none';tip.style.display='none'}
 const hit=document.getElementById(id+'-hit');
 hit.onmousemove=e=>{HOV[id]=[e.clientX,e.clientY];show(e.clientX,e.clientY)};hit.onmouseleave=hide;
 if(HOV[id])show(HOV[id][0],HOV[id][1])}
function legend(id){document.getElementById(id).innerHTML=MS.map(m=>`<span><span class="dot" style="background:${m.color}"></span>${esc(m.name)}</span>`).join('')}
function table(){
 const rows=[['Status',m=>m.status],['Host',m=>m.host],['OS',m=>m.os],['Cores / threads',m=>num(m.cores)!=null?m.pcores+' / '+m.cores:null],['CPU %',m=>num(m.cpu_pct)!=null?m.cpu_pct:null],['Load 1/5/15',m=>m.load],
  ['RAM total (GB)',m=>gb(m.ram_total_mb)],['RAM available (GB)',m=>gb(m.ram_available_mb)],['RAM used %',m=>m.ram_used_pct],['Swap used / total (GB)',m=>num(m.swap_total_mb)!=null?gb(m.swap_used_mb)+' / '+gb(m.swap_total_mb):null],
  ['Memory pressure',m=>m.mem_pressure],['Disk free',m=>m.disk_free],['Disk free %',m=>num(m.disk_free_pct)!=null?m.disk_free_pct+'%':null],['Battery',m=>m.battery?Math.round(m.battery.percent)+'% '+(m.battery.on_charger?'on charger':'on battery'):null],
  ['Up for',m=>m.health&&num(m.health.uptime_s)!=null?dur(m.health.uptime_s):null],['rrun jobs running',m=>m.health?m.health.jobs:null],
  ['Containers running',m=>m.health?m.health.containers:null],['Hourly cleanup',m=>m.health?m.health.cleanup:null],
  ['Disk errors since restart',m=>m.health?m.health.io_errors:null]];
 let h='<table><caption class="muted" style="text-align:left;font-size:12px;padding-bottom:6px">Latest sample, every machine</caption><thead><tr><th scope="col">Measure</th>'+MS.map(m=>`<th scope="col">${esc(m.name)}</th>`).join('')+'</tr></thead><tbody>';
 const f=(m,fn)=>{const v=fn(m);return v==null||v===''||v==='–'?'–':esc(v)};
 for(const [n,fn] of rows)h+=`<tr><th scope="row">${esc(n)}</th>${MS.map(m=>`<td>${f(m.d||{},fn)}</td>`).join('')}</tr>`;document.getElementById('tbl').innerHTML=h+'</tbody></table>'}
function renderRes(){MS=mlist();RD=MS.map(m=>(m.hist||[]).map(p=>({t:p.t,d:{cpu_pct:p.cpu_pct,ram_used_pct:p.ram_used_pct}})));
 const box=document.getElementById('machines'),key=MS.map(m=>m.name).join('|');
 if(box.dataset.k!==key){box.dataset.k=key;box.innerHTML=MS.map((m,i)=>`<section class="card mc" id="c-${i}" aria-label="${esc(m.name)}"></section>`).join('')}
 document.getElementById('fleet').innerHTML=fleetStrip();
 document.getElementById('rpills').innerHTML=alertPills();
 MS.forEach((m,i)=>card(i));legend('lg-cpu');legend('lg-ram');chart('cpu','cpu_pct');chart('ram','ram_used_pct');table()}
/* ---- tabs, polling ---- */
function tab(name){const r=name==='resources';view=name;
 document.getElementById('v-cc').hidden=r;document.getElementById('v-res').hidden=!r;
 document.getElementById('tab-cc').setAttribute('aria-selected',String(!r));document.getElementById('tab-res').setAttribute('aria-selected',String(r));
 if(S){hdrKey='';renderCC();if(r)renderRes()}else document.getElementById('ttl').textContent='Command centre';
 if(('#'+name)!==location.hash)history.replaceState(null,'',r?'#resources':location.pathname+location.search)}
document.getElementById('tab-cc').onclick=()=>tab('cc');document.getElementById('tab-res').onclick=()=>tab('resources');
async function tick(){try{const r=await fetch('/api/state');if(!r.ok)throw new Error(r.status);S=await r.json();stopped=false;
  document.getElementById('stopped').hidden=true;
  renderCC();renderRes();if(logOpen)showLog();
  document.getElementById('age').textContent='Updated '+new Date().toLocaleTimeString([], {hour12:false})}
 catch(e){document.getElementById('stopped').hidden=false;document.getElementById('age').textContent='Server stopped'}}
tab(location.hash==='#resources'?'resources':'cc');
window.addEventListener('hashchange',()=>tab(location.hash==='#resources'?'resources':'cc'));
window.addEventListener('resize',()=>{if(S){setHeader(curProj());if(view==='resources')renderRes()}});
tick();setInterval(tick,5000);
</script></body></html>"""
