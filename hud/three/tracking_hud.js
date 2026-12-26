const STYLE_TEXT = `
.tracking-component{position:absolute;inset:0;overflow:visible;color:#63eaff;pointer-events:none;filter:drop-shadow(0 0 5px rgba(50,220,255,.18));}
.tracking-component .track-frame{position:absolute;inset:0;border:1px solid rgba(76,225,245,.18);background:linear-gradient(135deg,rgba(28,219,255,.035),transparent 24%,transparent 76%,rgba(28,219,255,.035));}
.tracking-component .track-corner{position:absolute;width:25px;height:25px;border-color:#54edff;border-style:solid;filter:drop-shadow(0 0 5px rgba(65,231,255,.9));}
.tracking-component .track-corner.tl{left:-1px;top:-1px;border-width:2px 0 0 2px}
.tracking-component .track-corner.tr{right:-1px;top:-1px;border-width:2px 2px 0 0}
.tracking-component .track-corner.bl{left:-1px;bottom:-1px;border-width:0 0 2px 2px}
.tracking-component .track-corner.br{right:-1px;bottom:-1px;border-width:0 2px 2px 0}
.tracking-component .classic-reticle{position:absolute;left:50%;top:50%;width:62px;height:62px;transform:translate(-50%,-50%);filter:drop-shadow(0 0 7px rgba(65,239,255,.8))}
.tracking-component .reticle-ring{position:absolute;inset:9px;border:1px solid rgba(83,239,255,.95);border-radius:50%}
.tracking-component .reticle-ring:before{content:'';position:absolute;inset:7px;border:1px dashed rgba(83,239,255,.72);border-radius:50%}
.tracking-component .reticle-diamond{position:absolute;left:25px;top:25px;width:12px;height:12px;border:1.5px solid #f7fbff;transform:rotate(45deg);background:rgba(61,235,255,.22);box-shadow:0 0 9px rgba(65,239,255,.9)}
.tracking-component .reticle-tick{position:absolute;background:#64f2ff;box-shadow:0 0 5px rgba(65,231,255,.9)}
.tracking-component .reticle-tick.v{width:1px;height:10px;left:30px}
.tracking-component .reticle-tick.h{height:1px;width:10px;top:30px}
.tracking-component .reticle-tick.top{top:0}.tracking-component .reticle-tick.bottom{bottom:0}
.tracking-component .reticle-tick.left{left:0}.tracking-component .reticle-tick.right{right:0}
.tracking-component .track-data{position:absolute;left:16px;right:16px;bottom:14px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;text-shadow:0 1px 5px #000}
.tracking-component .track-group{--hud-accent:#53eaff;position:relative;min-width:0;padding:9px 10px 7px 13px;border:0;border-top:1px solid color-mix(in srgb,var(--hud-accent) 72%,transparent);border-left:1px solid color-mix(in srgb,var(--hud-accent) 75%,transparent);background:linear-gradient(105deg,rgba(5,18,27,.58),rgba(5,18,27,.08) 75%,transparent)}
.tracking-component .track-group:before{content:'';position:absolute;left:-1px;top:-1px;width:26px;height:2px;background:var(--hud-accent);box-shadow:0 0 8px var(--hud-accent)}
.tracking-component .track-group:after{content:'';position:absolute;right:0;top:-1px;width:7px;height:7px;border-top:1px solid var(--hud-accent);border-right:1px solid var(--hud-accent)}
.tracking-component .track-group.velocity{--hud-accent:#a7ff54}
.tracking-component .track-label{font-size:9px;letter-spacing:2.5px;color:var(--hud-accent);font-weight:900;white-space:nowrap;margin-bottom:8px;text-shadow:0 0 9px rgba(83,234,255,.55)}
.tracking-component .track-value{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:clamp(9px,1.15vw,13px);line-height:1.4;font-weight:800;letter-spacing:-.55px;color:var(--hud-accent);font-variant-numeric:tabular-nums;white-space:nowrap;text-shadow:0 0 7px rgba(83,234,255,.55),0 0 16px rgba(83,234,255,.25)}
.tracking-component .track-value em{font-style:normal;color:#f5fbff;font-size:9px;margin-left:4px;letter-spacing:1px}
.tracking-component.digital .track-frame{border:1px solid rgba(71,225,255,.28);background:linear-gradient(135deg,rgba(15,225,255,.055),transparent 35%,rgba(15,225,255,.025));}
.tracking-component.digital .track-corner{width:31px;height:31px;border-color:#71f3ff;filter:drop-shadow(0 0 8px rgba(65,231,255,.9))}
.tracking-component .scan-head{position:absolute;left:50%;top:50%;width:min(48%,230px);aspect-ratio:1;transform:translate(-50%,-50%);overflow:visible;filter:drop-shadow(0 0 8px rgba(57,226,255,.75))}
.tracking-component .scan-head svg{width:100%;height:100%;overflow:visible}
.tracking-component .scan-ring{fill:none;stroke:#55eaff;stroke-width:1;opacity:.72}
.tracking-component .scan-ring.outer{stroke-dasharray:2 5;opacity:.9}
.tracking-component .scan-ring.inner{stroke-dasharray:34 9 3 9;stroke-width:1.3}
.tracking-component .scan-ticks{fill:none;stroke:#76f4ff;stroke-width:2;stroke-linecap:square}
.tracking-component .scan-cross{stroke:#e9fdff;stroke-width:1.2;opacity:.95}
.tracking-component .scan-center{fill:#eaffff;stroke:#4ceaff;stroke-width:2;filter:drop-shadow(0 0 5px #4ceaff)}
.tracking-component .scan-sweep{transform-origin:120px 120px;animation:tracking-sweep 5s linear infinite}
.tracking-component .scan-orbit{transform-origin:120px 120px;animation:tracking-orbit 18s linear infinite}
.tracking-component .scan-sweep path{fill:url(#trackingSweep);stroke:#55eaff;stroke-width:.7}
.tracking-component .scan-caption{position:absolute;top:calc(50% + 94px);left:50%;transform:translateX(-50%);font:800 8px/1 ui-monospace,monospace;letter-spacing:2.2px;color:#78f1ff;white-space:nowrap;text-shadow:0 0 9px #32cde8}
.tracking-component.digital .track-group{background:linear-gradient(100deg,rgba(3,17,26,.72),rgba(3,17,26,.12));border-top-color:rgba(83,234,255,.65);border-left-color:rgba(83,234,255,.65)}
@keyframes tracking-sweep{to{transform:rotate(360deg)}}
@keyframes tracking-orbit{to{transform:rotate(-360deg)}}
@media(max-width:620px){.tracking-component .track-data{left:6px;right:6px;bottom:6px;gap:5px}.tracking-component .track-group{padding:5px 3px 4px 7px}.tracking-component .track-label{font-size:7px;letter-spacing:1px;margin-bottom:5px}.tracking-component .track-value{font-size:clamp(6px,1.35vw,9px)}.tracking-component .track-value em{font-size:6px}.tracking-component .track-corner{width:17px;height:17px}.tracking-component .scan-caption{top:calc(50% + 72px);font-size:7px}}
`;
const DATA_MARKUP = `
<div class="track-data">
  <div class="track-group"><div class="track-label">POSITION / WORLD</div><div class="track-value" data-readout="pos">x: +0.00  y: +0.00  z: +0.00 <em>m</em></div></div>
  <div class="track-group velocity"><div class="track-label">VELOCITY / WORLD</div><div class="track-value" data-readout="vel">x: +0.00  y: +0.00  z: +0.00 <em>m/s</em></div></div>
</div>`;
const CLASSIC_MARKUP = `
<div class="track-frame">
  <i class="track-corner tl"></i><i class="track-corner tr"></i><i class="track-corner bl"></i><i class="track-corner br"></i>
  <div class="classic-reticle"><i class="reticle-ring"></i><i class="reticle-diamond"></i><i class="reticle-tick v top"></i><i class="reticle-tick h right"></i><i class="reticle-tick v bottom"></i><i class="reticle-tick h left"></i></div>
  ${DATA_MARKUP}
</div>`;
const DIGITAL_MARKUP = `
<div class="track-frame">
  <i class="track-corner tl"></i><i class="track-corner tr"></i><i class="track-corner bl"></i><i class="track-corner br"></i>
  <div class="scan-head">
    <svg viewBox="0 0 240 240" role="presentation" aria-hidden="true">
      <defs><linearGradient id="trackingSweep" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4deaff" stop-opacity=".34"/><stop offset="1" stop-color="#4deaff" stop-opacity="0"/></linearGradient></defs>
      <circle class="scan-ring outer" cx="120" cy="120" r="108"/>
      <circle class="scan-ring" cx="120" cy="120" r="94"/>
      <circle class="scan-ring inner" cx="120" cy="120" r="79"/>
      <g class="scan-orbit"><path class="scan-ticks" d="M120 7v13 M120 220v13 M7 120h13 M220 120h13 M40 40l9 9 M191 191l9 9 M200 40l-9 9 M49 191l-9 9"/><path class="scan-ticks" d="M120 27v7 M120 206v7 M27 120h7 M206 120h7"/></g>
      <g class="scan-sweep"><path d="M120 120L120 13A107 107 0 0 1 196 45Z"/><path d="M120 120L120 31" stroke="#a4fbff" stroke-width="1.2"/></g>
      <circle class="scan-ring" cx="120" cy="120" r="48"/>
      <path class="scan-cross" d="M120 57v48 M120 135v48 M57 120h48 M135 120h48"/>
      <path class="scan-cross" d="M96 96l-10-10 M144 96l10-10 M96 144l-10 10 M144 144l10 10" opacity=".55"/>
      <circle class="scan-center" cx="120" cy="120" r="4"/>
      <circle class="scan-ring" cx="120" cy="120" r="14" stroke-dasharray="2 4"/>
    </svg>
  </div>
  <div class="scan-caption">TARGET ACQUISITION / ACTIVE</div>
  ${DATA_MARKUP}
</div>`;

