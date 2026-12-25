# A finished character, shown to the artists as the standard to reach. Appearance in its brief: young woman demon hunter; high ponytail with a long cinnabar ribbon;
# black robe, blue inner collar, leather belt; carries a round bronze lamp.
def build_pei():
    d = make_doll("pei", height=1.46, head=0.50, skin="#FFDCC8", eye="#2C6E96", eye_shape="sharp", hair="#1D1A26", chin=0.75, blush=0.35)
    head, c = d["head"], d["middle"]
    hair = shade("pei hair", srgb("#1D1A26"), 0.5)
    red, robe_black = shade("cinnabar", srgb("#C8321F"), 0.6), shade("night cloth", srgb("#25232E"), 0.85, sheen=0.3)
    blue, leather, gold = shade("stone blue", srgb("#2F7FA6"), 0.8), shade("leather", srgb("#4A2C20"), 0.5), shade("gold", srgb("#E0B050"), 0.3, metallic=0.9)
    hair_cap("cap", d, hair, line=0.27, side=0.02, back=-0.36, thick=0.040)
    # curtain fringe from a parting a little left of the middle
    for sign, spread in ((1, 0.92), (-1, 1.0)):
        for i in range(5):
            k = i / 4
            a = on_head(d, 0.10 + sign * 0.04, -0.30 - 0.25 * k, 0.93, 0.035)
            b = d["face_point"](sign * (0.13 + 0.17 * k) * spread + 0.03, 0.34 - 0.05 * k, 0.040)
            e = d["face_point"](sign * (0.14 + 0.25 * k) * spread + 0.02, 0.17 - 0.24 * k ** 1.5, 0.026)
            lock("fringe", [a, b, e], 0.105, hair, head, flat=c)
        s = d["size"]
        lock("sidelock", [on_head(d, sign * 0.75, -0.55, 0.55, 0.03), c + Vector((sign * 0.50 * s, -0.24 * s, -0.02 * s)), c + Vector((sign * 0.50 * s, -0.22 * s, -0.34 * s)), c + Vector((sign * 0.42 * s, -0.25 * s, -0.74 * s))], 0.085, hair, head, flat=c, steps=28)
    lock("wisp", [on_head(d, 0.12, -0.45, 0.9, 0.03), d["face_point"](0.03, 0.34, 0.05), d["face_point"](-0.055, 0.12, 0.035)], 0.055, hair, head, flat=c)
    # high ponytail with a long ribbon
    s = d["size"]
    knot = c + Vector((0, 0.27 * s, 0.56 * s))
    loft("tie", [((knot.x, knot.y - 0.030, knot.z - 0.030), 0.050, 0.044), ((knot.x, knot.y - 0.004, knot.z + 0.004), 0.058, 0.050), ((knot.x, knot.y + 0.012, knot.z + 0.034), 0.050, 0.044)], red, head)
    tail = joint("tail", tuple(knot), head)
    for i in range(9):
        a = -1.0 + 0.25 * i
        lift = 0.10 + 0.03 * math.cos(a * 1.5)
        lock("tail", [(0.02 * a, 0.0, 0.0), (0.09 * a, 0.11, lift), (0.15 * a, 0.23, 0.0), (0.16 * a, 0.25 + 0.02 * (i % 2), -0.28), (0.09 * a + 0.02, 0.20 + 0.03 * (i % 3), -0.60 - 0.06 * (i % 3))], 0.115, hair, tail, flat=(0, 0.05, -0.2), steps=30)
    ribbon = joint("ribbon", tuple(knot + Vector((0, 0.01, 0.01))), head)
    for sign in (1, -1):
        lock("bow", [(0, 0, 0), (sign * 0.075, -0.012, 0.075), (sign * 0.150, 0.0, 0.055), (sign * 0.125, 0.012, 0.0), (0.0, 0.0, 0.0)], 0.050, red, ribbon, thick=0.25, tip=0.6, flat=(0, 0.6, 0), steps=26)
        lock("ribbon", [(0, 0, 0), (sign * 0.10, 0.06, -0.06), (sign * 0.19, 0.12, -0.24), (sign * 0.17, 0.16, -0.46), (sign * 0.23, 0.13, -0.66)], 0.046, red, ribbon, thick=0.12, tip=0.75, flat=(0, -0.3, -0.3), steps=30)
    # black robe, stone-blue inner collar, leather belt
    skirt = robe(d, robe_black, trim=red, belt=leather, inner=blue, collar="cross", flare=0.62, folds=7, hem=0.10, waist=0.34)
    sleeves(d, robe_black, trim=leather, width=0.040)
    trousers(d, shade("trousers", srgb("#1B1A22"), 0.9), under_robe=True)
    hands(d)
    shoes(d, shade("boots", srgb("#1A171B"), 0.45), tall=0.10)
    z0, w = d["neck_z"] * 0.34, d["shoulder_width"]
    loft("buckle", [((0, -w * 1.03, z0 - 0.020), 0.020, 0.010), ((0, -w * 1.05, z0), 0.026, 0.012), ((0, -w * 1.03, z0 + 0.020), 0.020, 0.010)], gold, d["torso"])
    d["swinging"] = [(tail, 0.5), (ribbon, 1.0), (skirt, 0.1)]
    # the bronze lamp
    bronze, cold = shade("bronze", srgb("#6E8F5E"), 0.35, metallic=0.75), shade("lamp light", srgb("#D6F5E8"), 0.5, glow=5.0)
    lamp = joint("lamp", (0, -0.01, -0.060), d["hand_r"])
    ring = [(0.036 * math.cos(math.tau * i / 12), 0.0, -0.036 + 0.036 * math.sin(math.tau * i / 12)) for i in range(13)]
    lock("ring", ring, 0.012, gold, lamp, thick=1.0, tip=1.0, root=1.0, flat=(0, 1, 0), steps=40)
    loft("glow", [((0, 0, -0.205), 0.045, 0.045), ((0, 0, -0.150), 0.058, 0.058), ((0, 0, -0.100), 0.040, 0.040)], cold, lamp)
    loft("cap", [((0, 0, -0.118), 0.060, 0.060), ((0, 0, -0.104), 0.052, 0.052), ((0, 0, -0.084), 0.022, 0.022), ((0, 0, -0.070), 0.012, 0.012)], bronze, lamp)
    loft("base", [((0, 0, -0.222), 0.046, 0.046), ((0, 0, -0.208), 0.056, 0.056), ((0, 0, -0.196), 0.056, 0.056)], bronze, lamp)
    for i in range(6):
        a = math.tau * i / 6
        lock("rib", [(0.050 * math.cos(a), 0.050 * math.sin(a), -0.200), (0.066 * math.cos(a), 0.066 * math.sin(a), -0.155), (0.052 * math.cos(a), 0.052 * math.sin(a), -0.112)], 0.015, bronze, lamp, thick=0.7, tip=1.0, root=1.0, flat=(0, 0, -0.155), steps=10)
    shine = bpy.data.lights.new("lamp light", "POINT")
    shine.color, shine.energy, shine.shadow_soft_size = (0.74, 0.97, 0.90), 5.0, 0.05
    bulb = bpy.data.objects.new("lamp light", shine)
    bpy.context.scene.collection.objects.link(bulb)
    bulb.parent, bulb.location = lamp, (0, -0.10, -0.150)
    d["hanging"] = [(lamp, "r")]
    return d
