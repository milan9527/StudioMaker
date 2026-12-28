# The puppet engine of animated 3D dramas. It is sent in front of the model-written characters, places and shots of a drama and runs
# in the same restricted namespace (no classes, no underscore names), so it needs no change to the GPU image.
#
# A character is a function that builds a figure and returns its joints and its replacement parts: mouths, brows and eyelids are
# separate objects of which one is visible at a time, as in stop-motion puppet films. Everything is keyed for every frame.
PUPPETS = {}
STAGE = {"marks": {}}
RAD = math.pi / 180

# Arms of deliberate gestures as directions (left, up, forward) of upper arm and forearm; all else is recorded human motion (MOTION).
GESTURES = {
    "rest": {}, "point": {"l": ((.25, -.08, .96), (.10, .06, .99))}, "reach": {"l": ((.20, -.50, .84), (.08, -.12, .99))},
    "wave": {"l": ((.72, -.22, .62), (.30, .93, .20)), "swing": .34}, "hands-up": {"both": ((.78, -.22, .55), (.34, .90, .26))},
    "hips": {"both": ((.74, -.62, -.26), (-.74, -.40, .52))}, "phone": {"l": ((.34, -.76, .55), (-.24, .93, .26))},
    "think": {"l": ((.20, -.86, .46), (-.40, .86, .32)), "r": ((.12, -.92, .36), (-.86, .04, .50))},
    "work": {"both": ((.16, -.93, .33), (-.36, -.10, .93)), "busy": 1}, "hold": {"both": ((.22, -.86, .46), (-.36, .16, .91))},
    "crossed": {"l": ((.24, -.80, .55), (-.90, .10, .42)), "r": ((.24, -.86, .44), (-.88, -.06, .47))},
    "raise": {"r": ((.22, -.30, .93), (-.10, .10, .99))}, "carry": {"r": ((.34, -.90, .28), (-.10, -.42, .90))}, "self": {"r": ((.40, -.62, .68), (-.72, .36, .60))},
    "shrug": {"both": ((.36, -.91, .20), (.74, .26, .62))}, "chest": {"l": ((.30, -.86, .42), (-.72, .50, .48))}, "plead": {"both": ((.22, -.74, .64), (-.10, .44, .89))},
}
# How people talk with their hands in a mood: clips, strength, posture (lean, head down)
MOODS = {
    "calm": (("talk_low",), .8, 0, 0), "happy": (("talk",), 1.0, -1.5, -3), "angry": (("argue", "argue2", "argue3"), 1.0, 4, 3), "sad": (("talk_low",), .45, 4, 11),
    "scared": (("afraid", "talk_low"), .85, -3, 2), "surprised": (("talk",), .8, -5, -3), "tender": (("talk_low",), .55, 3, 4),
}
MANNERS = {"man": ("idle", "walk"), "woman": ("idle_soft", "walk_soft"), "elder": ("idle_shift", "walk_sad"), "child": ("idle_shift", "walk")}
PART = {name: i for i, name in enumerate(MOTION["parts"])}
UPPER = ("spine", "headup", "headfwd", "uaL", "faL", "haL", "uaR", "faR", "haR")
SMILES = {"calm": 0.1, "happy": 0.9, "angry": -0.5, "sad": -0.7, "scared": -0.3, "surprised": 0.0, "tender": 0.45}
MOUTHS = ((0.0, 0.5), (0.18, 0.75), (0.22, 0.2), (0.45, 0.55), (0.55, 0.85), (0.55, 0.2), (0.85, 0.6))      # (open, wide)
NEEDED = ("root", "torso", "head", "arm_l", "arm_r", "fore_l", "fore_r", "leg_l", "leg_r", "pupils", "eyes", "mouth", "brows", "lids", "height", "head_center", "head_size")


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def smoothstep(k):
    k = clamp(k)
    return k * k * (3 - 2 * k)


def spoken(name, t):
    return next((line for line in SPEECH["lines"] if line["speaker"] == name and line["start"] <= t < line["end"]), None)


