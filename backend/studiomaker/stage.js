// Runs in every page of a short drama, before the page's own scripts. It turns the drawings in the cast library
// (CAST, written by cast.py's prompt) into actors that talk in time with the recording, blink, breathe and gesture,
// and the drawings of places (SETS, see sets.py) into stages with a camera.
const CAST = {}, SETS = {};
const Stage = (() => {
  const speech = window.SPEECH || { fps: 30, lines: [] };
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const ease = (k) => { k = clamp(k); return k * k * (3 - 2 * k); };
  const lerp = (a, b, k) => a + (b - a) * k;
  const hash = (text) => [...text].reduce((n, c) => (n * 31 + c.charCodeAt(0)) >>> 0, 7);
  const rand = (seed) => { const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

  // Arms of deliberate gestures as directions (left, up, forward) of upper arm and forearm; the other arm keeps moving naturally.
  // L is the character's left arm, which is on the right of the picture when it faces right. "both" mirrors the arm.
  const GESTURES = {
    rest: {}, point: { L: [[.25, -.08, .96], [.10, .06, .99]] }, reach: { L: [[.20, -.50, .84], [.08, -.12, .99]] }, wave: { L: [[.72, -.22, .62], [.30, .93, .20]], swing: .34 },
    "hands-up": { both: [[.78, -.22, .55], [.34, .90, .26]] }, hips: { both: [[.74, -.62, -.26], [-.74, -.40, .52]] }, phone: { L: [[.34, -.76, .55], [-.24, .93, .26]] },
    think: { L: [[.20, -.86, .46], [-.40, .86, .32]], R: [[.12, -.92, .36], [-.86, .04, .50]] }, work: { both: [[.16, -.93, .33], [-.36, -.10, .93]], busy: 1 }, hold: { both: [[.20, -.86, .46], [-.42, .16, .89]] }, crossed: { L: [[.24, -.86, .44], [-.90, .12, .42]], R: [[.24, -.86, .44], [-.88, .02, .47]] },
    shrug: { both: [[.36, -.91, .20], [.74, .26, .62]], lift: 1 }, chest: { L: [[.30, -.86, .42], [-.72, .50, .48]] }, plead: { both: [[.18, -.74, .64], [-.14, .44, .89]] },
  };
  const SMILE = { calm: 0.12, happy: 0.85, angry: -0.45, sad: -0.7, scared: -0.3, surprised: 0, tender: 0.45 };

  const said = (id) => speech.lines.filter((l) => l.speaker === id);
  function lineAt(id, t) { return said(id).find((l) => t >= l.start && t < l.end); }
  function mouthAt(id, t) {
    const line = lineAt(id, t);
    if (!line || !line.mouth.length) return { open: 0, wide: 0.5 };
    const x = (t - line.start) * speech.fps, i = Math.floor(x), a = line.mouth[Math.min(i, line.mouth.length - 1)], b = line.mouth[i + 1] || a;
    return { open: lerp(a[0], b[0], x - i), wide: lerp(a[1], b[1], x - i) };
  }
  // The feeling of the line being said (from a moment before it starts); otherwise of the last one said, or of the first to come
  function emotionAt(id, t) {
    const lines = said(id);
    return (lines.filter((l) => t >= l.start - 0.25).pop() || lines[0])?.emotion || "calm";
  }
  function blinkAt(id, t) {
    const seed = hash(id) % 1000;
    for (let i = 0, at = rand(seed) * 2.5 + 0.4; at < t + 0.2; i++, at += 2.2 + rand(seed + i + 1) * 2.6)
      if (t >= at && t < at + 0.16) return 1 - Math.abs((t - at) / 0.08 - 1);
    return 0;
  }

  let clips = 0;
  function drawMouth(x, y, width, color, { open, wide }, emotion) {
    const smile = SMILE[emotion] ?? 0, gasp = emotion === "surprised" || emotion === "scared";
    if (gasp) open = Math.max(open, 0.16);
    const ink = "#5a2027", f = (n) => n.toFixed(2);
    if (open < 0.07) {
      const w = width * (0.42 + 0.06 * Math.abs(smile)), d = smile * width * 0.2;
      return `<path d="M${f(x - w)} ${f(y - d * 0.5)} Q${f(x)} ${f(y + d)} ${f(x + w)} ${f(y - d * 0.5)}" fill="none" stroke="${ink}" stroke-width="${f(width * 0.075)}" stroke-linecap="round"/>`;
    }
    const w = width * (0.26 + 0.24 * wide) * (1 + 0.12 * Math.max(0, smile)), h = width * (0.07 + 0.5 * open), corner = -smile * width * 0.1;
    const top = y - h * 0.36, bottom = y + h * 0.64, id = `m${clips++}`;
    const shape = `M${f(x - w)} ${f(y + corner)} C${f(x - w * 0.7)} ${f(top)} ${f(x - w * 0.3)} ${f(top)} ${f(x)} ${f(top + h * 0.05)} C${f(x + w * 0.3)} ${f(top)} ${f(x + w * 0.7)} ${f(top)} ${f(x + w)} ${f(y + corner)} C${f(x + w * 0.72)} ${f(bottom)} ${f(x + w * 0.35)} ${f(bottom + h * 0.08)} ${f(x)} ${f(bottom + h * 0.08)} C${f(x - w * 0.35)} ${f(bottom + h * 0.08)} ${f(x - w * 0.72)} ${f(bottom)} ${f(x - w)} ${f(y + corner)} Z`;
    const teeth = wide > 0.3 && open > 0.12 ? `<rect x="${f(x - w * 0.78)}" y="${f(top - 1)}" width="${f(w * 1.56)}" height="${f(h * 0.24 + 1)}" rx="${f(h * 0.08)}" fill="#fffdf8"/>` : "";
    const tongue = open > 0.3 ? `<ellipse cx="${f(x)}" cy="${f(bottom + h * 0.06)}" rx="${f(w * 0.55)}" ry="${f(h * 0.3)}" fill="#d9707a"/>` : "";
    return `<clipPath id="${id}"><path d="${shape}"/></clipPath><path d="${shape}" fill="#4a1420"/><g clip-path="url(#${id})">${teeth}${tongue}</g><path d="${shape}" fill="none" stroke="${color || ink}" stroke-width="${f(width * 0.06)}" stroke-linejoin="round"/>`;
  }

  // Interpolates a list of [time, value] steps
  function step(steps, t, seconds, blend) {
    let value = steps[0][1];
    for (let i = 1; i < steps.length; i++) if (t >= steps[i][0]) value = blend(value, steps[i][1], ease((t - steps[i][0]) / seconds));
    return value;
  }

  // ---------------------------------------------------------------- body motion, from motion capture (motion/library.json)
  const library = window.MOTION || { fps: 15, parts: [], clips: {} }, P = Object.fromEntries(library.parts.map((name, i) => [name, i]));
  const clips3d = Object.fromEntries(Object.entries(library.clips).map(([name, c]) => [name, { ...c, data: Int8Array.from(atob(c.data), (ch) => ch.charCodeAt(0)) }]));
  const unit = (v) => { const n = Math.hypot(...v) || 1; return v.map((x) => x / n); };
  const mix = (a, b, k) => unit(a.map((x, i) => x + (b[i] - x) * k));
  /* All segment directions of a clip at a frame position. loop: "round" for a walk, "back" to run to and fro. */
  function sample(name, at, loop = "back") {
    const c = clips3d[name], n = c.n;
    if (loop === "round") at = ((at % n) + n) % n; else { at = Math.abs(at) % (2 * n - 2); if (at > n - 1) at = 2 * n - 2 - at; }
    const i = Math.floor(at), j = loop === "round" ? (i + 1) % n : Math.min(i + 1, n - 1), k = at - i, size = library.parts.length * 3, out = [];
    for (let p = 0; p < library.parts.length; p++) out.push(unit([0, 1, 2].map((x) => lerp(c.data[i * size + p * 3 + x], c.data[j * size + p * 3 + x], k) / 127)));
    return out;
  }
  const mirrored = (pose) => pose.map((_, p) => { const name = library.parts[p], other = name.endsWith("L") ? name.slice(0, -1) + "R" : name.endsWith("R") ? name.slice(0, -1) + "L" : name, v = pose[P[other]]; return [-v[0], v[1], v[2]]; });
  // What people do with their hands and bodies while they speak in a mood: clips, strength, and the posture of the mood: [lean, head down, shoulders up]
  const MOODS = {
    calm: { clips: ["talk_low"], strength: .8, posture: [0, 0, 0] }, happy: { clips: ["talk"], strength: 1, posture: [-1.5, -3, .1] }, angry: { clips: ["argue", "argue2", "argue3"], strength: 1, posture: [4, 3, .35] },
    sad: { clips: ["talk_low"], strength: .45, posture: [4, 11, -.35] }, scared: { clips: ["afraid", "talk_low"], strength: .85, posture: [-3, 2, .7] }, surprised: { clips: ["talk"], strength: .8, posture: [-5, -3, .5] },
    tender: { clips: ["talk_low"], strength: .55, posture: [3, 4, -.1] },
  };
  const MANNERS = { man: ["idle", "walk"], woman: ["idle_soft", "walk_soft"], elder: ["idle_shift", "walk_sad"], child: ["idle_shift", "walk"] };

  // Response of a limb to a new target: starts late, overshoots a little and settles, the hand after the elbow after the shoulder
  function settle(age, late = 0, speed = 10.5, damping = .66) {
    const x = age - late;
    if (x <= 0) return 0;
    const w = speed * Math.sqrt(1 - damping * damping);
    return 1 - Math.exp(-damping * speed * x) * (Math.cos(w * x) + (damping * speed / w) * Math.sin(w * x));
  }

  /* The pose of the whole body: standing, walking, talking with the hands, then deliberate gestures on top. */
  function posture(id, t, p, moving, emotion) {
    const seed = hash(id), [idle, stroll] = MANNERS[(window.MANNER || {})[id]] || MANNERS.woman, fps = library.fps;
    let pose = sample(idle, t * fps * .8 + seed % 60);
    if (seed % 2) pose = mirrored(pose);
    if (moving.amount > .001) {
      const gait = { sad: "walk_sad", scared: "walk_afraid" }[emotion] || stroll, walking = sample(gait, moving.phase * 32, "round");
      pose = pose.map((v, i) => mix(v, walking[i], moving.amount));
    }
    said(id).forEach((line, n) => {
      const weight = ease((t - line.start + .22) / .38) * ease((line.end + .45 - t) / .5), mood = MOODS[p.emotion || line.emotion] || MOODS.calm;
      if (weight <= 0) return;
      const name = mood.clips[(seed + n) % mood.clips.length], from = ((seed * 13 + n * 53) % 97) / 97 * Math.max(0, clips3d[name].n - (line.end - line.start + 1) * fps);
      let talk = sample(name, from + (t - line.start + .4) * fps);
      if ((seed + n) % 3 === 0) talk = mirrored(talk);
      for (const part of ["spine", "headup", "headfwd", "uaL", "faL", "haL", "uaR", "faR", "haR"]) pose[P[part]] = mix(pose[P[part]], talk[P[part]], weight * mood.strength * (part.startsWith("head") || part === "spine" ? .7 : 1) * (p.energy ?? (window.ENERGY || {})[id] ?? 1) * (1 - .55 * moving.amount));
    });
    if (emotion === "sad" && p.weep) pose = pose.map((v, i) => (i < P.thL ? mix(v, sample("weep", (t + seed % 5) * fps)[i], .85) : v));
    if (p.laugh) pose = pose.map((v, i) => (i < P.thL ? mix(v, sample("laugh", t * fps)[i], .8) : v));
    // Gestures: a list of [time, name], or one name
    const habit = (window.HABIT || {})[id] || "rest", asked = typeof p.gesture === "string" ? [[0, p.gesture]] : p.gesture?.length ? p.gesture : [[0, "rest"]];
    const steps = asked.map(([at, name], i) => [i ? at : at - 9, name === "rest" && !moving.amount ? habit : name]);
    let lift = 0;
    steps.forEach(([at, name], i) => {
      const g = GESTURES[name];
      if (!g) throw new Error(`There is no gesture "${name}"; use one of: ${Object.keys(GESTURES).join(", ")}`);
      const until = steps[i + 1]?.[0] ?? 1e9;
      if (t < at) return;
      const strength = (late) => settle(t - at, late) * (1 - Math.min(1, settle(t - until, late * .6, 9, .9)));
      for (const [arm, sign] of [["L", 1], ["R", -1]]) {
        const target = g[arm] || g.both;
        if (!target) continue;
        const flip = (v) => [v[0] * sign, v[1], v[2]], wave = g.swing ? g.swing * Math.sin((t - at) * 13) : 0, own = arm === "L" ? 0 : 1.7;
        const busy = g.busy ? [.13 * Math.sin(t * 2.3 + own) + .05 * Math.sin(t * 5.1), .09 * Math.sin(t * 3.1 + own * 2), 0] : [0, 0, 0], mainArm = target[1].map((x, k) => x + busy[k] + (k === 0 ? wave : 0));
        pose[P["ua" + arm]] = mix(pose[P["ua" + arm]], flip(target[0]), .86 * strength(0));
        pose[P["fa" + arm]] = mix(pose[P["fa" + arm]], flip(mainArm), .86 * strength(.055));
        pose[P["ha" + arm]] = mix(pose[P["ha" + arm]], flip(mainArm), .75 * strength(.11));
      }
      lift += (g.lift || 0) * strength(0);
    });
    return { pose, lift };
  }

  const memory = {};         // what depends on the past: walking distance and swinging hair; frames are played in order
  function movement(id, t, x, height, drawn) {
    let m = memory[id];
    if (!m || t < m.t - 1e-6 || t > m.t + .5) m = memory[id] = { t, x, phase: (hash(id) % 10) / 10, amount: 0, speed: 0, swing: 0, spin: 0, tail: 0, tailSpin: 0, tilt: 0 };
    const dt = t - m.t;
    if (dt > 0) {
      const dx = x - m.x, speed = Math.abs(dx) / dt / height;                // body heights per second
      const [, stroll] = MANNERS[(window.MANNER || {})[id]] || MANNERS.woman, stride = (clips3d[stroll]?.stride || 1.5) * drawn * height * .91;      // seen almost from the side
      if (speed < 3) m.phase += Math.abs(dx) / stride;                         // a jump is a cut, not a walk
      m.amount += ((speed > .02 && speed < 3 ? 1 : 0) - m.amount) * Math.min(1, dt * 9);
      const push = clamp((dx / dt - m.speed) / height / dt * -1.6, -60, 60);
      m.speed = speed < 3 ? dx / dt : 0; m.x = x; m.t = t; m.push = push;
      for (let i = 0; i < 4; i++) {                                            // hair and cloth: two pendulums, the second one slower
        const h = dt / 4;
        m.spin += (-70 * m.swing - 6 * m.spin + push * 9) * h; m.swing += m.spin * h;
        m.tailSpin += (-30 * (m.tail - m.swing * 1.3) - 3.6 * m.tailSpin) * h; m.tail += m.tailSpin * h;
      }
    }
    return m;
  }

  // Everything a drawing needs for one frame. rig remembers where the joints of the drawing are.
  function state(id, t, p = {}, rig = { at: {} }, m = { amount: 0, phase: 0, swing: 0, tail: 0 }) {
    const emotion = p.emotion || emotionAt(id, t), mouth = p.mouth || mouthAt(id, t), seed = hash(id) % 100, feel = MOODS[emotion] || MOODS.calm;
    let talk = 0;
    for (let i = 0; i < 8; i++) talk += mouthAt(id, t - i * 0.05).open / 8;
    const { pose, lift } = posture(id, t, p, m, emotion), sway = Math.sin(t * 1.3 + seed), shake = emotion === "scared" ? Math.sin(t * 38) * 0.5 : 0;
    // Seen in three-quarter view; in profile while walking, where strides show best
    const yaw = lerp(38, 66, m.amount) * Math.PI / 180, flat = (v, turn = yaw) => [v[0] * Math.cos(turn) + v[2] * Math.sin(turn), -v[1]];
    const bend = (v, turn) => { const [x, y] = flat(v, turn); return { angle: Math.atan2(-x, y) * 180 / Math.PI, long: clamp(Math.hypot(x, y), .6, 1.02) }; };
    const limit = (a, b = 180) => clamp(((a + 540) % 360) - 180, -b, b);
    const [sx, sy] = flat(pose[P.spine], .6), spine = clamp(Math.atan2(sx, -sy) * 180 / Math.PI * .75 + feel.posture[0] + ((window.MANNER || {})[id] === "elder" ? 5 : 0) + (p.lean || 0), -26, 30);
    const [hx, hy] = flat(pose[P.headup], .6), nod = clamp(Math.atan2(hx, -hy) * 180 / Math.PI * .55, -14, 16);
    // Joints: angle in the world, parent; screen left is the character's right side
    const world = { chest: { angle: spine, long: 1 }, head: { angle: spine * .35 + nod + feel.posture[1] * .8 + (p.tilt || 0) + sway * .5 + talk * 3 * Math.sin(t * 3.4 + seed) + shake, long: 1 } };
    for (const [screen, side] of [["L", "R"], ["R", "L"]]) {
      world["arm" + screen] = bend(pose[P["ua" + side]]); world["fore" + screen] = bend(pose[P["fa" + side]]); world["hand" + screen] = { angle: bend(pose[P["ha" + side]]).angle, long: 1 };
      world["leg" + screen] = bend(pose[P["th" + side]]); world["shin" + screen] = bend(pose[P["sh" + side]]);
      const [fx, fy] = flat(pose[P["ft" + side]]);
      world["foot" + screen] = { angle: clamp(Math.atan2(fy, Math.max(.2, fx)) * 180 / Math.PI - 22, -40, 55) * m.amount, long: 1 };
      world["prop" + screen] = { angle: m.swing * .8 + sway * 1.5, long: 1 }; world["sleeve" + screen] = { angle: m.swing * .6 + sway, long: 1 };
    }
    Object.assign(world, { hair: { angle: world.head.angle * .25 + m.swing + sway * .8, long: 1 }, tail: { angle: world.head.angle * .1 + m.tail + sway * 1.4, long: 1 }, skirt: { angle: m.swing * .5 + (world.legL.angle + world.legR.angle) * .12, long: 1 } });
    const parents = { head: "chest", armL: "chest", armR: "chest", foreL: "armL", foreR: "armR", handL: "foreL", handR: "foreR", shinL: "legL", shinR: "legR", footL: "shinL", footR: "shinR", hair: "head", tail: "head",
                      propL: "handL", propR: "handR", sleeveL: "foreL", sleeveR: "foreR" };
    const f = (n) => n.toFixed(2);
    return {
      t, emotion, blink: Math.max(blinkAt(id, t), p.eyesClosed ? 1 : 0), talking: talk,
      gaze: { x: clamp(p.gaze?.[0] ?? 0.15 * Math.sin(t * 0.7 + seed), -1, 1), y: clamp(p.gaze?.[1] ?? 0, -1, 1) },
      breathe: Math.sin(t * 1.9 + seed) + talk, shoulders: (feel.posture[2] + lift * 1.3) * 12,
      /* The transform of a movable part whose joint is at (x, y). Parts are nested as in a body; the engine turns, and in depth shortens, each one. */
      joint(name, x, y) {
        const own = world[name], up = world[parents[name]];
        if (!own) throw new Error(`There is no joint "${name}"; use one of: ${Object.keys(world).join(", ")}`);
        rig.at[name] = [x, y];
        const back = up ? 1 / up.long : 1, turn = limit(own.angle - (up ? up.angle : 0));
        return `translate(${f(x)} ${f(y)})${back !== 1 ? ` scale(1 ${back.toFixed(4)})` : ""} rotate(${f(turn)})${own.long !== 1 ? ` scale(1 ${own.long.toFixed(4)})` : ""} translate(${f(-x)} ${f(-y)})`;
      },
      mouth: (x, y, width, color) => drawMouth(x, y, width, color, mouth, emotion),
      world, rig,
    };
  }

  /* Where the feet are, relative to where they are drawn. */
  function feet(s) {
    const { at } = s.rig, foot = (side) => {
      const hip = at["leg" + side], knee = at["shin" + side], ankle = at["foot" + side];
      if (!hip || !knee || !ankle) return null;
      const go = ([x, y], joint, length) => { const a = joint.angle * Math.PI / 180; return [x - Math.sin(a) * length * joint.long, y + Math.cos(a) * length * joint.long]; };
      const [x, y] = go(go(hip, s.world["leg" + side], Math.hypot(knee[0] - hip[0], knee[1] - hip[1])), s.world["shin" + side], Math.hypot(ankle[0] - knee[0], ankle[1] - knee[1]));
      return [x - ankle[0], y - ankle[1]];
    };
    return [foot("L"), foot("R")];
  }
  const legs = ({ at }) => (at.legL && at.shinL && at.footL ? (Math.hypot(at.shinL[0] - at.legL[0], at.shinL[1] - at.legL[1]) + Math.hypot(at.footL[0] - at.shinL[0], at.footL[1] - at.shinL[1])) / 1000 : .4);

  // Where to put a character for a framing: { y, height } in a frame of W x H (the stage's own size by default)
  function framing(id, kind, W = innerWidth, H = innerHeight) {
    const head = CAST[id]?.head || { x: 200, y: 150, r: 90 };
    if (kind === "full") return { height: Math.min(H * 0.74, W * 1.15), y: H * 0.9 };
    const size = kind === "close" ? Math.min(W * 0.5, H * 0.46) : Math.min(W * 0.36, H * 0.32);
    const unit = size / (head.r * 2), at = H * (kind === "close" ? 0.43 : 0.36);
    return { height: unit * 1000, y: at + (1000 - head.y) * unit };
  }

  function actor(id, parent) {
    if (!CAST[id]) throw new Error(`There is no character "${id}" in CAST; use one of: ${Object.keys(CAST).join(", ")}`);
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g"), rig = { at: {} };
    parent.appendChild(g);
    return {
      element: g,
      at(t, p = {}) {
        const frame = framing(id, p.framing || "full"), height = p.height ?? frame.height, y = p.y ?? frame.y, scale = height / 1000, x = p.x ?? innerWidth / 2;
        const m = movement(id, t, x, height, legs(rig)), s = state(id, t, p, rig, m), markup = CAST[id](s), flip = p.facing === "left" ? -1 : 1;
        const soles = feet(s), sink = soles[0] && soles[1] ? Math.max(soles[0][1], soles[1][1]) : 0;       // the lower foot stands on the floor
        this.feet = soles.map((sole) => sole && { x: x + flip * scale * sole[0], up: scale * (sink - sole[1]) });
        g.setAttribute("transform", `translate(${x} ${y}) scale(${flip * scale} ${scale}) translate(-200 ${(-1000 - sink).toFixed(2)})`);
        g.setAttribute("opacity", p.opacity ?? 1);
        g.innerHTML = markup;
      },
    };
  }

  // ---------------------------------------------------------------- places and camera
  const SVG = "http://www.w3.org/2000/svg";
  const group = (parent) => parent.appendChild(document.createElementNS(SVG, "g"));

  /* A place with its camera, filling the page. Coordinates are those of the set: feet stand on set.floor and an adult is
     set.person tall. Layers with depth < 1 lie behind the actors and move less when the camera moves, layers > 1 in front. */
  function scene(id, options = {}) {
    const set = SETS[id];
    if (!set) throw new Error(`There is no place "${id}" in SETS; use one of: ${Object.keys(SETS).join(", ")}`);
    const W = innerWidth, H = innerHeight, root = document.createElementNS(SVG, "svg");
    root.setAttribute("width", W); root.setAttribute("height", H); root.style.cssText = "position:absolute;left:0;top:0;display:block";
    document.body.prepend(root);
    const mood = { time: "", ...options }, layers = [...set.layers].sort((a, b) => a.depth - b.depth).map((layer) => ({ ...layer, moving: layer.draw.length > 1 }));
    const planes = [], cast = {};
    const add = (depth) => { const plane = { depth, element: group(root) }; planes.push(plane); return plane; };
    for (const layer of layers.filter((l) => l.depth < 1)) Object.assign(add(layer.depth), { layer });
    const behind = add(1), people = add(1), before = add(1);       // props behind the actors, actors, props in front of them
    for (const layer of layers.filter((l) => l.depth >= 1)) Object.assign(add(layer.depth), { layer });
    for (const plane of planes) if (plane.layer) plane.element.innerHTML = plane.layer.draw(mood, 0);
    const headOf = (who, x) => {
      const head = CAST[who].head, unit = set.person / 1000, last = cast[who]?.last || {};
      return { x: x ?? last.x ?? set.width / 2, y: (last.y ?? set.floor) - (1000 - head.y) * unit, r: head.r * unit };
    };

    // { on: actor or [actors] or x, size, side, height } -> centre and width of the picture at the actors' depth
    function shot({ on, size = "medium", side = 0, up = 0 }) {
      const list = (Array.isArray(on) ? on : [on]).map((who) => typeof who === "number" ? { x: who, y: set.floor - set.person * 0.85, r: set.person * 0.09 } : headOf(who));
      const left = Math.min(...list.map((h) => h.x)), right = Math.max(...list.map((h) => h.x)), r = Math.max(...list.map((h) => h.r));
      const top = Math.min(...list.map((h) => h.y)), middle = (left + right) / 2, aspect = W / H;
      const span = { extreme: 2.5, close: 3.6, medium: 5.8, full: 0, wide: 0 }[size] * r;       // width of the view for upright pictures
      let width = size === "full" ? Math.max(set.person * 1.32 * aspect, 0) : size === "wide" ? set.height * 0.98 * aspect : aspect < 1 ? span : span * 1.75;
      width = Math.max(width, (right - left) + r * (size === "close" || size === "extreme" ? 2.9 : 3.9) * (list.length > 1 ? 1 : 0));
      width = Math.min(width, set.width, set.height * aspect);
      const height = width / aspect;
      const y = size === "full" ? set.floor - set.person * 0.46 : size === "wide" ? set.height / 2 : top + height * (size === "medium" ? 0.16 : 0.09);
      return inside({ x: middle + side * width, y: y - up * height, width });
    }
    function inside(view) {
      const height = view.width * H / W;
      return { width: view.width, x: clamp(view.x, view.width / 2, Math.max(view.width / 2, set.width - view.width / 2)),
               y: clamp(view.y, height / 2, Math.max(height / 2, set.height - height / 2)) };
    }

    // Camera script: [[time, shot, "cut" | "move"], ...]. A move starts at its time and takes `seconds` (default 1.2).
    function camera(t, script, { shake = 0, drift = 0.035 } = {}) {
      const steps = script.map(([at, view, how, seconds]) => ({ at, how: how || "cut", seconds: seconds || 1.2, view: view.width && !view.on && view.on !== 0 ? inside(view) : shot(view) }));
      let view = steps[0].view, since = 0;
      for (const step of steps.slice(1)) if (t >= step.at) {
        if (step.how === "move") { const k = ease((t - step.at) / step.seconds); view = { x: lerp(view.x, step.view.x, k), y: lerp(view.y, step.view.y, k), width: lerp(view.width, step.view.width, k) }; }
        else { view = step.view; since = step.at; }
      }
      const zoom = 1 - drift * Math.min(1, (t - since) / 6), jolt = shake * 9 * Math.sin(t * 61), nod = shake * 7 * Math.cos(t * 53);      // a held shot still breathes
      const width = view.width * zoom, scale = W / width;
      for (const plane of planes) {
        // Nearer layers slide faster. At the middle of the set, and at the actors' depth, all layers line up.
        const x = lerp(set.width / 2, view.x, plane.depth), y = lerp(set.floor, view.y, 1);
        plane.element.setAttribute("transform", `translate(${W / 2 + jolt} ${H / 2 + nod}) scale(${scale}) translate(${-x} ${-y})`);
      }
    }

    return {
      set, root, behind: behind.element, before: before.element, shot, camera,
      actor(who) {
        if (cast[who]) return cast[who];
        const performer = actor(who, people.element);
        cast[who] = { ...performer, last: {}, at(t, p = {}) {
          const x = typeof p.x === "string" ? mark(p.x) : p.x ?? set.width / 2, y = p.y ?? set.floor, height = (p.height ?? 1) * set.person;
          cast[who].last = { x, y };
          performer.at(t, { ...p, x, y, height });
        } };
        return cast[who];
      },
      frame(t) { for (const plane of planes) if (plane.layer?.moving) plane.element.innerHTML = plane.layer.draw(mood, t); },
      mark, mood,
    };
    function mark(name) {
      if (!(name in set.marks)) throw new Error(`The place "${id}" has no mark "${name}"; it has: ${Object.keys(set.marks).join(", ")}`);
      return set.marks[name];
    }
  }
  return { scene, actor, framing, state, lineAt, mouthAt, emotionAt, ease, lerp, clamp, step: (steps, t, seconds = 0.5) => step(steps, t, seconds, lerp), GESTURES, lines: speech.lines };
})();
window.CAST = CAST; window.SETS = SETS; window.Stage = Stage;
