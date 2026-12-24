"""Builds catalog/families.json and catalog/item_attributes.csv from catalog/items.csv.

Proof that no attribute is wrong: every description is rebuilt from its attributes with the
family template and must equal the original text, character for character.
Run: uv run python tools/build_catalog.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "catalog"

LABELS = {
    "thread": "thread size", "length": "length", "finish": "finish or material", "size": "size",
    "material": "material", "color": "colour", "grit": "grit", "width": "width", "roll_length": "roll length",
    "dash": "dash size", "npt": "thread size", "barb": "hose size", "angle": "angle", "thickness": "thickness",
    "grade": "grade", "glove_size": "glove size", "vest_size": "vest size", "cut_level": "cut level",
    "lens": "lens colour", "pack": "pack size", "tpi": "teeth per inch", "for_material": "material to cut",
    "shape": "shape", "volume": "size", "wire": "wire size", "wire_type": "wire type", "rod_type": "rod type",
    "electrode": "electrode type", "spool": "spool size", "awg": "wire size", "stud": "stud size",
    "inner": "inside diameter", "outer": "outside diameter", "number": "number", "chain": "chain size",
    "belt": "belt number", "bore": "bore size", "seal": "seal", "pitch": "thread pitch", "flutes": "flutes",
    "shade": "shade", "strength": "strength", "head": "head", "cords": "corded or uncorded", "port": "port",
    "duty": "duty", "backing": "colour",
}

M = r"(?P<thread>M\d+)"
FIN = r"(?P<finish>zinc|stainless A2)"
def IN(name): return rf"(?P<{name}>(?:\d+-)?\d+(?:/\d+)?)"

# (family, label, template, regex)
RAW = [
    ("hex_bolt", "Hex bolt", "Hex bolt {thread} x {length} {finish}", rf"Hex bolt {M} x (?P<length>\d+) {FIN}"),
    ("hex_nut", "Hex nut", "Hex nut {thread} {finish}", rf"Hex nut {M} {FIN}"),
    ("flat_washer", "Flat washer", "Flat washer {thread} {finish}", rf"Flat washer {M} {FIN}"),
    ("split_lock_washer", "Split lock washer", "Split lock washer {thread} {finish}", rf"Split lock washer {M} {FIN}"),
    ("nylon_lock_nut", "Nylon insert lock nut", "Nylon insert lock nut {thread} {finish}", rf"Nylon insert lock nut {M} {FIN}"),
    ("socket_cap_screw", "Socket head cap screw", "Socket head cap screw {thread} x {length} {finish}", rf"Socket head cap screw {M} x (?P<length>\d+) (?P<finish>black oxide)"),
    ("self_drilling_screw", "Self-drilling screw", "Self-drilling screw #{number} x {length} in {head}", rf"Self-drilling screw #(?P<number>\d+) x {IN('length')} in (?P<head>hex washer head)"),
    ("carriage_bolt", "Carriage bolt", "Carriage bolt {thread} x {length} in {finish}", rf"Carriage bolt (?P<thread>\d/\d+-\d+) x {IN('length')} in {FIN}"),
    ("threaded_rod", "Threaded rod", "Threaded rod {thread} x {length} m {finish}", rf"Threaded rod {M} x (?P<length>\d+) m {FIN}"),
    ("wedge_anchor", "Wedge anchor", "Wedge anchor {size} x {length} in {finish}", rf"Wedge anchor {IN('size')} x {IN('length')} in {FIN}"),
    ("cotter_pin", "Cotter pin", "Cotter pin {size} x {length} in {finish}", rf"Cotter pin {IN('size')} x {IN('length')} in {FIN}"),
    ("blind_rivet", "Blind rivet", "Blind rivet {material} {size} x {length} in", rf"Blind rivet (?P<material>aluminum) {IN('size')} x {IN('length')} in"),
    ("compression_elbow", "Brass compression elbow", "Brass compression elbow {size} in", rf"Brass compression elbow {IN('size')} in"),
    ("compression_tee", "Brass compression tee", "Brass compression tee {size} in", rf"Brass compression tee {IN('size')} in"),
    ("compression_union", "Brass compression union", "Brass compression union {size} in", rf"Brass compression union {IN('size')} in"),
    ("compression_connector", "Brass compression connector", "Brass compression connector {size} in", rf"Brass compression connector {IN('size')} in"),
    ("pipe_nipple", "Brass pipe nipple", "Brass pipe nipple {size} in x {length} in", rf"Brass pipe nipple {IN('size')} in x {IN('length')} in"),
    ("jic_straight", "JIC adapter, male straight", "JIC hydraulic adapter male straight -{dash}", r"JIC hydraulic adapter male straight -(?P<dash>\d+)"),
    ("jic_elbow", "JIC adapter, male 90 degree elbow", "JIC hydraulic adapter male 90 deg elbow -{dash}", r"JIC hydraulic adapter male 90 deg elbow -(?P<dash>\d+)"),
    ("coupler_plug", "Pneumatic quick coupler plug", "Pneumatic quick coupler plug {size} in", rf"Pneumatic quick coupler plug {IN('size')} in"),
    ("coupler_socket", "Pneumatic quick coupler socket", "Pneumatic quick coupler socket {size} in", rf"Pneumatic quick coupler socket {IN('size')} in"),
    ("ball_valve", "Ball valve", "Ball valve {material} {size} in {port}", rf"Ball valve (?P<material>brass|stainless) {IN('size')} in (?P<port>full port)"),
    ("hose_clamp", "Worm drive hose clamp", "Hose clamp worm drive #{number} {material}", r"Hose clamp worm drive #(?P<number>\d+) (?P<material>stainless)"),
    ("hose_barb", "Brass hose barb", "Brass hose barb {barb} in x {npt} NPT", rf"Brass hose barb {IN('barb')} in x {IN('npt')} NPT"),
    ("grease_fitting", "Grease fitting", "Grease fitting {thread} {angle}", r"Grease fitting (?P<thread>1/4-28|1/8 NPT) (?P<angle>straight|45 deg|90 deg)"),
    ("pipe_plug", "Steel pipe plug", "Steel pipe plug {size} in NPT", rf"Steel pipe plug {IN('size')} in NPT"),
    ("flap_disc", "Flap disc", "Flap disc {size} in {grit} grit", rf"Flap disc {IN('size')} in (?P<grit>\d+) grit"),
    ("cutoff_wheel", "Cut-off wheel", "Cut-off wheel {size} x {thickness} in", rf"Cut-off wheel {IN('size')} x (?P<thickness>\.045) in"),
    ("chop_saw_wheel", "Chop saw cut-off wheel", "Cut-off wheel {size} x {thickness} in chop saw", rf"Cut-off wheel {IN('size')} x (?P<thickness>1/8) in chop saw"),
    ("grinding_wheel", "Grinding wheel", "Grinding wheel {size} x {thickness} in depressed center", rf"Grinding wheel {IN('size')} x {IN('thickness')} in depressed center"),
    ("sanding_belt", "Sanding belt", "Sanding belt {width} x {length} in {grit} grit", r"Sanding belt (?P<width>\d+) x (?P<length>\d+) in (?P<grit>\d+) grit"),
    ("sandpaper_sheet", "Sandpaper sheet", "Sandpaper sheet {width} x {length} in {grit} grit", r"Sandpaper sheet (?P<width>\d+) x (?P<length>\d+) in (?P<grit>\d+) grit"),
    ("wire_cup_brush", "Wire cup brush", "Wire cup brush {size} in knotted", rf"Wire cup brush {IN('size')} in knotted"),
    ("wire_wheel", "Wire wheel", "Wire wheel {size} in crimped", rf"Wire wheel {IN('size')} in crimped"),
    ("surface_disc", "Surface conditioning disc", "Surface conditioning disc {size} in {grit}", rf"Surface conditioning disc {IN('size')} in (?P<grit>coarse|medium)"),
    ("duct_tape", "Duct tape", "Duct tape {width} in x {roll_length} yd {color}", rf"Duct tape {IN('width')} in x (?P<roll_length>\d+) yd (?P<color>\w+)"),
    ("masking_tape", "Masking tape", "Masking tape {width} in x {roll_length} yd", rf"Masking tape {IN('width')} in x (?P<roll_length>\d+) yd"),
    ("electrical_tape", "Electrical tape", "Electrical tape {width} in {color}", rf"Electrical tape {IN('width')} in (?P<color>\w+)"),
    ("ptfe_tape", "PTFE thread seal tape", "PTFE thread seal tape {width} in", rf"PTFE thread seal tape {IN('width')} in"),
    ("packing_tape", "Packing tape", "Packing tape {width} in x {roll_length} yd {color}", rf"Packing tape {IN('width')} in x (?P<roll_length>\d+) yd (?P<color>\w+)"),
    ("foil_tape", "Aluminum foil tape", "Aluminum foil tape {width} in x {roll_length} yd", rf"Aluminum foil tape {IN('width')} in x (?P<roll_length>\d+) yd"),
    ("foam_tape", "Double-sided foam tape", "Double-sided foam tape {width} in", rf"Double-sided foam tape {IN('width')} in"),
    ("antislip_tape", "Anti-slip tape", "Anti-slip tape {width} in {color}", rf"Anti-slip tape {IN('width')} in (?P<color>\w+)"),
    ("nitrile_coated_gloves", "Nitrile coated work gloves", "Nitrile coated work gloves size {glove_size}", r"Nitrile coated work gloves size (?P<glove_size>\w+)"),
    ("leather_gloves", "Leather driver gloves", "Leather driver gloves size {glove_size}", r"Leather driver gloves size (?P<glove_size>\w+)"),
    ("cut_gloves", "Cut-resistant gloves", "Cut-resistant gloves {cut_level} size {glove_size}", r"Cut-resistant gloves (?P<cut_level>A\d) size (?P<glove_size>\w+)"),
    ("welding_gloves", "Welding gloves", "Welding gloves {length} in size {glove_size}", r"Welding gloves (?P<length>\d+) in size (?P<glove_size>\w+)"),
    ("knee_pads", "Knee pads", "Knee pads gel one size", r"Knee pads gel one size"),
    ("disposable_gloves", "Disposable nitrile gloves", "Disposable nitrile gloves size {glove_size} (box of {pack})", r"Disposable nitrile gloves size (?P<glove_size>\w+) \(box of (?P<pack>\d+)\)"),
    ("safety_glasses", "Safety glasses", "Safety glasses {lens} lens", r"Safety glasses (?P<lens>\w+) lens"),
    ("ear_plugs", "Ear plugs", "Ear plugs {cords} (box of {pack})", r"Ear plugs (?P<cords>corded|uncorded) \(box of (?P<pack>\d+)\)"),
    ("dust_mask", "Dust mask", "Dust mask {grade} (box of {pack})", r"Dust mask (?P<grade>N95) \(box of (?P<pack>\d+)\)"),
    ("hard_hat", "Hard hat", "Hard hat {color} ratchet", r"Hard hat (?P<color>\w+) ratchet"),
    ("hivis_vest", "Hi-vis safety vest", "Hi-vis safety vest size {vest_size}", r"Hi-vis safety vest size (?P<vest_size>\w+)"),
    ("face_shield", "Face shield", "Face shield clear with headgear", r"Face shield clear with headgear"),
    ("hss_drill", "HSS jobber drill bit", "HSS jobber drill bit {size} in", rf"HSS jobber drill bit {IN('size')} in"),
    ("cobalt_drill", "Cobalt drill bit", "Cobalt drill bit {size} in", rf"Cobalt drill bit {IN('size')} in"),
    ("spiral_tap", "Spiral point tap", "Spiral point tap {thread} x {pitch}", rf"Spiral point tap {M} x (?P<pitch>[\d.]+)"),
    ("end_mill", "Carbide end mill", "Carbide end mill {flutes} flute {size} in", rf"Carbide end mill (?P<flutes>\d) flute {IN('size')} in"),
    ("hole_saw", "Bi-metal hole saw", "Bi-metal hole saw {size} in", rf"Bi-metal hole saw {IN('size')} in"),
    ("hacksaw_blade", "Hacksaw blade", "Hacksaw blade {length} in {tpi} TPI", r"Hacksaw blade (?P<length>\d+) in (?P<tpi>\d+) TPI"),
    ("recip_blade", "Reciprocating saw blade", "Reciprocating saw blade {length} in {for_material}", r"Reciprocating saw blade (?P<length>\d+) in (?P<for_material>metal|wood)"),
    ("utility_blades", "Utility knife blades", "Utility knife blades (dispenser of {pack})", r"Utility knife blades \(dispenser of (?P<pack>\d+)\)"),
    ("step_drill", "Step drill bit", "Step drill bit {size} in", r"Step drill bit (?P<size>\d/\d to \d/\d) in"),
    ("carbide_burr", "Carbide burr", "Carbide burr {size} in {shape}", rf"Carbide burr {IN('size')} in (?P<shape>cylinder|ball|tree)"),
    ("penetrating_oil", "Penetrating oil", "Penetrating oil {volume} aerosol", r"Penetrating oil (?P<volume>\d+ oz) aerosol"),
    ("cutting_fluid", "Cutting fluid", "Cutting fluid {volume}", r"Cutting fluid (?P<volume>\d+ gal)"),
    ("lithium_grease", "Lithium grease cartridge", "Lithium grease cartridge {volume}", r"Lithium grease cartridge (?P<volume>\d+ oz)"),
    ("moly_grease", "Moly grease cartridge", "Moly grease cartridge {volume}", r"Moly grease cartridge (?P<volume>\d+ oz)"),
    ("brake_cleaner", "Brake parts cleaner", "Brake parts cleaner {volume} aerosol", r"Brake parts cleaner (?P<volume>\d+ oz) aerosol"),
    ("thread_locker", "Thread locker", "Thread locker {strength} {volume}", r"Thread locker (?P<strength>blue|red) (?P<volume>\d+ ml)"),
    ("anti_seize", "Anti-seize compound", "Anti-seize compound {volume}", r"Anti-seize compound (?P<volume>\d+ oz)"),
    ("silicone_sealant", "Silicone sealant", "Silicone sealant {color} {volume}", r"Silicone sealant (?P<color>\w+) (?P<volume>\d+ oz)"),
    ("contact_cleaner", "Contact cleaner", "Contact cleaner {volume} aerosol", r"Contact cleaner (?P<volume>\d+ oz) aerosol"),
    ("way_oil", "Way oil", "Way oil {volume}", r"Way oil (?P<volume>\d+ gal)"),
    ("hand_cleaner", "Pumice hand cleaner", "Pumice hand cleaner {volume}", r"Pumice hand cleaner (?P<volume>\d+ gal)"),
    ("marking_paint", "Marking paint", "Marking paint {color} {volume}", r"Marking paint (?P<color>\w+) (?P<volume>\d+ oz)"),
    ("cold_galv", "Cold galvanizing spray", "Cold galvanizing spray {volume}", r"Cold galvanizing spray (?P<volume>\d+ oz)"),
    ("epoxy", "Two-part epoxy", "Two-part epoxy {volume}", r"Two-part epoxy (?P<volume>\d+ ml)"),
    ("dry_film_lube", "Dry film lubricant", "Dry film lubricant {volume} aerosol", r"Dry film lubricant (?P<volume>\d+ oz) aerosol"),
    ("rust_inhibitor", "Rust inhibitor", "Rust inhibitor {volume} aerosol", r"Rust inhibitor (?P<volume>\d+ oz) aerosol"),
    ("mig_wire", "MIG wire", "MIG wire {wire_type} {wire} in {spool} spool", r"MIG wire (?P<wire_type>ER70S-6) (?P<wire>\.\d+) in (?P<spool>\d+ lb) spool"),
    ("stick_electrode", "Stick electrode", "Stick electrode {electrode} {size} in", rf"Stick electrode (?P<electrode>E\d+) {IN('size')} in"),
    ("tig_rod", "TIG rod", "TIG rod {rod_type} {size} in", rf"TIG rod (?P<rod_type>ER70S-2) {IN('size')} in"),
    ("mig_tip", "MIG contact tip", "MIG contact tip {wire} in", r"MIG contact tip (?P<wire>\.\d+) in"),
    ("mig_nozzle", "MIG nozzle", "MIG nozzle {size} in", rf"MIG nozzle {IN('size')} in"),
    ("welding_lens", "Welding lens", "Welding lens shade {shade}", r"Welding lens shade (?P<shade>\d+)"),
    ("chipping_hammer", "Chipping hammer", "Chipping hammer spring handle", r"Chipping hammer spring handle"),
    ("tip_cleaner", "Tip cleaner set", "Tip cleaner set", r"Tip cleaner set"),
    ("anti_spatter", "Anti-spatter spray", "Anti-spatter spray {volume}", r"Anti-spatter spray (?P<volume>\d+ oz)"),
    ("cable_tie", "Cable tie", "Cable tie {length} in {color} (bag of {pack})", r"Cable tie (?P<length>\d+) in (?P<color>black|natural) \(bag of (?P<pack>\d+)\)"),
    ("ring_terminal", "Ring terminal", "Ring terminal {awg} AWG {stud} (pack of {pack})", r"Ring terminal (?P<awg>\d+-\d+) AWG (?P<stud>#10|1/4 in) \(pack of (?P<pack>\d+)\)"),
    ("wire_connector", "Wire connector", "Wire connector {color} (box of {pack})", r"Wire connector (?P<color>\w+) \(box of (?P<pack>\d+)\)"),
    ("heat_shrink", "Heat shrink tubing", "Heat shrink tubing {size} in x {length} ft", rf"Heat shrink tubing {IN('size')} in x (?P<length>\d+) ft"),
    ("air_hose", "Rubber air hose", "Rubber air hose {inner} in ID", rf"Rubber air hose {IN('inner')} in ID"),
    ("pvc_tubing", "PVC clear tubing", "PVC clear tubing {inner} in ID", rf"PVC clear tubing {IN('inner')} in ID"),
    ("pu_tubing", "Polyurethane tubing", "Polyurethane tubing {outer} in OD {color}", rf"Polyurethane tubing {IN('outer')} in OD (?P<color>\w+)"),
    ("wire_rope", "Galvanized wire rope", "Wire rope galvanized {size} in", rf"Wire rope galvanized {IN('size')} in"),
    ("proof_chain", "Proof coil chain", "Proof coil chain grade {grade} {size} in", rf"Proof coil chain grade (?P<grade>\d+) {IN('size')} in"),
    ("hydraulic_hose", "Hydraulic hose", "Hydraulic hose {grade} {size} in", rf"Hydraulic hose (?P<grade>100R2) {IN('size')} in"),
    ("ball_bearing", "Ball bearing", "Ball bearing {number}-{seal}", r"Ball bearing (?P<number>\d+)-(?P<seal>2RS)"),
    ("v_belt", "V-belt", "V-belt {belt}", r"V-belt (?P<belt>A\d+)"),
    ("pillow_block", "Pillow block bearing", "Pillow block bearing {number}", r"Pillow block bearing (?P<number>UCP\d+)"),
    ("roller_chain", "Roller chain", "Roller chain #{chain} {length} ft box", r"Roller chain #(?P<chain>\d+) (?P<length>\d+) ft box"),
    ("chain_link", "Roller chain connecting link", "Roller chain connecting link #{chain}", r"Roller chain connecting link #(?P<chain>\d+)"),
    ("o_ring", "O-ring", "O-ring {material} dash {dash}", r"O-ring (?P<material>Buna-N) dash (?P<dash>\d+)"),
    ("shaft_collar", "Set screw shaft collar", "Shaft collar set screw {bore} in", rf"Shaft collar set screw {IN('bore')} in"),
    ("shop_rags", "Cotton shop rags", "Cotton shop rags {color}", r"Cotton shop rags (?P<color>white|mixed color)"),
    ("floor_sweep", "Floor sweep compound", "Floor sweep compound", r"Floor sweep compound"),
    ("oil_dry", "Oil-dry absorbent", "Oil-dry absorbent {pack} bag", r"Oil-dry absorbent (?P<pack>\d+ lb) bag"),
    ("trash_liner", "Trash liner", "Trash liner {volume} (box of {pack})", r"Trash liner (?P<volume>\d+ gal) \(box of (?P<pack>\d+)\)"),
    ("push_broom", "Push broom", "Push broom {width} in", r"Push broom (?P<width>\d+) in"),
    ("spray_bottle", "Spray bottle", "Spray bottle {volume}", r"Spray bottle (?P<volume>\d+ oz)"),
    ("steel_funnel", "Steel funnel", "Steel funnel {volume}", r"Steel funnel (?P<volume>\d+ qt)"),
    ("paint_marker", "Paint marker", "Paint marker {color}", r"Paint marker (?P<color>\w+)"),
]

# Dimensions a buyer must always give, although this small catalogue stocks one value only.
ALWAYS_ASK = {
    "welding_gloves": ["glove_size"], "chop_saw_wheel": ["size"], "wire_wheel": ["size"],
    "mig_tip": ["wire"], "mig_nozzle": ["size"], "welding_lens": ["shade"], "air_hose": ["inner"],
    "blind_rivet": ["size", "length"], "trash_liner": ["volume"], "push_broom": ["width"],
    "wire_connector": ["color"], "paint_marker": ["color"], "antislip_tape": ["width"],
    "foam_tape": ["width"], "foil_tape": ["width"], "coupler_plug": ["size"], "flap_disc": ["size"],
    "surface_disc": ["size"], "carbide_burr": ["size"], "hose_barb": ["npt"], "pipe_nipple": ["length"],
    "recip_blade": ["length"], "threaded_rod": ["length"], "cut_gloves": ["cut_level"],
    "hydraulic_hose": ["grade"], "ball_bearing": ["seal"],
}
# Values that follow from another attribute, so a buyer never has to give them.
FOLLOWS = {"ear_plugs": ["pack"], "spiral_tap": ["pitch"]}


def build() -> tuple[dict, list[dict]]:
    items = list(csv.DictReader((CATALOG / "items.csv").open(encoding="utf-8")))
    families: dict[str, dict] = {}
    rows: list[dict] = []
    for item in items:
        hits = []
        for key, label, template, pattern in RAW:
            m = re.fullmatch(pattern, item["description"])
            if m:
                attrs = m.groupdict()
                if template.format(**attrs) != item["description"]:
                    raise SystemExit(f"round trip failed: {item['item_id']}")
                hits.append((key, label, attrs))
        if len(hits) != 1:
            raise SystemExit(f"{item['item_id']} {item['description']}: {len(hits)} families")
        key, label, attrs = hits[0]
        fam = families.setdefault(key, {"label": label, "attributes": {}, "items": 0})
        fam["items"] += 1
        for name, value in attrs.items():
            fam["attributes"].setdefault(name, {"label": LABELS[name], "values": []})
            if value not in fam["attributes"][name]["values"]:
                fam["attributes"][name]["values"].append(value)
            rows.append({"item_id": item["item_id"], "family": key, "attribute": name, "value": value})
        if not attrs:
            rows.append({"item_id": item["item_id"], "family": key, "attribute": "", "value": ""})
    for key, fam in families.items():
        for name, attr in fam["attributes"].items():
            attr["must_be_written"] = name not in FOLLOWS.get(key, []) and (
                len(attr["values"]) > 1 or name in ALWAYS_ASK.get(key, []))
    seen: dict[tuple, str] = {}
    by_item: dict[str, list] = {}
    for r in rows:
        by_item.setdefault(r["item_id"], []).append((r["family"], r["attribute"], r["value"]))
    for item_id, sig in by_item.items():
        if seen.setdefault(tuple(sig), item_id) != item_id:
            raise SystemExit(f"{item_id} and {seen[tuple(sig)]} have the same attributes")
    return families, rows


def main() -> None:
    families, rows = build()
    (CATALOG / "families.json").write_text(json.dumps(families, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (CATALOG / "item_attributes.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["item_id", "family", "attribute", "value"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len({r['item_id'] for r in rows})} items, {len(families)} families, {len(rows)} attribute rows, round trip ok")


if __name__ == "__main__":
    main()