def lips(name, t):
    line = spoken(name, t)
    if not line or not line["mouth"]:
        return (0.0, 0.5)
    return tuple(line["mouth"][min(int((t - line["start"]) * SPEECH["fps"]), len(line["mouth"]) - 1)])


def feeling(name, t):
    lines = [line for line in SPEECH["lines"] if line["speaker"] == name]
    said = [line for line in lines if t >= line["start"] - 0.25]
    return (said[-1] if said else lines[0])["emotion"] if lines else "calm"


def puppet(name):
    """Build a character once and check that it offers everything the engine moves."""
    if name in PUPPETS:
        return PUPPETS[name]
    if name not in BUILDERS:
        raise ValueError(f"there is no character '{name}'; use one of {sorted(BUILDERS)}")
    p = BUILDERS[name]()
    missing = [key for key in NEEDED if key not in p]
    if missing:
        raise ValueError(f"build_{name}() must also return {', '.join(missing)}")
    p["name"], p["shown"], p["track"] = name, {}, []
    p["joints"] = [key for key in ("torso", "head", "arm_l", "arm_r", "fore_l", "fore_r", "hand_l", "hand_r", "leg_l", "leg_r", "shin_l", "shin_r", "foot_l", "foot_r") if key in p]
    p["pupil_rest"] = [tuple(o.location) for o in p["pupils"]]
    p["seed"] = sum(ord(c) for c in name)
    if "shin_l" in p:
        p["thigh"], p["shin"] = abs(p["shin_l"].location.z), abs(p["foot_l"].location.z) if "foot_l" in p else p["height"] * .2
    else:
        p["thigh"] = p["shin"] = p["height"] * .2
    p["leg"] = p["thigh"] + p["shin"]
    PUPPETS[name] = p
    return p


def variant(p, kind, key, *args):
    """The objects of a replacement part, built when first needed."""
    if (kind, key) not in p["shown"]:
        made = p[kind](*args)
        made = list(made) if hasattr(made, "__len__") else [made]
        if not made:
            raise ValueError(f"{kind}{args} of '{p['name']}' returned no objects")
        p["shown"][(kind, key)] = made
    return p["shown"][(kind, key)]


def show(objects, changes, first):
    """Visible during the frames given by changes = [(frame, bool), ...]."""
    for o in objects:
        for at, visible in [(first, False)] + changes if changes[0][0] > first else changes:
            o.hide_render = not visible
            o.hide_viewport = not visible
            o.keyframe_insert("hide_render", frame=at)
            o.keyframe_insert("hide_viewport", frame=at)
        for curve in o.animation_data.action.fcurves:
            if curve.data_path in ("hide_render", "hide_viewport"):
                for point in curve.keyframe_points:
                    point.interpolation = "CONSTANT"


def mark(where):
    """A position on the floor: a mark of the place, or (x, y)."""
    if isinstance(where, str):
        if where not in STAGE["marks"]:
            raise ValueError(f"the place has no mark '{where}'; it has {sorted(STAGE['marks'])}")
        where = STAGE["marks"][where]
    return (where[0], where[1])


def place(name, mood=""):
    """Build the place of the shot."""
    if name not in PLACES:
        raise ValueError(f"there is no place '{name}'; use one of {sorted(PLACES)}")
    marks = PLACES[name](mood)
    if not isinstance(marks, dict) or len(marks) < 2:
        raise ValueError(f"build_{name}() must return a dict of at least two marks: name -> (x, y)")
    STAGE["marks"] = marks
    return marks


