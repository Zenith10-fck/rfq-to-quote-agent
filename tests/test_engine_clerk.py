"""What an experienced clerk reads without a doubt, and what they would still ask."""
import pytest
from engine_helpers import CATALOG, chosen, decide

SURE = {
    "IT-10001": ["zink hex bolt M6x20", "hex M6x20 zinc", "HHB M6 x 20 zinc", "hex bolt M6-1.0 x 20 zn pl", "hex bolt M6x1.0x20 zinc plt", "hex hd bolt M6 x 20mm lg zinc", "hex bolt M6 zinc 20 mm long"],
    "IT-10002": ["hex bolt M6x20 S.S.", "hex bolt M6x20 s.s", "hex bolt M6 x 20 T304", "hex bolt M6 x 20 type 304", "hex bolt, stainless stl, M6x20", "hex M6x20 18/8"],
    "IT-10017": ["nut, hex, M8 stainless", "hex nuts M8 304SS"], "IT-10034": ["washer, spring, M8", "washers, split lock M8"],
    "IT-10049": ["self drilling screw #12-14 x 1", "tek screws 12-14 x 1 in", "tek screw #12 x 1 HWH"], "IT-10048": ["tek screws #10-16 x 3/4"],
    "IT-10096": ["SAE 10 hose clamp", "clamp, hose, #10", "worm gear hose clamp size 10 SS"], "IT-10274": ["bearing, ball, 6206-2RS", "6206-2RS", "6206 2RS 30x62x16", "6206 2RS1"],
    "IT-10272": ["6204-2RS 20mm bore", "ball bearing 6204 sealed 20 mm bore", "6204-2RS 20 x 47 x 14"], "IT-10090": ['1/2 NPT ball valve brass', "valve, ball, brass, 1/2 NPT full port"],
    "IT-10101": ["hose barb 3/8 x 1/4 MNPT", "hose barb 3/8 x 1/4 male NPT", "brass barb 3/8 hose x 1/4 NPT"], "IT-10079": ['1/2 NPT x 2" brass nipple pipe'],
    "IT-10084": ["JIC elbow 90 3/8 JIC (-6)", "male JIC elbow 3/8 (-6)"], "IT-10067": ["compression 90 elbow brass 3/8", "3/8 compression elbow 90 deg"],
    "IT-10105": ["1/8 NPT str zerk", "zerk 1/8 npt str"], "IT-10115": ['cut-off wheel 4-1/2 x .045 x 7/8', "cutoff wheel 4.5 in 7/8 arbor"], "IT-10113": ["flap disc 4-1/2 x 7/8 60 grit"],
    "IT-10125": ["6x48x120 sanding belt", "sanding belt 6 x 48 x 120 grit", "belt, sanding, 6x48 120g"], "IT-10184": ["cobalt jobber length drill 1/4", "drill, cobalt, 1/4"],
    "IT-10265": ["hydraulic hose 100R2AT 1/4", "hydraulic hose SAE 100 R2 AT 1/4"], "IT-10215": ["black RTV", "RTV black 10 oz"], "IT-10214": ["clear silicone", "silicone caulk, clear"],
    "IT-10212": ["high strength red threadlocker", "threadlocker red high strength 50ml"], "IT-10211": ["medium strength blue threadlocker", "thread locker, blue"],
    "IT-10258": ["poly urethane tube 3/8 OD black", "poly-urethane tubing 3/8 black"], "IT-10295": ["oil-dri 40 lb", "oil dri absorbent"], "IT-10155": ["leather drivers gloves lge"],
    "IT-10165": ["clear lens safety glasses", "glasses, safety, clear"], "IT-10250": ["half inch rubber air hose", "air hose, rubber, 1/2 inch"], "IT-10179": ["quarter inch HSS drill bit"],
    "IT-10283": ["roller chain #40-1", "ANSI 40 roller chain"], "IT-10229": ["E6011 welding rods 1/8", "electrodes, 6011, 1/8"], "IT-10037": ["nut, nyloc, M10"],
    "IT-10134": ["tape, duct, silver"], "IT-10143": ["tape, teflon, 1/2"], "IT-10178": ["drill bit, HSS, 3/16"], "IT-10171": ["hat, hard, white"], "IT-10220": ["paint, marking, white"],
    "IT-10192": ["saw, hole, 1 in"], "IT-10297": ["broom, push, 24"], "IT-10287": ["o'ring 214", "o ring, buna, 214"], "IT-10137": ["tape, masking, 2 inch"],
}


