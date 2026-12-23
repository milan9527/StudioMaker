"""Poly Haven (CC0) assets for photorealistic shots.

  python fetch_3d_assets.py lock               refresh assets.json after editing the lists below
  python fetch_3d_assets.py download <dir>     fetch every locked file, verifying its checksum (Docker build)
"""
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "studiomaker" / "blender" / "assets.json"
API = "https://api.polyhaven.com"

HDRIS = """studio_small_08 studio_small_09 brown_photostudio_02 photo_studio_01 kloofendal_48d_partly_cloudy_puresky
belfast_sunset_puresky the_sky_is_on_fire spruit_sunrise meadow_2 autumn_park venice_sunset shanghai_bund
fireplace overcast_soil_puresky satara_night rogland_clear_night""".split()
TEXTURES = """wood_table_001 wood_table_worn dark_wood oak_veneer_01 wood_floor laminate_floor_02 weathered_planks
marble_01 granite_tile concrete_floor_worn_001 concrete_wall_003 painted_plaster_wall beige_wall_001 white_plaster_02
red_brick asphalt_02 large_grey_tiles fabric_pattern_07 brown_leather leather_white denmin_fabric_02 metal_plate
rusty_metal_02 rock_face_03 aerial_rocks_02 forest_leaves_02 forrest_ground_01 leafy_grass coast_sand_rocks_02
sand_01 snow_02 bark_brown_02 aerial_beach_01""".split()
MODELS = """ArmChair_01 mid_century_lounge_chair modern_arm_chair_01 sofa_02 sofa_03 modern_coffee_table_01
CoffeeTable_01 round_wooden_table_01 side_table_01 WoodenTable_01 small_wooden_table_01 WoodenChair_01 metal_stool_01
wooden_bookshelf_worn modern_wooden_cabinet throw_pillows_01 desk_lamp_arm_01 modern_ceiling_lamp_01 vintage_oil_lamp
wooden_lantern_01 brass_candleholders fancy_picture_frame_01 ornate_mirror_01 potted_plant_01 potted_plant_02
potted_plant_04 pachira_aquatica_01 ceramic_vase_01 ceramic_vase_03 brass_vase_01 antique_ceramic_vase_01
book_encyclopedia_set_01 mantel_clock_01 vintage_grandfather_clock_01 alarm_clock_01
digital_wrist_watch vintage_pocket_watch Camera_01 vintage_video_camera classic_laptop gamepad boombox
vintage_electric_kettle tea_set_01 jug_01 wooden_bowl_01 wooden_cutting_board brass_pan_01 pot_enamel_01 croissant
carrot_cake strawberry_chocolate_cake food_apple_01 food_pears_asian_01 food_pomegranate_01 food_lime_01 lemon bananas
wine_bottles_01 wine_barrel_01 wicker_basket_01 vintage_suitcase chess_set marble_bust_01 horse_statue_01
chinese_tea_table chinese_armchair chinese_screen_panels island_tree_01 fir_sapling quiver_tree_01 calathea_orbifolia_01
fern_02 shrub_02 grass_medium_01 grass_medium_02 flower_gazania dandelion_01 dead_tree_trunk
tree_stump_01 boulder_01 rock_07 rock_moss_set_01 namaqualand_boulder_02 
mountainside moon_rock_01 moon_rock_03 stone_fire_pit wooden_picnic_table painted_wooden_bench street_lamp_01
wooden_crate_01 treasure_chest dutch_ship_large_01 ship_pinnace modular_wooden_pier lifebuoy
seadogs_compass football ukulele_placeholder Ukulele_01 rubber_duck_toy""".replace("ukulele_placeholder ", "").split()


# Files that lay out several separate items side by side; kit.asset(name, variant=i) picks one of them
SETS = """bananas brass_candleholders calathea_orbifolia_01 dandelion_01 fern_02 fir_sapling flower_gazania football
grass_medium_01 grass_medium_02 pachira_aquatica_01 rock_moss_set_01 shrub_02 tea_set_01 throw_pillows_01
vintage_suitcase wine_bottles_01 book_encyclopedia_set_01""".split()


def get(url: str) -> bytes:
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cc0-asset-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def api(path: str):
    return json.loads(get(API + path))


def entry(item: dict, path: str) -> dict:
    return {"path": path, "url": item["url"], "size": item["size"], "md5": item["md5"]}


def lock_one(kind_name):
    kind, name = kind_name
    files, info = api("/files/" + name), api("/info/" + name)
    if kind == "hdris":
        return kind, name, {"tags": info["tags"][:6], "files": [entry(files["hdri"]["2k"]["hdr"], f"hdris/{name}.hdr")]}
    if kind == "textures":
        maps = {"diff": "Diffuse", "rough": "Rough", "disp": "Displacement"}
        found = {k: entry(files[v]["2k" if k == "diff" else "1k"]["jpg"], f"textures/{name}/{k}.jpg")
                 for k, v in maps.items() if v in files}
        return kind, name, {"tags": info["tags"][:6], "files": list(found.values())}
    if "gltf" not in files:
        raise SystemExit(f"{name} has no glTF version")
    gltf = files["gltf"]["1k"]["gltf"]
    listed = [entry(gltf, f"models/{name}/{name}.gltf")]
    listed += [entry(v, f"models/{name}/{k}") for k, v in gltf["include"].items()]
    size = [round(v / 1000, 2) for v in info.get("dimensions") or []]
    return kind, name, {"size_m": size, "tris": info.get("polycount"), "tags": info["tags"][:4],
                        "set": name in SETS, "files": listed}


def lock() -> None:
    wanted = [("hdris", n) for n in HDRIS] + [("textures", n) for n in TEXTURES] + [("models", n) for n in MODELS]
    out = {"hdris": {}, "textures": {}, "models": {}}
    with ThreadPoolExecutor(8) as pool:
        for kind, name, data in pool.map(lock_one, wanted):
            out[kind][name] = data
    LOCK.write_text(json.dumps(out, indent=1) + "\n")
    for kind, items in out.items():
        total = sum(f["size"] for i in items.values() for f in i["files"])
        print(kind, len(items), f"{total / 1e6:.0f} MB")


def fetch(item: dict, root: Path) -> None:
    path = root / item["path"]
    if path.exists() and path.stat().st_size == item["size"]:
        return
    data = get(urllib.parse.quote(item["url"], safe=":/"))
    if hashlib.md5(data).hexdigest() != item["md5"]:
        raise SystemExit(f"checksum mismatch: {item['url']}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def download(root: Path) -> None:
    items = [f for kind in json.loads(LOCK.read_text()).values() for i in kind.values() for f in i["files"]]
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda i: fetch(i, root), items))
    print(f"{len(items)} files, {sum(i['size'] for i in items) / 1e6:.0f} MB")


if __name__ == "__main__":
    lock() if sys.argv[1] == "lock" else download(Path(sys.argv[2]))