def act(name, steps, walk=()):
    """Let a character act. steps: [(time, {changes}), ...]; each change stays until the next one and blends in within 0.4 s.

    at: mark or (x, y); facing: another character's name, or degrees (0 = towards -Y, the usual camera side; 90 = towards +X); gesture; emotion;
    energy: how much the person talks with the hands, 0 (cold, controlled) to 1 (lively); gaze: (x, z) from -1 to 1; tilt, lean, turn (of the head): degrees; eyes_closed; z: height above the floor. walk: [(start, end), ...]:
    a new "at" given at the start of a walk is reached at its end; elsewhere a change of place takes 0.4 s
    """
    p = puppet(name)
    state = {"at": (0.0, 0.0), "facing": 0.0, "gesture": "rest", "emotion": None, "gaze": (0.0, 0.0), "tilt": 0.0, "lean": 0.0, "turn": 0.0, "eyes_closed": False, "z": 0.0, "energy": ENERGY.get(name, 1.0)}
    timeline = []
    for at, changes in steps:
        unknown = set(changes) - set(state)
        if unknown:
            raise ValueError(f"act() does not know {sorted(unknown)}; it knows {sorted(state)}")
        state = {**state, **changes}
        state["at"] = mark(state["at"])
        timeline.append((at, state))
    p["timeline"], p["walk"] = timeline, walk
    return p


def pose(p, t):
    """The blended state of a character at a time."""
    now = p["timeline"][0][1]
    values = {**now}
    for (at, state), (before_at, before) in zip(p["timeline"][1:], p["timeline"]):
        if t < at:
            break
        going = [w for w in p["walk"] if w[0] <= at + 0.01 < w[1]]
        k = clamp((t - at) / (going[0][1] - at)) if going else smoothstep((t - at) / 0.4)
        blend = lambda a, b: a + (b - a) * k
        for key in ("tilt", "lean", "turn", "z", "energy"):
            values[key] = blend(values[key], state[key])
        values["at"] = tuple(blend(a, b) for a, b in zip(values["at"], state["at"]))
        values["gaze"] = tuple(blend(a, b) for a, b in zip(values["gaze"], state["gaze"]))
        heading, goal = values.get("heading", heading_of(p, before, t)), heading_of(p, state, t)
        values["heading"] = heading + ((goal - heading + 180) % 360 - 180) * k
        for key in ("gesture", "emotion", "eyes_closed", "facing"):
            values[key] = state[key]
    values.setdefault("heading", heading_of(p, now, t))
    return values


def frame_of(name, at, looped=False):
    """All segment directions of a recorded clip at a frame position."""
    clip = MOTION["clips"][name]
    n, size, text = clip["n"], 3 * len(PART), clip["text"]
    if looped:
        at = at % n
    else:
        at = abs(at) % (2 * n - 2)
        at = 2 * n - 2 - at if at > n - 1 else at
    i = int(at)
    j, k = ((i + 1) % n if looped else min(i + 1, n - 1)), at - i
    value = lambda f, c: ord(text[f * size + c]) - 384
    return [Vector([value(i, 3 * q + c) * (1 - k) + value(j, 3 * q + c) * k for c in range(3)]).normalized() for q in range(len(PART))]


def swapped(body):
    out = []
    for name in MOTION["parts"]:
        other = name[:-1] + {"L": "R", "R": "L"}[name[-1]] if name[-1] in "LR" else name
        v = body[PART[other]]
        out.append(Vector((-v.x, v.y, v.z)))
    return out


def toward(a, b, k):
    v = a.lerp(b, k)
    return v.normalized() if v.length > 1e-4 else a


def settle(age, late=0.0, speed=10.5, damping=.66):
    """A limb on its way to a new position: it starts late, overshoots a little and comes to rest."""
    x = age - late
    if x <= 0:
        return 0.0
    w = speed * math.sqrt(1 - damping * damping)
    return 1 - math.exp(-damping * speed * x) * (math.cos(w * x) + damping * speed / w * math.sin(w * x))