def unit_for(item_id):
    item = CATALOG.items[item_id]
    words = {"EA": None, "RL": "rolls", "FT": "ft", "LB": "lb", "PR": "pr"}
    return next((w + "s" if w != "box" else "boxes" for w in ("box", "bag", "pack") if f"({w} of" in item.description or item.description.endswith(f" {w}")), words[item.base_uom])


def test_a_clerk_is_sure():
    missed = {}
    for item_id, texts in SURE.items():
        for text in texts:
            d = decide(text, "2", unit_for(item_id))
            if chosen(d) != item_id:
                missed[text] = (d.decision, d.sentence, d.unknown_words)
    assert missed == {}


@pytest.mark.parametrize("text", [
    "self drilling screw #10 x 3/4 zinc", "flap disc 4-1/2 60 grit zirconia", "o-ring 214 buna 70 durometer", "carbide burr 1/4 ball 1/4 shank", "cut-off wheel 4-1/2 x .045 x 5/8",
    "ball bearing 6204-2RS 25mm bore", "6204-2RS 25 x 52 x 15", "jic elbow 3/8 JIC (-8)", "tek screw #12-24 x 1", "hydraulic hose 100R2 2SN 1/4", "green high strength threadlocker",
    "blue threadlocker high strength", "high strength hex bolt M6x20 zinc", "hex set bolt M6x20 zinc", "cap screw M8x25", "hose barb 3/8 x 1/4 female NPT", "compression elbow 3/8 45 deg", "nut, wing, M8",
    "washer, fender, M8 stainless", "SAE 10 way oil", "roller chain #40-2", "silicone hose clear", "sanding belt 6x48x99", "ball valve 1/2 brass BSP", "duct tape silver 9 mil",
    "wire rope 3/16 7x19", "hex key M6", "nut hex flange M8 stainless", "bearing 6206-2RS C3", "chain #40 stainless", "tape, electrical, black, 33+", "threadlocker high strength",
])
def test_a_clerk_would_still_ask(text):
    for uom in (None, "ft", "rolls", "bottles"):
        assert decide(text, "2", uom).decision != "auto"


@pytest.mark.parametrize("item, uom, code", [
    ("safety glasses clear", "pr", "EA"), ("safety glasses clear", "pairs", "EA"), ("mig wire .035", "spools", "EA"), ("way oil", "gal", "EA"), ("cutting fluid 1 gal", "gallons", "EA"),
    ("hand cleaner 1 gal", "jugs", "EA"), ("sandpaper 80 grit", "sheets", "EA"), ("red threadlocker", "bottles", "EA"), ("tip cleaner set", "sets", "EA"), ("clear hose 3/4", "lin ft", "FT"),
    ("clear hose 3/4", "LF", "FT"), ("hex bolt M6x20 zinc", "pc(s)", "EA"), ("leather gloves L", "prs", "PR"), ("E6011 1/8 electrodes", "#", "LB"),
])
def test_units_a_clerk_understands(item, uom, code):
    d = decide(item, "3", uom)
    assert (d.decision, d.unit, d.options[0]["factor"]) == ("auto", code, 1), d.sentence


@pytest.mark.parametrize("item, uom", [("hex bolt M6x20 zinc", "pr"), ("anti-seize 8 oz", "gal"), ("mig tip .045", "spools"), ("wire rope 3/16", "spools"), ("silicone clear 10 oz tube", "gal"), ("paint marker white", "sets")])
def test_units_that_do_not_fit_are_asked(item, uom):
    assert "unit" in decide(item, "3", uom).ask_for or decide(item, "3", uom).decision == "choose"