const TRACKING_GRAPHICS = Object.freeze({
  classic: CLASSIC_MARKUP,
  digital: DIGITAL_MARKUP
});

export class TrackingHud {
  constructor(root) {
    this.root = root;
    this.style = "classic";
    this.position = "x: +0.00  y: +0.00  z: +0.00 m";
    this.velocity = "x: +0.00  y: +0.00  z: +0.00 m/s";
    if (!document.getElementById("aeros-tracking-hud-style")) {
      const style = document.createElement("style");
      style.id = "aeros-tracking-hud-style";
      style.textContent = STYLE_TEXT;
      document.head.appendChild(style);
    }
    this.setStyle(this.style);
  }

  setStyle(style) {
    const next = Object.prototype.hasOwnProperty.call(TRACKING_GRAPHICS, style)\n      ? style\n      : "classic";
    if (this.style === next && this.root.firstElementChild) return;
    this.style = next;
    this.root.innerHTML = `<div class="tracking-component ${next}">${TRACKING_GRAPHICS[next]}</div>`;
    this.component = this.root.firstElementChild;
    this.setReadout("pos", this.position);
    this.setReadout("vel", this.velocity);
  }

  setBounds(left, top, width, height) {
    if (!this.component) return;
    this.root.style.display = "block";
    Object.assign(this.component.style, {
      left: left + "px",
      top: top + "px",
      width: width + "px",
      height: height + "px"
    });
  }

  setReadout(kind, value) {
    const key = kind === "pos" || kind === "posReadout" ? "pos" : "vel";
    if (key === "pos") this.position = value;
    else this.velocity = value;
    const node = this.component?.querySelector(`[data-readout="${key}"]`);
    if (node) node.textContent = value;
  }

  hide() {
    this.root.style.display = "none";
  }
}