def body_at(p, t, s, stride, moving, emotion):
    """Directions of all segments: standing, walking, talking with the hands, then deliberate gestures on top."""
    name, seed, fps = p["name"], p["seed"], MOTION["fps"]
    idle, stroll = MANNERS[MANNER.get(name, "woman")]
    body = frame_of(idle, t * fps * .8 + seed % 60)
    body = swapped(body) if seed % 2 else body
    if moving > .001:
        gait = frame_of({"sad": "walk_sad", "scared": "walk_afraid"}.get(emotion, stroll), stride * 32, True)
        body = [toward(a, b, moving) for a, b in zip(body, gait)]
    for n, line in enumerate([x for x in SPEECH["lines"] if x["speaker"] == name]):
        weight = smoothstep((t - line["start"] + .22) / .38) * smoothstep((line["end"] + .45 - t) / .5)
        if weight <= 0:
            continue
        clips, strength = MOODS[s["emotion"] or line["emotion"]][:2]
        clip = clips[(seed + n) % len(clips)]
        free = max(0.0, MOTION["clips"][clip]["n"] - (line["end"] - line["start"] + 1) * fps)
        talk = frame_of(clip, ((seed * 13 + n * 53) % 97) / 97 * free + (t - line["start"] + .4) * fps)
        talk = swapped(talk) if (seed + n) % 3 == 0 else talk
        for part in UPPER:
            share = .7 if part in ("spine", "headup", "headfwd") else 1.0
            body[PART[part]] = toward(body[PART[part]], talk[PART[part]], weight * strength * share * s["energy"] * (1 - .55 * moving))
    habit = HABIT.get(name) or "rest"
    steps = [(at - (9 if i == 0 else 0), habit if state["gesture"] == "rest" and moving < .5 else state["gesture"]) for i, (at, state) in enumerate(p["timeline"])]
    steps = [x for i, x in enumerate(steps) if i == 0 or x[1] != steps[i - 1][1]]
    for i, (at, gesture) in enumerate(steps):
        if gesture not in GESTURES:
            raise ValueError(f"unknown gesture '{gesture}'; use one of {sorted(GESTURES)}")
        if t < at:
            break
        until, g = steps[i + 1][0] if i + 1 < len(steps) else 1e9, GESTURES[gesture]
        for arm, sign in (("l", 1), ("r", -1)):
            target = g.get(arm) or g.get("both")
            if not target:
                continue
            wave = g.get("swing", 0) * math.sin((t - at) * 13)
            upper = Vector((target[0][0] * sign, target[0][1], target[0][2]))
            own = 0.0 if arm == "l" else 1.7
            busy = g.get("busy", 0)
            fore = Vector(((target[1][0] + wave + busy * (.13 * math.sin(t * 2.3 + own) + .05 * math.sin(t * 5.1))) * sign, target[1][1] + busy * .09 * math.sin(t * 3.1 + own * 2), target[1][2]))
            for part, goal, most, late in (("ua", upper, .86, 0), ("fa", fore, .86, .055), ("ha", fore, .7, .11)):
                k = most * settle(t - at, late) * (1 - min(1.0, settle(t - until, late * .6, 9, .9)))
                body[PART[part + arm.upper()]] = toward(body[PART[part + arm.upper()]], goal, k)
    return body


def axes(v):
    """From (left, up, forward) to the figure's own axes: +X is its left, -Y is forward."""
    return Vector((v.x, -v.z, v.y))


def limb(first, second, hinge):
    """Rotation that turns a limb hanging straight down into the direction first, twisted so that its hinge can bend it towards second."""
    plain = Vector((0, 0, -1)).rotation_difference(first).to_matrix()
    axis = first.cross(second)
    turned = plain @ Vector((hinge, 0, 0))
    axis = turned.lerp(axis.normalized(), clamp(axis.length * 2.2)) if axis.length > 1e-3 and axis.dot(turned) > -.35 else turned
    side = (axis - first * axis.dot(first)).normalized()
    source = mathutils.Matrix((Vector((hinge, 0, 0)), Vector((0, 0, -1)), Vector((hinge, 0, 0)).cross(Vector((0, 0, -1))))).transposed()
    goal = mathutils.Matrix((side, first, side.cross(first))).transposed()
    return goal @ source.transposed()


