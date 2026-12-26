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
.tracking-component .scan-caption{position:absolute;top:calc(50% + 94px);left:50%;transform:translateX(-50%);font:800 8px/1 ui-monospace,monospace;letter-spacing:2.2px;color:#78f1ff;white-space:nowrap;text-shadow:0 0 9px #32cde8}
.tracking-component.digital .track-group{background:linear-gradient(100deg,rgba(3,17,26,.72),rgba(3,17,26,.12));border-top-color:rgba(83,234,255,.65);border-left-color:rgba(83,234,255,.65)}


.tracking-component.thermal,.tracking-component.thermal .track-frame{background:transparent!important}
.tracking-component.thermal .track-frame{border:0;overflow:hidden}
.tracking-component.thermal .thermal-overlay{position:absolute;inset:0;width:100%;height:100%;filter:drop-shadow(0 0 4px rgba(185,244,255,.62))}
.tracking-component.thermal .thermal-overlay path,.tracking-component.thermal .thermal-overlay line,.tracking-component.thermal .thermal-overlay rect,.tracking-component.thermal .thermal-overlay circle{fill:none;stroke:#d7f5ff;stroke-width:1;vector-effect:non-scaling-stroke}
.tracking-component.thermal .thermal-overlay .soft{stroke:#91cddd;opacity:.52}
.tracking-component.thermal .thermal-overlay .hot{stroke:#fff;stroke-width:1.6}
.tracking-component.thermal .thermal-overlay .dash{stroke-dasharray:3 5;opacity:.72}
.tracking-component.thermal .thermal-overlay .gate{stroke:#eaffff;stroke-width:1.5}
.tracking-component.thermal .thermal-overlay .center{fill:#f5ffff;stroke:#9beaff;stroke-width:1.5}
.tracking-component.thermal .thermal-readout{position:absolute;right:5.2%;top:28%;width:18%;font:700 clamp(7px,.85vw,11px)/1.8 ui-monospace,monospace;letter-spacing:.7px;color:#c9eff8;text-shadow:0 0 8px rgba(135,220,245,.72);white-space:nowrap;text-align:left}
.tracking-component.thermal .thermal-readout .value{color:#fff;font-size:1.08em}
.tracking-component.thermal .thermal-readout .label{color:#88c5d7;font-size:.78em;letter-spacing:1.2px}
.tracking-component.thermal .thermal-left{position:absolute;left:5.5%;top:30%;font:700 clamp(7px,.8vw,10px)/1.8 ui-monospace,monospace;color:#d4f3fc;text-shadow:0 0 7px rgba(135,220,245,.65)}
.tracking-component.thermal .thermal-left .muted{color:#8dbdcc}
.tracking-component.thermal .thermal-bottom{position:absolute;left:8%;right:8%;bottom:8%;display:flex;justify-content:space-between;gap:8px;font:700 clamp(6px,.72vw,9px)/1 ui-monospace,monospace;letter-spacing:1px;color:#d6f5ff;text-shadow:0 0 7px rgba(135,220,245,.7);white-space:nowrap}
.tracking-component.thermal .thermal-bottom .active{color:#fff}
.tracking-component.thermal .track-data{position:absolute;left:0;top:0;width:0;height:0;overflow:hidden;opacity:0;pointer-events:none}
@media(max-width:620px){
 .tracking-component.thermal .thermal-readout{font-size:6px;right:3%;width:20%}
 .tracking-component.thermal .thermal-left{font-size:6px;left:3%}
 .tracking-component.thermal .thermal-bottom{font-size:5px;left:4%;right:4%;letter-spacing:0}
}

.tracking-component.aeros,.tracking-component.aeros .track-frame{background:transparent!important}
.tracking-component.aeros .track-frame{border:0;box-shadow:none;overflow:hidden}
.tracking-component.aeros .aeros-blueprint{position:absolute;inset:0;width:100%;height:100%;overflow:visible;filter:drop-shadow(0 0 3px rgba(78,218,255,.72))}
.tracking-component.aeros .aeros-lines{fill:none;stroke:#73dcff;stroke-width:1.05;stroke-linecap:square;stroke-linejoin:miter;opacity:.82;vector-effect:non-scaling-stroke}
.tracking-component.aeros .aeros-lines .bright{stroke:#b7f3ff;stroke-width:1.5;opacity:.95}
.tracking-component.aeros .aeros-lines .dim{opacity:.34;stroke-width:.8}
.tracking-component.aeros .aeros-lines .dash{stroke-dasharray:2 5;opacity:.65}
.tracking-component.aeros .aeros-readout{position:absolute;left:19.5%;top:34%;width:12%;font:700 clamp(7px,.85vw,11px)/1.75 ui-monospace,monospace;letter-spacing:.7px;color:#a8edff;text-shadow:0 0 7px rgba(69,210,255,.75);white-space:nowrap}
.tracking-component.aeros .aeros-readout .value{display:block;color:#e1faff;font-size:1.05em;letter-spacing:.4px}
.tracking-component.aeros .aeros-readout .unit{font-size:.72em;color:#77d9f5}
.tracking-component.aeros .aeros-scale{position:absolute;left:30.2%;top:57%;height:18%;width:5%;font:600 clamp(6px,.72vw,9px)/1 ui-monospace,monospace;color:#9ce8ff;text-shadow:0 0 6px rgba(69,210,255,.65)}
.tracking-component.aeros .aeros-scale span{position:absolute;left:0;transform:translateY(-50%)}
.tracking-component.aeros .aeros-scale span:nth-child(1){top:0}
.tracking-component.aeros .aeros-scale span:nth-child(2){top:50%}
.tracking-component.aeros .aeros-scale span:nth-child(3){top:100%}
.tracking-component.aeros .aeros-footer{position:absolute;left:36%;right:16%;bottom:12%;display:flex;justify-content:center;gap:clamp(7px,1.5vw,20px);font:700 clamp(6px,.72vw,9px)/1 ui-monospace,monospace;letter-spacing:.45px;color:#b9efff;text-shadow:0 0 7px rgba(70,210,255,.7);white-space:nowrap}
.tracking-component.aeros .aeros-footer span+span:before{content:"|";color:#5bbbdc;margin-right:clamp(7px,1.5vw,20px)}
.tracking-component.aeros .aeros-footer .status{color:#8ef3cf}
.tracking-component.aeros .track-data{position:absolute;left:0;top:0;width:0;height:0;overflow:hidden;opacity:0;pointer-events:none}
@media(max-width:620px){
 .tracking-component.aeros .aeros-readout{font-size:6px;left:18.5%;width:14%}
 .tracking-component.aeros .aeros-scale{font-size:5px}
 .tracking-component.aeros .aeros-footer{font-size:5px;gap:4px;letter-spacing:0}
 .tracking-component.aeros .aeros-footer span+span:before{margin-right:4px}
}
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
      <circle class="scan-ring outer" cx="120" cy="120" r="108"/>
      <circle class="scan-ring" cx="120" cy="120" r="94"/>
      <circle class="scan-ring inner" cx="120" cy="120" r="79"/>
      <path class="scan-ticks" d="M120 7v13 M120 220v13 M7 120h13 M220 120h13 M40 40l9 9 M191 191l9 9 M200 40l-9 9 M49 191l-9 9"/>
      <path class="scan-ticks" d="M120 27v7 M120 206v7 M27 120h7 M206 120h7"/>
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

const AEROS_MARKUP = `
<div class="track-frame">
  <svg class="aeros-blueprint" viewBox="0 0 512 512" preserveAspectRatio="none" role="presentation" aria-hidden="true">
    <g class="aeros-lines">
      <!-- Stepped upper telemetry rail -->
      <path d="M0 84H126L148 104H258L278 124H409L430 104H512"/>
      <path class="dim" d="M0 91H121L143 111H253M283 131H405L436 111H512"/>
      <path d="M0 177H76L91 190H154M0 194H48"/>
      <!-- Main target acquisition frame: four separated luminous brackets -->
      <path class="bright" d="M190 151V178M190 151H226 M492 151H456M492 151V178"/>
      <path class="bright" d="M190 359V332M190 359H226 M492 359H456M492 359V332"/>
      <path d="M190 151H202M492 151H480M190 359H202M492 359H480"/>
      <!-- Center radial reticle and precision ticks -->
      <circle cx="341" cy="255" r="72" class="dash"/>
      <circle cx="341" cy="255" r="48" class="dim"/>
      <path d="M341 145V185M341 325V365M231 255H271M411 255H451" />
      <path class="bright" d="M341 221V245M341 265V289M307 255H331M351 255H375"/>
      <path d="M341 191V202M341 308V319M277 255H288M394 255H405
               M296 210L304 218M378 292L386 300M386 210L378 218M304 292L296 300"/>
      <path class="dim" d="M341 180V190M341 320V330M266 255H276M406 255H416"/>
      <circle cx="341" cy="255" r="3" class="bright"/>
      <!-- Left altitude / speed instrument leader and vertical scale -->
      <path d="M156 171V269M148 184H156M148 228H156M148 269H156"/>
      <path d="M14 223H82L99 210H143M28 233H82M43 313H91L106 300H145"/>
      <path class="dim" d="M0 218H62M0 239H51M22 318H71"/>
      <path d="M157 292V377M151 292H163M151 334H163M151 377H163"/>
      <path d="M157 292H168M157 334H168M157 377H168"/>
      <!-- Lower angular system status rail -->
      <path d="M95 430H171L194 408H420L443 430H512"/>
      <path class="dim" d="M107 438H166L190 416H424L448 438H512"/>
      <path d="M195 408H208M407 408H420"/>
    </g>
  </svg>
  <div class="aeros-readout">
    <span>ALT: <span class="value" data-aeros-alt>0.00</span><span class="unit"> M</span></span>
    <span>SPD: <span class="value" data-aeros-speed>0.00</span><span class="unit"> M/S</span></span>
  </div>
  <div class="aeros-scale"><span>0</span><span>50</span><span>100</span></div>
  <div class="aeros-footer">
    <span class="status">SYSTEM: NOMINAL</span>
    <span>MODE: FLIGHT</span>
    <span>BATT: [---]</span>
  </div>
  ${DATA_MARKUP}
</div>`;


const THERMAL_MARKUP = `
<div class="track-frame">
  <svg class="thermal-overlay" viewBox="0 0 512 512" preserveAspectRatio="none" role="presentation" aria-hidden="true">
    <g>
      <path class="hot" d="M24 74H488M24 74V92M488 74V92"/>
      <path class="soft" d="M24 82H105M407 82H488M24 430H488"/>
      <path d="M24 74V116M488 74V116M24 430V398M488 430V398"/>
      <path class="soft" d="M64 74v8M104 74v5M144 74v8M184 74v5M224 74v8M264 74v5M304 74v8M344 74v5M384 74v8M424 74v5M464 74v8"/>
      <path class="dash" d="M256 106V406M78 256H434"/>
      <path class="gate" d="M166 158V190M166 158H198M346 158H314M346 158V190M166 354V322M166 354H198M346 354H314M346 354V322"/>
      <path class="soft" d="M180 174H332M180 338H332M180 174V338M332 174V338"/>
      <path class="hot" d="M256 206V239M256 273V306M206 256H239M273 256H306"/>
      <circle class="soft dash" cx="256" cy="256" r="68"/>
      <circle class="center" cx="256" cy="256" r="3"/>
      <path class="soft" d="M256 132v13M256 367v13M132 256h13M367 256h13"/>
      <path d="M256 124l-5 8h10zM256 388l-5-8h10z"/>
      <path class="soft" d="M24 130h20M24 174h12M24 218h20M24 262h12M24 306h20M24 350h12"/>
      <path class="soft" d="M488 130h-20M488 174h-12M488 218h-20M488 262h-12M488 306h-20M488 350h-12"/>
      <path class="hot" d="M24 454H488"/>
    </g>
  </svg>
  <div class="thermal-left">
    <div>AZ <span data-thermal-az>+000.0°</span></div>
    <div>EL <span data-thermal-el>+00.0°</span></div>
    <div class="muted">SENSOR / IR-W</div>
    <div class="muted">TRACK / AUTO</div>
  </div>
  <div class="thermal-readout">
    <div class="label">EO / IR SENSOR</div>
    <div>ALT <span class="value" data-thermal-alt>0.00</span> M</div>
    <div>SPD <span class="value" data-thermal-speed>0.00</span> M/S</div>
    <div>LOCK <span class="value">ACTIVE</span></div>
  </div>
  <div class="thermal-bottom">
    <span class="active">THERMAL / WHITE-HOT</span>
    <span>GIMBAL TRACK</span>
    <span>VIDEO / LIVE</span>
  </div>
  ${DATA_MARKUP}
</div>`;
\nconst TRACKING_GRAPHICS = Object.freeze({
  classic: CLASSIC_MARKUP,
  digital: DIGITAL_MARKUP,
  aeros: AEROS_MARKUP,
  thermal: THERMAL_MARKUP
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
    const next = Object.prototype.hasOwnProperty.call(TRACKING_GRAPHICS, style)
      ? style
      : "classic";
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
    this.updateAerosTelemetry();\n    this.updateThermalTelemetry();
  }

  updateAerosTelemetry() {
    if (!this.component) return;
    const extract = value => {
      const matches = [...String(value).matchAll(/:\s*([+-]?\d+(?:\.\d+)?)/g)];
      return matches.slice(0, 3).map(match => Number(match[1]));
    };
    const p = extract(this.position);
    const v = extract(this.velocity);
    const altitude = this.component.querySelector("[data-aeros-alt]");
    const speed = this.component.querySelector("[data-aeros-speed]");
    if (altitude && p.length >= 3) altitude.textContent = Math.max(0, p[2]).toFixed(2);
    if (speed && v.length >= 3) speed.textContent = Math.hypot(v[0], v[1], v[2]).toFixed(2);
  }


  updateThermalTelemetry() {
    if (!this.component) return;
    const extract = value => {
      const matches = [...String(value).matchAll(/:\\s*([+-]?\\d+(?:\\.\\d+)?)/g)];
      return matches.slice(0, 3).map(match => Number(match[1]));
    };
    const p = extract(this.position);
    const v = extract(this.velocity);
    const altitude = this.component.querySelector("[data-thermal-alt]");
    const speed = this.component.querySelector("[data-thermal-speed]");
    if (altitude && p.length >= 3) altitude.textContent = Math.max(0, p[2]).toFixed(2);
    if (speed && v.length >= 3) speed.textContent = Math.hypot(v[0], v[1], v[2]).toFixed(2);
  }

  hide() {
    this.root.style.display = "none";
  }
}