def turns_of(p, t, s, body, emotion, talk, moving):
    """World rotation of every joint, as matrices."""
    seed, lean, down = p["seed"], *MOODS[emotion][2:]
    lean += s["lean"] + (5 if MANNER.get(p["name"]) == "elder" else 0)
    spine = axes(body[PART["spine"]])
    torso = mathutils.Euler((math.radians(lean), 0, 0)).to_matrix() @ mathutils.Matrix.Identity(3).lerp(Vector((0, 0, 1)).rotation_difference(spine).to_matrix(), .8)
    up, ahead = axes(body[PART["headup"]]), axes(body[PART["headfwd"]])
    ahead = (ahead - up * ahead.dot(up)).normalized()
    head = mathutils.Matrix((up.cross(-ahead) * -1, -ahead, up)).transposed() if ahead.length > .5 else torso
    head = mathutils.Matrix.Identity(3).lerp(head, .45)
    nod = down * .8 - talk * 5 * math.sin(t * 3.4 + seed) + (math.sin(t * 38) * .5 if emotion == "scared" else 0)
    head = head @ mathutils.Euler((math.radians(nod), math.radians(s["tilt"]), math.radians(s["turn"] + talk * 3 * math.sin(t * 2.3)))).to_matrix()
    world = {"torso": torso, "head": head}
    for side in "lr":
        ua, fa, ha = (axes(body[PART[part + side.upper()]]) for part in ("ua", "fa", "ha"))
        th, sh, ft = (axes(body[PART[part + side.upper()]]) for part in ("th", "sh", "ft"))
        world["arm_" + side], world["fore_" + side] = limb(ua, fa, -1), limb(ua, fa, -1) @ mathutils.Euler((-ua.angle(fa), 0, 0)).to_matrix()
        world["hand_" + side] = Vector(fa).rotation_difference(fa.lerp(ha, .7)).to_matrix() @ world["fore_" + side]
        world["leg_" + side], world["shin_" + side] = limb(th, sh, 1), limb(th, sh, 1) @ mathutils.Euler((th.angle(sh), 0, 0)).to_matrix()
        toes = math.atan2(ft.z, max(.2, -ft.y)) + .42
        world["foot_" + side] = mathutils.Euler((clamp(-toes, -.6, .9) * moving, 0, 0)).to_matrix()
    return world


def heading_of(p, state, t):
    """Degrees about Z; 0 looks towards -Y."""
    if not isinstance(state["facing"], str):
        return state["facing"]
    other = PUPPETS.get(state["facing"])
    if not other or "timeline" not in other:
        raise ValueError(f"facing '{state['facing']}': call act() for that character first, or give degrees")
    there = other["timeline"][0][1]["at"]
    for at, step in other["timeline"]:
        if t >= at:
            there = step["at"]
    dx, dy = there[0] - state["at"][0], there[1] - state["at"][1]
    return math.degrees(math.atan2(dx, -dy))


def head_at(p, t):
    """World position of the middle of the face."""
    s = pose(p, t)
    a, (x, y, z) = s["heading"] * RAD, p["head_center"]
    return Vector((s["at"][0] + x * math.cos(a) - y * math.sin(a), s["at"][1] + x * math.sin(a) + y * math.cos(a), z + s["z"]))


def perform():
    """Key all characters for every frame of the shot. Called once at the end of a shot."""
    first, frames = 1, int(DURATION * kit.FPS) + 2
    stride_of_time = max(1, round(kit.FPS / FACE["step"])) if FACE["step"] else 1        # drawn and hand-made looks hold every picture for two frames
    rate = kit.FPS / stride_of_time
    for p in PUPPETS.values():
        if "timeline" not in p:
            continue
        name, seed = p["name"], p["seed"]
        blinks, at = [], 0.6 + (seed % 17) * 0.12
        while at < DURATION + 1:
            blinks.append(at)
            at += 2.2 + ((seed * len(blinks) * 7) % 23) * 0.11
        seen, was, stride, moving = {}, pose(p, 0.0)["at"], (seed % 10) / 10, 0.0
        swing_of, spot, pace = {}, Vector((0, 0, 0)), Vector((0, 0, 0))
        for n in range(0, frames, stride_of_time):
            t, frame = n / kit.FPS, first + n
            s = pose(p, t)
            opening, width = lips(name, t)
            talk = sum(lips(name, max(0.0, t - i * 0.05))[0] for i in range(8)) / 8
            sway = math.sin(t * 1.3 + seed)
            emotion = s["emotion"] or feeling(name, t)
            if emotion not in SMILES:
                raise ValueError(f"unknown emotion '{emotion}'; use one of {sorted(SMILES)}")
            step = math.hypot(s["at"][0] - was[0], s["at"][1] - was[1])
            was = s["at"]
            stride += step / (MOTION["clips"][MANNERS[MANNER.get(name, "woman")][1]]["stride"] * p["leg"])
            moving += ((1.0 if step * rate > .08 else 0.0) - moving) * min(1.0, 9 / rate)
            body = body_at(p, t, s, stride, moving, emotion)
            world = turns_of(p, t, s, body, emotion, talk, moving)
            root = p["root"]
            above = {"head": "torso", "arm_l": "torso", "arm_r": "torso", "fore_l": "arm_l", "fore_r": "arm_r", "hand_l": "fore_l", "hand_r": "fore_r",
                     "shin_l": "leg_l", "shin_r": "leg_r", "foot_l": "shin_l", "foot_r": "shin_r"}
            for key in p["joints"]:
                turn = world[key] if key not in above else world[above[key]].inverted() @ world[key]
                p[key].rotation_euler = turn.to_euler("XYZ", p[key].rotation_euler)
                p[key].keyframe_insert("rotation_euler", frame=frame)
            # The lower foot stands on the floor
            drop = min(p["thigh"] * (1 + axes(body[PART["th" + q]]).z) + p["shin"] * (1 + axes(body[PART["sh" + q]]).z) for q in "LR") if "shin_l" in p else 0.0
            root.location = (s["at"][0], s["at"][1], s["z"] - drop)
            root.rotation_euler = (0, 0, s["heading"] * RAD)
            for o, side in p.get("hanging", ()):          # a lantern or bag hangs down whatever the arm does, and swings a little
                chain = world[("hand_" if "hand_" + side in p else "fore_") + side]
                swing = mathutils.Euler((math.sin(t * 2.6 + seed) * (0.03 + 0.09 * moving), math.sin(t * 2.1) * 0.02, 0)).to_matrix()
                o.rotation_euler = (chain.inverted() @ swing).to_euler()
                o.keyframe_insert("rotation_euler", frame=frame)
            root.keyframe_insert("location", frame=frame)
            root.keyframe_insert("rotation_euler", frame=frame)
            reach = p["head_size"] * 0.035
            # Hair, ribbons and tails follow late, as pendulums hanging from the head
            here = Vector((root.location.x, root.location.y, 0)) + world["head"] @ Vector((0, 0, p["head_size"]))
            pull = ((here - spot) * rate - pace) * rate if n else Vector((0, 0, 0))
            pace, spot = (here - spot) * rate if n else Vector((0, 0, 0)), here
            back = mathutils.Matrix.Rotation(-s["heading"] * RAD, 3, "Z") @ pull
            for tie in p.get("swinging", ()):
                o, soft = tie[0], tie[1]
                x, y, vx, vy = swing_of.get(o.name, (0.0, 0.0, 0.0, 0.0))
                for step_of_four in range(4):
                    h, stiff = 0.25 / rate, 95 - 60 * soft
                    vx += (-stiff * x - 5.5 * vx + clamp(back.y, -9, 9) * (1.2 + 1.6 * soft)) * h
                    vy += (-stiff * y - 5.5 * vy - clamp(back.x, -9, 9) * (1.2 + 1.6 * soft)) * h
                    x, y = x + vx * h, y + vy * h
                swing_of[o.name] = (x, y, vx, vy)
                drift = 0.015 * math.sin(t * 1.7 + seed)
                o.rotation_euler = (clamp(x, -.7, .7) + drift, clamp(y, -.7, .7) + drift, 0)
                o.keyframe_insert("rotation_euler", frame=frame)
            for o, rest in zip(p["pupils"], p["pupil_rest"]):
                o.location = (rest[0] + clamp(s["gaze"][0] + 0.12 * math.sin(t * 0.7 + seed), -1) * reach, rest[1], rest[2] + clamp(s["gaze"][1], -1) * reach)
                o.keyframe_insert("location", frame=frame)
            if emotion in ("surprised", "scared"):
                opening, width = (opening, width) if opening > 0.2 else (0.24, 0.2)          # a small round mouth
            shape = min(range(len(MOUTHS)), key=lambda i: (MOUTHS[i][0] - opening) ** 2 + 0.25 * (MOUTHS[i][1] - width) ** 2)
            closed = s["eyes_closed"] or any(b <= t < b + 0.13 for b in blinks)
            gaze = tuple(round(2 * clamp(v, -1)) / 2 for v in s["gaze"])
            for kind, key in (("mouth", (shape, emotion)), ("brows", emotion), ("lids", "closed" if closed else ""), ("eyes", "" if closed else "open"), *([("look", "" if closed and p.get("beads") else gaze)] if "look" in p else [])):
                seen.setdefault(kind, []).append((frame, key))
        for kind, frames_of in seen.items():
            for key in {k for _, k in frames_of if k != ""}:
                if kind == "eyes":
                    objects = list(p["eyes"])
                else:
                    args = {"mouth": lambda: (*MOUTHS[key[0]], SMILES[key[1]]), "brows": lambda: (key,), "lids": lambda: (), "look": lambda: key}[kind]()
                    objects = variant(p, kind, key, *args)
                changes, last = [], None
                for frame, k in frames_of:
                    if (k == key) != last:
                        last = k == key
                        changes.append((frame, last))
                if objects:
                    show(objects, changes, first)
        if stride_of_time > 1:
            for o in [p["root"]] + list(p["root"].children_recursive):
                if o.animation_data and o.animation_data.action:
                    for curve in o.animation_data.action.fcurves:
                        for point in curve.keyframe_points:
                            point.co.x -= 0.5            # change between two exposures, or both poses would be blurred into one picture
                            point.interpolation = "CONSTANT"


def grade(color=1.16, bloom=0.12):
    """The finish of the picture: fuller colours, which the film response would wash out, and a soft bloom round the lights."""
    scene = bpy.context.scene
    scene.use_nodes = True
    nodes, links = scene.node_tree.nodes, scene.node_tree.links
    nodes.clear()
    source, out = nodes.new("CompositorNodeRLayers"), nodes.new("CompositorNodeComposite")
    rich = nodes.new("CompositorNodeHueSat")
    rich.inputs["Saturation"].default_value = color
    glare = nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    glare.inputs["Threshold"].default_value = 1.6
    glare.inputs["Strength"].default_value = bloom
    picture = source.outputs["Image"]
    if LOOK in ("toon", "ink"):
        picture = outlines(nodes, links, source, picture)
    if LOOK == "ink":
        picture = paper(nodes, links, source, picture)
    links.new(picture, glare.inputs["Image"])
    links.new(glare.outputs["Image"], rich.inputs["Image"])
    links.new(rich.outputs["Image"], out.inputs["Image"])


def film(script, lens=70.0, fstop=4.0, shake=0.0, fill=1.0):
    """The camera: [(time, picture, "cut" or "move", seconds), ...].

    picture: {"on": name, [names] or (x, y, z), "size": "wide" | "full" | "medium" | "close" | "extreme", "angle": degrees round the subject (0 = straight into the
    face, or square to two people), "high": metres above eye level, "side": -0.3..0.3 shifts the frame} or {"from": (x, y, z), "at": (x, y, z)}
    """
    perform()
    dress(fill)
    grade(*{"figure": (1.16, 0.12), "toon": (1.14, 0.06), "ink": (1.0, 0.0), "film": (1.12, 0.16), "clay": (1.10, 0.05), "felt": (1.10, 0.08)}[LOOK])

    def look(view, t):
        if "from" in view:
            return Vector(view["from"]), Vector(view["at"])
        subject = view.get("on")
        size, angle = view.get("size", "medium"), view.get("angle", 18.0)
        if isinstance(subject, tuple):
            target, tall, head, heading, spread = Vector(subject), 1.6, 0.25, 0.0, 0.0
        else:
            people = [puppet(n) for n in ([subject] if isinstance(subject, str) else subject)]
            faces = [head_at(p, t) for p in people]
            target = sum(faces, Vector((0, 0, 0))) / len(faces)
            tall, head = max(p["height"] for p in people), max(p["head_size"] for p in people)
            spread = max((a - b).length for a in faces for b in faces)
            if len(faces) > 1:
                across = faces[1] - faces[0]
                heading = math.degrees(math.atan2(across.y, across.x))
                heading = heading - 180 if heading > 90 else heading + 180 if heading < -90 else heading
            else:
                heading = pose(people[0], t)["heading"]
        up = {"extreme": 1.35 * head, "close": 2.3 * head, "medium": max(0.62 * tall, 3.0 * head), "full": 1.3 * tall, "wide": 2.1 * tall}[size]
        up = max(up, (spread + 1.7 * head) / min(ASPECT, 1.0)) if spread else up
        sink = {"extreme": 0.02, "close": 0.06, "medium": 0.16, "full": 0.0, "wide": 0.0}[size] * up
        target = target - Vector((0, 0, sink))
        if size in ("full", "wide"):
            target.z = tall * (0.5 if size == "full" else 0.62)
        away = up * lens / 36 * (1.0 if ASPECT <= 1 else ASPECT)
        a = (heading + angle) * RAD
        eye = target + Vector((math.sin(a) * away, -math.cos(a) * away, view.get("high", 0.04 * tall)))
        aside = Vector((math.cos(a), math.sin(a), 0)) * view.get("side", 0.0) * up * min(ASPECT, 1.0)
        eye.z = max(eye.z, 0.12)
        return eye + aside, target + aside

    data = bpy.data.cameras.new("Camera")
    data.lens, data.clip_start, data.clip_end = lens, 0.02, 500
    camera, aim = bpy.data.objects.new("Camera", data), bpy.data.objects.new("Aim", None)
    for o in (camera, aim):
        bpy.context.scene.collection.objects.link(o)
    track = camera.constraints.new("TRACK_TO")
    track.target, track.track_axis, track.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    data.dof.use_dof, data.dof.focus_object, data.dof.aperture_fstop = FACE["blur"], aim, fstop
    beauty = bpy.data.lights.new("Beauty", "AREA")         # travels with the camera, so that a face is never dark; fill: its strength (0.4 at night)
    beauty.shape, beauty.color = "DISK", (1.0, 0.93, 0.87)
    lamp = bpy.data.objects.new("Beauty", beauty)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.parent = camera
    lamp.visible_glossy = False
    steps = [(s[0], s[1], s[2] if len(s) > 2 else "cut", s[3] if len(s) > 3 else 1.4) for s in script]
    for n in range(int(DURATION * kit.FPS) + 2):
        t = n / kit.FPS
        eye, target = look(steps[0][1], 0.0)
        since = 0.0
        for at, view, how, seconds in steps[1:]:
            if t >= at:
                goal = look(view, at)
                k = smoothstep((t - at) / seconds) if how == "move" else 1.0
                eye, target = eye.lerp(goal[0], k), target.lerp(goal[1], k)
                since = at if how != "move" else since
        eye = eye.lerp(target, 0.035 * min(1.0, (t - since) / 6))          # a held picture still breathes
        jolt = Vector((math.sin(t * 61), 0, math.cos(t * 53))) * 0.012 * shake
        camera.location, aim.location = eye + jolt, target
        for o in (camera, aim):
            o.keyframe_insert("location", frame=0.5 + n)      # change between two exposures, or a cut would be blurred into both pictures
        far = (eye - target).length
        lamp.location, beauty.size, beauty.energy = (-0.22 * far, 0.30 * far, 0), 0.45 * far, 9.0 * fill * far * far
        lamp.rotation_euler = (-0.29, -0.21, 0)
        lamp.keyframe_insert("location", frame=0.5 + n)
        beauty.keyframe_insert("size", frame=0.5 + n)
        beauty.keyframe_insert("energy", frame=0.5 + n)
    for o in (camera, aim, lamp, beauty):
        for curve in o.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "CONSTANT"
    bpy.context.scene.camera = camera
    return camera
