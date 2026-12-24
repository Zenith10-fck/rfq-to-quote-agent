"""The trade words the engine knows. Data only, no logic.

Every phrase is lower case, singular, with spaces instead of hyphens. A phrase may belong to
several families. `words.py` adds plurals and allows the words in another order.
"""
from __future__ import annotations

from .regional_names import REGIONAL_NAMES

# Short forms of single words, replaced before anything is looked up.
SHORT_FORMS = {
    "blt": "bolt", "blts": "bolt", "hx": "hex", "hexagon": "hex", "hexagonal": "hex", "hxhd": "hex",
    "wshr": "washer", "wshrs": "washer", "wsh": "washer", "washr": "washer", "scr": "screw", "scrw": "screw",
    "scrws": "screw", "skt": "socket", "sckt": "socket", "soc": "socket", "hd": "head", "comp": "compression",
    "cmp": "compression", "compr": "compression", "ftg": "fitting", "ftgs": "fitting", "fttg": "fitting", "fitg": "fitting",
    "vlv": "valve", "vlvs": "valve", "vv": "valve", "brg": "bearing", "brgs": "bearing", "brng": "bearing", "glv": "glove",
    "glvs": "glove", "gluv": "glove", "elec": "electrical", "alum": "aluminum", "aluminium": "aluminum", "alu": "aluminum",
    "lvl": "level", "conn": "connector", "connectr": "connector", "adptr": "adapter", "adaptor": "adapter", "adpt": "adapter",
    "nipl": "nipple", "cplr": "coupler", "cplrs": "coupler", "disp": "disposable", "sz": "size", "whl": "wheel",
    "whls": "wheel", "dbl": "double", "hyd": "hydraulic", "hydr": "hydraulic", "pneu": "pneumatic", "blk": "black",
    "bk": "black", "wht": "white", "yel": "yellow", "ylw": "yellow", "grn": "green", "gry": "grey", "gray": "grey",
    "org": "orange", "slvr": "silver", "trnsprnt": "transparent", "stl": "steel", "brs": "brass", "polyurethan": "polyurethane",
    "stnls": "stainless", "stnless": "stainless", "sst": "stainless", "inox": "stainless",
    "ss": "stainless", "galvanised": "galvanized", "galv": "galvanized", "galvd": "galvanized", "galvanising": "galvanizing", "colour": "color",
    "colours": "color", "colored": "color", "coloured": "color", "ctr": "center", "centre": "center", "insul": "insulated", "med": "medium", "sm": "small",
    "lrg": "large", "recip": "reciprocating", "lube": "lubricant",
    "nylok": "nyloc", "nylock": "nyloc", "nyloc": "nyloc", "elbw": "elbow", "ell": "elbow", "thrd": "threaded",
    "thd": "threaded", "thded": "threaded", "w": "with", "wd": "wood", "mtl": "metal", "assy": "assembly", "resist": "resistant",
    "lok": "lock", "drl": "drill", "tpe": "tape", "grs": "grease", "hse": "hose", "clmp": "clamp", "tbg": "tubing", "tubin": "tubing",
    "zink": "zinc", "disk": "disc", "znk": "zinc", "znc": "zinc", "pltd": "plated", "plt": "plated", "lge": "large", "str": "straight", "cond": "conditioning", "crg": "carriage", "carr": "carriage",
}

# Two letters fit too many words. These are the only ones for which the AI's full word is accepted.
TWO_LETTER_FORMS = {"hv": "hivis hiviz highvis highviz highvisibility", "qc": "quickconnect quickcoupler quickcoupling quickcouplers"}

# Trade words that change a product and that we do not sell in that form. A short word that may stand for one stays a question.
OTHER_TRADE_WORDS = set("""
flange flanged carbide polyethylene polypropylene polyester polycarbonate latex vinyl nylon bronze copper brass aluminum titanium tungsten ceramic plastic rubber neoprene silicone
fiberglass teflon acetal fender jam coupling castle wing dome square slotted left metric imperial forged flared
""".split())

# family -> names a buyer uses for it. A name alone is enough to know the family.
FAMILY_NAMES = {
    "hex_bolt": "hex bolt|hex cap screw|hex head bolt|hex head cap screw|hhcs|hex screw|hex head screw|hexbolt|hhb|hcs",
    "hex_nut": "hex nut|full nut|finished hex nut|hex full nut|hexnut",
    "flat_washer": "flat washer|plain washer|form a washer|round washer|flatwasher",
    "split_lock_washer": "split lock washer|lock washer|spring washer|split washer|spring lock washer|lockwasher|split ring washer|"
                         "helical spring washer",
    "nylon_lock_nut": "nylon insert lock nut|nylon lock nut|lock nut|locknut|nyloc|nyloc nut|nyloc lock nut|nylon insert nut|"
                      "nylon insert hex nut|nylon insert hex lock nut|hex lock nut|hex nyloc nut|hex nylon lock nut|insert lock nut|"
                      "nylon nut|self locking nut|elastic stop nut",
    "socket_cap_screw": "socket head cap screw|socket cap screw|socket screw|shcs|allen bolt|allen screw|allen head bolt|"
                        "allen head screw|allen cap screw|allen head cap screw|cap head|cap head screw|cap head bolt|cap head socket screw|"
                        "hex socket cap screw|hex socket head cap screw|hex socket screw|socket head screw|socket head bolt|socket bolt|"
                        "socket cap head screw|socket cap|cap head allen screw|cap head allen bolt",
    "self_drilling_screw": "self drilling screw|self driller|tek screw|teks screw|tek|self drill screw|self drilling tek screw|"
                           "self drilling tapping screw|self drilling metal screw|drill point screw|sds screw",
    "carriage_bolt": "carriage bolt|coach bolt|cup square bolt|carriage head bolt|cup head bolt|carriage screw",
    "threaded_rod": "threaded rod|all thread|allthread|all thread rod|threaded bar|studding|thread rod|screwed rod|ready rod|"
                    "threaded stud bar|allthread rod",
    "wedge_anchor": "wedge anchor|expansion anchor|wedge type anchor|concrete wedge anchor|wedge expansion anchor|"
                    "stud anchor|wedge anchor bolt|through bolt anchor",
    "cotter_pin": "cotter pin|split pin|split cotter pin|cotter|cotter key",
    "blind_rivet": "blind rivet|pop rivet|poprivet",
    "compression_elbow": "compression elbow|elbow compression fitting|compression fitting elbow|elbow compression|compression 90 elbow",
    "compression_tee": "compression tee|tee compression fitting|compression fitting tee|tee compression|compression union tee|compression t",
    "compression_union": "compression union|union compression fitting|compression fitting union|union compression|compression union fitting",
    "compression_connector": "compression connector|connector compression fitting|compression fitting connector|"
                             "connector compression|compression straight connector",
    "pipe_nipple": "pipe nipple|brass pipe nipple|brass nipple|threaded nipple",
    "jic_straight": "jic adapter male straight|male jic straight|jic straight|jic straight adapter|jic straight fitting|"
                    "straight jic adapter|straight jic fitting|straight jic|jic male straight|jic male straight adapter|"
                    "jic hydraulic adapter male straight|jic male straight fitting|male straight jic adapter",
    "jic_elbow": "jic elbow|jic elbow fitting|jic elbow adapter|elbow jic|elbow jic adapter|jic male elbow|male jic elbow|"
                 "male elbow jic|elbow jic fitting",
    "coupler_plug": "coupler plug|quick coupler plug|air plug|quick connect plug|quick disconnect plug|air coupler plug|"
                    "air line plug|air hose plug|pneumatic plug|coupling plug|quick coupling plug|air fitting plug|pneumatic coupler plug",
    "coupler_socket": "coupler socket|quick coupler socket|air socket|quick connect socket|quick disconnect socket|"
                      "air coupler socket|air line socket|pneumatic socket|coupling socket|quick coupling socket|"
                      "pneumatic coupler socket|coupler body|quick coupler body|air coupler body",
    "ball_valve": "ball valve|ballvalve",
    "hose_clamp": "hose clamp|worm drive hose clamp|worm drive clamp|worm gear clamp|worm gear hose clamp|jubilee clip|"
                  "hose clip|worm clamp|jubilee clamp|worm drive clip|gear clamp",
    "hose_barb": "hose barb|barb|barb fitting|barbed fitting|hose barb fitting|barbed hose fitting|hose tail|hosetail|barb hose fitting|"
                 "hosebarb|barb adapter|hose barb adapter",
    "grease_fitting": "grease fitting|grease nipple|zerk|zerk fitting|grease zerk|lube nipple|alemite fitting|lubricant fitting|"
                      "zerk nipple|lubrication fitting|lubrication nipple",
    "pipe_plug": "pipe plug|steel pipe plug|threaded pipe plug|npt plug|threaded plug",
    "flap_disc": "flap disc|flap disk|flap wheel disc|sanding flap disc|flapdisc|flapper disc|flapper wheel|abrasive flap disc",
    "cutoff_wheel": "thin cutting disc|thin cut off wheel|slitting disc|metal cutting disc|angle grinder cutting disc|"
                    "angle grinder cut off wheel",
    "chop_saw_wheel": "chop saw wheel|chop saw blade|chop saw cut off wheel|chop saw cutoff wheel|chop saw disc|chopsaw wheel|"
                      "chopsaw blade|abrasive chop saw wheel|cut off saw wheel|cutoff saw blade|abrasive chop saw blade|"
                      "chop saw cutting disc|chop saw cutting wheel|chopsaw disc",
    "grinding_wheel": "grinding wheel|grinding disc|grinder wheel|grinder disc|grinding disk|depressed center wheel|"
                      "depressed center grinding wheel|depressed center grinding disc|depressed center disc|grind wheel|grind disc|"
                      "metal grinding disc|angle grinder wheel",
    "sanding_belt": "sanding belt|sander belt|abrasive belt|sand belt|belt sander belt|linishing belt|sandpaper belt|grinding belt|"
                    "abrasive sanding belt|linisher belt",
    "sandpaper_sheet": "sandpaper|sandpaper sheet|sanding sheet|abrasive sheet|sand paper|sand paper sheet|emery sheet|abrasive paper|"
                       "sheet sandpaper|emery paper|sheet of sandpaper",
    "wire_cup_brush": "wire cup brush|cup brush|wire cup|knotted cup brush|cup wire brush|twist knot cup brush|knot cup brush",
    "wire_wheel": "wire wheel|wire wheel brush|wire brush wheel|bench grinder wire wheel|wheel brush|wire brush wheel",
    "surface_disc": "surface conditioning disc|surface conditioning disk|surface prep disc|conditioning disc|surface disc|"
                    "surface conditioning pad|non woven disc",
    "duct_tape": "duct tape|duck tape|ducting tape|cloth duct tape|ductape|gaffer duct tape",
    "masking_tape": "masking tape|painters masking tape|masking paper tape|crepe masking tape",
    "electrical_tape": "electrical tape|electric tape|insulation tape|insulating tape|pvc electrical tape|electricians tape|"
                       "electrician tape|vinyl electrical tape|pvc insulation tape|pvc insulating tape",
    "ptfe_tape": "ptfe tape|teflon tape|thread seal tape|thread sealing tape|plumbers tape|plumber tape|pipe thread tape|"
                 "ptfe thread seal tape|thread tape|ptfe thread tape|teflon thread tape|ptfe seal tape|pipe tape|teflon thread seal tape",
    "packing_tape": "packing tape|carton sealing tape|box tape|packaging tape|box sealing tape|parcel tape|shipping tape|carton tape",
    "foil_tape": "foil tape|aluminum foil tape|hvac foil tape|aluminum tape|hvac tape|foil hvac tape",
    "foam_tape": "foam tape|double sided foam tape|double sided tape foam|foam mounting tape|mounting tape|double stick foam tape|"
                 "double sided mounting tape|double sided foam mounting tape|two sided foam tape",
    "antislip_tape": "anti slip tape|non slip tape|grip tape|non skid tape|anti skid tape|antislip tape|nonslip tape|nonskid tape|"
                     "stair tread tape|safety grip tape|anti slip grip tape",
    "nitrile_coated_gloves": "nitrile coated glove|nitrile coated work glove|nitrile dipped glove|nitrile palm glove|"
                             "nitrile palm coated glove|coated work glove|nitrile work glove|nitrile dipped work glove|coated glove|"
                             "nitrile coated|palm coated glove|dipped work glove",
    "leather_gloves": "leather driver glove|leather glove|driver glove|drivers glove|leather drivers glove|leather work glove|"
                      "leather driving glove|leather driver|leather driver work glove|driving glove",
    "cut_gloves": "cut resistant glove|cut glove|cut proof glove|cut level glove|cut resistant work glove|anti cut glove|"
                  "cut protection glove|ansi cut glove|cut res glove|cut resistance glove|cutresistant glove",
    "welding_gloves": "welding glove|welder glove|welders glove|welding gauntlet|mig welding glove|stick welding glove|"
                      "leather welding glove|welding gauntlet glove|weld glove",
    "knee_pads": "knee pad|kneepad|gel knee pad|knee protector|gel kneepad",
    "disposable_gloves": "disposable nitrile glove|disposable glove|nitrile disposable glove|nitrile exam glove|exam glove|"
                         "examination glove|nitrile examination glove|single use nitrile glove|single use glove|"
                         "disposable nitrile exam glove",
    "safety_glasses": "safety glass|safety glasses|safety spectacle|eye protection glass|safety specs|safety eyewear|protective glasses|"
                      "safety glasses lens|protective eyewear",
    "ear_plugs": "ear plug|earplug|foam ear plug|foam earplug|hearing protection plug|disposable ear plug",
    "dust_mask": "dust mask|n95 mask|n95 respirator|n95 dust mask|n95|particulate respirator|n95 particulate respirator|dustmask|"
                 "disposable dust mask|n95 disposable respirator|particulate mask|n95 particulate mask",
    "hard_hat": "hard hat|hardhat|safety helmet|ratchet hard hat|construction helmet|safety hard hat|ratchet hardhat",
    "hivis_vest": "hi vis vest|hi vis safety vest|high visibility vest|safety vest|high vis vest|hi viz vest|high viz vest|"
                  "reflective vest|high visibility safety vest|hivis vest|hi viz safety vest|reflective safety vest|hiviz vest|"
                  "high vis safety vest|hi vis waistcoat|visibility vest|traffic vest",
    "face_shield": "face shield|faceshield|full face shield|clear face shield|face visor|grinding visor|safety face shield",
    "hss_drill": "hss jobber drill bit|hss drill bit|hss drill|jobber drill|jobber drill bit|hss jobber drill|hss bit|jobber bit|"
                 "high speed steel drill bit|high speed steel drill|hss twist drill|jobber length drill bit|jobber length drill|"
                 "hss twist drill bit|high speed drill bit|hss jobber bit|hss jobber length drill bit|hss jobber|jobber twist drill",
    "cobalt_drill": "cobalt drill bit|cobalt jobber length drill|cobalt jobber length drill bit|cobalt jobber length|cobalt drill|cobalt bit|cobalt jobber drill|cobalt jobber drill bit|cobalt twist drill|"
                    "cobalt twist drill bit|cobalt jobber bit|cobalt jobber",
    "spiral_tap": "spiral point tap|gun tap|spiral pointed tap|spiral pt tap|spiral point machine tap",
    "end_mill": "end mill|endmill|carbide end mill|solid carbide end mill|carbide endmill|end mill cutter|solid carbide endmill",
    "hole_saw": "hole saw|holesaw|bi metal hole saw|bimetal hole saw|hole cutter|bi metal holesaw|bimetal holesaw|hole saw cutter",
    "hacksaw_blade": "hacksaw blade|hack saw blade|hand hacksaw blade|blade for hacksaw",
    "recip_blade": "reciprocating saw blade|reciprocating blade|sawzall blade|sabre saw blade|saber saw blade|recipsaw blade",
    "utility_blades": "utility knife blade|utility blade|box cutter blade|stanley knife blade|stanley blade|"
                      "utility knife replacement blade|knife blade|replacement utility blade",
    "step_drill": "step drill bit|step drill|step bit|unibit|stepped drill bit|stepped drill|cone drill bit|step cone drill",
    "carbide_burr": "carbide burr|rotary burr|burr|carbide bur|tungsten carbide burr|carbide rotary burr|die grinder burr|bur|"
                    "rotary file|carbide rotary file",
    "penetrating_oil": "penetrating oil|penetrating lubricant|penetrating spray|penetrating fluid|penetrant oil|release oil|"
                       "rust penetrant|penetrating oil spray",
    "cutting_fluid": "cutting fluid|cutting oil|tapping fluid|cutting coolant|cutting lubricant|metal cutting fluid|threaded cutting oil",
    "lithium_grease": "lithium grease|lithium grease cartridge|lithium grease tube|lithium cartridge",
    "moly_grease": "moly grease|moly grease cartridge|molybdenum grease|moly cartridge|molybdenum disulfide grease|"
                   "molybdenum disulphide grease|moly grease tube",
    "brake_cleaner": "brake cleaner|brake parts cleaner|brake clean|brake part cleaner|brakleen|brake cleaner spray|brake cleaning spray",
    "thread_locker": "thread locker|threadlocker|thread lock|threadlock|thread locking compound|thread lock adhesive|"
                     "thread locking adhesive|thread locking fluid|threadlocking compound|thread locker adhesive|threadlocker adhesive",
    "anti_seize": "anti seize|antiseize|anti seize compound|never seize|anti seize lubricant|antiseize compound|anti seize paste|"
                  "antiseize lubricant|anti sieze",
    "silicone_sealant": "silicone sealant|rtv|silicone caulk|rtv silicone|silicone sealer|silicone rtv|rtv sealant|silicone rtv sealant|"
                        "silicon sealant|silicon caulk|rtv silicone sealant|silicone caulking",
    "contact_cleaner": "contact cleaner|electrical contact cleaner|electronic contact cleaner|electronics cleaner|"
                       "electric contact cleaner|switch cleaner|contact cleaner spray|electrical contact spray",
    "way_oil": "way oil|slideway oil|slide way oil|waylube|way lubricant|machine way oil|way lube",
    "hand_cleaner": "hand cleaner|pumice hand cleaner|pumice soap|hand soap pumice|pumice hand soap|pumice cleaner|mechanics hand cleaner|"
                    "mechanic hand cleaner|mechanics soap|pumice hand wash",
    "marking_paint": "marking paint|line marking paint|marking spray paint|marker paint|marking spray|upside down marking paint|"
                     "inverted marking paint|line marker paint|survey marking paint|ground marking paint|line marking spray",
    "cold_galv": "cold galvanizing spray|cold galvanizing compound|cold galvanizing|cold galvanizing paint|cold galvanized spray|"
                 "zinc spray|zinc rich spray|zinc rich paint|galvanizing spray|cold galvanized|cold galvanizing compound spray|"
                 "galvanized spray|cold galvanising spray|zinc galvanizing spray",
    "epoxy": "two part epoxy|epoxy|epoxy adhesive|two part epoxy adhesive|epoxy glue|epoxy resin adhesive|"
             "2 part epoxy adhesive|two part epoxy glue|dual cartridge epoxy|two component epoxy",
    "dry_film_lube": "dry film lubricant|dry lubricant|dry film|dry film lubricant spray|dry graphite film lubricant|dry film spray|"
                     "dry lubricant spray",
    "rust_inhibitor": "rust inhibitor|rust preventative|rust preventive|corrosion inhibitor|rust preventer|rust protection spray|"
                      "corrosion inhibitor spray|rust inhibitor spray|anti rust spray|rust preventive spray|rust prevention spray",
    "mig_wire": "mig wire|mig welding wire|gmaw wire|solid mig wire|mig solid wire|mig wire spool|mig filler wire|"
                "mild steel mig wire|spool of mig wire|mig welding wire spool",
    "stick_electrode": "stick electrode|stick rod|smaw electrode|arc rod|welding electrode|stick welding rod|"
                       "arc welding rod|arc electrode|stick welding electrode|smaw rod|arc welding electrode|welding stick",
    "tig_rod": "tig rod|tig wire|tig filler rod|tig filler|tig welding rod|tig filler wire|gtaw rod|tig filler metal|gtaw filler rod",
    "mig_tip": "contact tip|mig contact tip|mig tip|mig gun tip|welding contact tip|mig gun contact tip|mig welding tip",
    "mig_nozzle": "mig nozzle|mig gun nozzle|mig gas nozzle|mig shroud|welding nozzle|mig torch nozzle|mig welding nozzle",
    "welding_lens": "welding lens|welding filter lens|welding filter plate|weld lens|welding helmet lens|welding shade|"
                    "welding shade lens|welding filter|welding hood lens|welding filter glass",
    "chipping_hammer": "chipping hammer|chip hammer|slag hammer|welding hammer|weld chipping hammer|welders chipping hammer|"
                       "welding chipping hammer",
    "tip_cleaner": "tip cleaner|tip cleaner set|torch tip cleaner|torch tip cleaner set|tip cleaning set|welding tip cleaner|"
                   "tip cleaner kit|tip cleaning kit",
    "anti_spatter": "anti spatter|anti spatter spray|antispatter|antispatter spray|weld spatter spray|welding anti spatter spray|"
                    "anti spatter compound spray|weld anti spatter|nozzle spatter spray|welding anti spatter",
    "cable_tie": "cable tie|zip tie|tie wrap|nylon cable tie|nylon tie|cable tie wrap|ty rap|tywrap|tyrap|nylon zip tie|ziptie|"
                 "cable zip tie|plastic zip tie|plastic cable tie",
    "ring_terminal": "ring terminal|ring lug|ring tongue terminal|crimp ring terminal|ring crimp terminal|ring connector|eyelet terminal|"
                     "ring tongue|ring crimp|ring term",
    "wire_connector": "wire connector|wire nut|twist on wire connector|wirenut|twist on connector|marrette|wire twist connector|"
                      "twist on wire nut|screw on wire connector",
    "heat_shrink": "heat shrink|heat shrink tubing|shrink tube|heat shrink tube|heat shrink sleeve|shrink tubing|heatshrink|"
                   "heatshrink tubing|heat shrink sleeving|heat shrinkable tubing|heat shrink wrap tubing",
    "air_hose": "air hose|rubber air hose|compressor hose|compressed air hose|air line hose|pneumatic hose|air compressor hose|"
                "rubber hose air|shop air hose",
    "pvc_tubing": "pvc clear tubing|clear pvc tubing|clear tubing|clear hose|clear tube|vinyl tube|vinyl tubing|clear vinyl tubing|"
                  "clear vinyl tube|clear pvc hose|pvc tubing|pvc tube|clear pvc tube|clear vinyl hose|pvc clear hose|pvc clear tube|"
                  "transparent tubing|transparent hose|vinyl hose|clear plastic tubing|clear flexible tubing|pvc hose",
    "pu_tubing": "polyurethane tubing|polyurethane tube|pu tubing|pu tube|polyurethane hose|pu hose|poly urethane tubing|"
                 "polyurethane air tubing|urethane tubing|pu air tubing|urethane tube|pu air hose",
    "wire_rope": "wire rope|steel cable|aircraft cable|galvanized cable|galvanized aircraft cable|galvanized wire cable|"
                 "steel wire rope|galvanized steel cable|steel wire cable",
    "proof_chain": "proof coil chain|proof coil|proof chain|coil chain|proof coil steel chain",
    "hydraulic_hose": "hydraulic hose|hydraulic line hose|hyd hose|high pressure hydraulic hose|hydraulic hose line",
    "ball_bearing": "ball bearing|deep groove ball bearing|deep groove bearing|radial ball bearing|radial bearing|"
                    "deep groove radial ball bearing",
    "v_belt": "v belt|vee belt|vbelt|a section belt|a section v belt|drive belt v|v drive belt|classical v belt|fan belt v",
    "pillow_block": "pillow block bearing|pillow block|plummer block|mounted bearing|pillowblock|pillow block unit|"
                    "pillow block bearing unit|pillow block mounted bearing|plummer block bearing",
    "roller_chain": "roller chain|drive chain|single strand roller chain|ansi roller chain|transmission chain|roller drive chain|"
                    "ansi chain",
    "chain_link": "roller chain connecting link|connecting link|master link|chain connecting link|chain link|roller chain master link|"
                  "chain master link|connector link|roller chain connector link|roller chain link|connecting link roller chain|"
                  "chain joining link|joining link|link for roller chain|connecting link for roller chain|master link for roller chain",
    "o_ring": "o ring|oring|o ring seal|rubber o ring",
    "shaft_collar": "shaft collar|set screw collar|set screw shaft collar|shaft set collar|set collar|locking collar|"
                    "shaft collar set screw|collar set screw|setscrew shaft collar|shaft collar with set screw|lock collar",
    "shop_rags": "shop rag|cotton shop rag|cotton rag|wiping rag|cleaning rag|wiper rag|rag|bag of rag|t shirt rag|wiping cloth rag",
    "floor_sweep": "floor sweep|floor sweep compound|sweeping compound|floor sweeping compound|sweep compound|floor sweeping",
    "oil_dry": "oil dry|oil dry absorbent|oil absorbent|floor dry|oil absorbent granules|absorbent granules|oildry|oil absorbent clay|"
               "granular absorbent|spill absorbent|clay absorbent|kitty litter absorbent",
    "trash_liner": "trash liner|trash bag|garbage bag|can liner|trash can liner|bin liner|bin bag|garbage can liner|rubbish bag|"
                   "refuse sack|garbage liner|refuse bag",
    "push_broom": "push broom|floor broom|shop broom|warehouse broom|broom push|floor brush broom",
    "spray_bottle": "spray bottle|trigger spray bottle|trigger bottle|trigger sprayer bottle|spray bottle with trigger|"
                    "sprayer bottle|bottle with trigger sprayer",
    "steel_funnel": "steel funnel|funnel|metal funnel",
    "paint_marker": "paint marker|paint pen|marker pen paint|paint marking pen|paint stick marker|paint marker pen",
}

ALL_NAMES = {family: f"{names}|{REGIONAL_NAMES[family]}" for family, names in FAMILY_NAMES.items()}

# Words of the contract that fit several families.
SHARED_NAMES = {
    "nut": "hex_nut nylon_lock_nut",
    "washer": "flat_washer split_lock_washer",
    "bolt": "hex_bolt carriage_bolt",
    "drill": "hss_drill cobalt_drill",
    "drill bit": "hss_drill cobalt_drill",
    "twist drill": "hss_drill cobalt_drill",
    "twist drill bit": "hss_drill cobalt_drill",
    "compression fitting": "compression_elbow compression_tee compression_union compression_connector",
    "compression": "compression_elbow compression_tee compression_union compression_connector",
    "brass compression fitting": "compression_elbow compression_tee compression_union compression_connector",
    "jic adapter": "jic_straight jic_elbow",
    "jic fitting": "jic_straight jic_elbow",
    "jic": "jic_straight jic_elbow",
    "jic hydraulic adapter": "jic_straight jic_elbow",
    "jic hydraulic fitting": "jic_straight jic_elbow",
    "hydraulic adapter": "jic_straight jic_elbow",
    "quick coupler": "coupler_plug coupler_socket",
    "air coupler": "coupler_plug coupler_socket",
    "pneumatic quick coupler": "coupler_plug coupler_socket",
    "pneumatic coupler": "coupler_plug coupler_socket",
    "quick connect coupler": "coupler_plug coupler_socket",
    "quick disconnect coupler": "coupler_plug coupler_socket",
    "quick coupling": "coupler_plug coupler_socket",
    "air quick coupler": "coupler_plug coupler_socket",
    "glove": "nitrile_coated_gloves leather_gloves cut_gloves welding_gloves disposable_gloves",
    "work glove": "nitrile_coated_gloves leather_gloves cut_gloves",
    "nitrile glove": "nitrile_coated_gloves disposable_gloves",
    "tape": "duct_tape masking_tape electrical_tape ptfe_tape packing_tape foil_tape foam_tape antislip_tape",
    "tubing": "pvc_tubing pu_tubing",
    "tube": "pvc_tubing pu_tubing",
    "bearing": "ball_bearing pillow_block",
    "grease": "lithium_grease moly_grease",
    "grease cartridge": "lithium_grease moly_grease",
    "chain": "roller_chain proof_chain",
    "cut off wheel": "cutoff_wheel chop_saw_wheel",
    "cutoff wheel": "cutoff_wheel chop_saw_wheel",
    "cut off disc": "cutoff_wheel chop_saw_wheel",
    "cutoff disc": "cutoff_wheel chop_saw_wheel",
    "cutting disc": "cutoff_wheel chop_saw_wheel",
    "cutting wheel": "cutoff_wheel chop_saw_wheel",
    "cutoff disk": "cutoff_wheel chop_saw_wheel",
    "cut off disk": "cutoff_wheel chop_saw_wheel",
    "cutting disk": "cutoff_wheel chop_saw_wheel",
    "cut wheel": "cutoff_wheel chop_saw_wheel",
    "cut disc": "cutoff_wheel chop_saw_wheel",
    "welding rod": "stick_electrode tig_rod", "weld rod": "stick_electrode tig_rod",
    "hose": "air_hose hydraulic_hose pvc_tubing",
    "tubing plastic": "pvc_tubing pu_tubing", "flexible tubing": "pvc_tubing pu_tubing", "welding electrode rod": "stick_electrode tig_rod",
    "safety glove": "nitrile_coated_gloves leather_gloves cut_gloves welding_gloves disposable_gloves", "hand glove": "nitrile_coated_gloves leather_gloves cut_gloves welding_gloves disposable_gloves",
    "nitrile hand glove": "nitrile_coated_gloves disposable_gloves",
}

# Single words that often mean something we do not stock. They find options, but a person must confirm.
VAGUE_NAMES = {
    "screw": "hex_bolt socket_cap_screw self_drilling_screw", "valve": "ball_valve", "clamp": "hose_clamp",
    "brush": "wire_cup_brush wire_wheel", "wheel": "cutoff_wheel chop_saw_wheel grinding_wheel wire_wheel",
    "disc": "flap_disc cutoff_wheel grinding_wheel surface_disc", "disk": "flap_disc cutoff_wheel grinding_wheel surface_disc",
    "blade": "hacksaw_blade recip_blade utility_blades", "saw blade": "hacksaw_blade recip_blade",
    "rod": "threaded_rod stick_electrode tig_rod", "anchor": "wedge_anchor", "concrete anchor": "wedge_anchor", "pin": "cotter_pin",
    "rivet": "blind_rivet", "elbow": "compression_elbow jic_elbow", "tee": "compression_tee",
    "union": "compression_union", "connector": "compression_connector wire_connector",
    "fitting": "compression_elbow compression_tee compression_union compression_connector jic_straight jic_elbow hose_barb",
    "adapter": "jic_straight jic_elbow hose_barb", "coupler": "coupler_plug coupler_socket",
    "coupling": "coupler_plug coupler_socket", "plug": "coupler_plug pipe_plug ear_plugs", "socket": "coupler_socket",
    "tap": "spiral_tap", "mill": "end_mill", "terminal": "ring_terminal", "lug": "ring_terminal",
    "mask": "dust_mask", "respirator": "dust_mask", "vest": "hivis_vest", "helmet": "hard_hat", "hat": "hard_hat",
    "glasses": "safety_glasses", "spectacle": "safety_glasses", "visor": "face_shield", "shield": "face_shield",
    "lens": "welding_lens safety_glasses", "nozzle": "mig_nozzle", "tip": "mig_tip", "hammer": "chipping_hammer",
    "tie": "cable_tie", "cable": "wire_rope", "rope": "wire_rope", "belt": "v_belt sanding_belt", "collar": "shaft_collar",
    "link": "chain_link", "broom": "push_broom", "bottle": "spray_bottle", "liner": "trash_liner", "absorbent": "oil_dry",
    "sealant": "silicone_sealant", "caulk": "silicone_sealant", "adhesive": "epoxy thread_locker", "glue": "epoxy",
    "lubricant": "dry_film_lube penetrating_oil", "oil": "penetrating_oil way_oil cutting_fluid",
    "cleaner": "brake_cleaner contact_cleaner hand_cleaner", "degreaser": "brake_cleaner", "soap": "hand_cleaner",
    "paint": "marking_paint", "marker": "paint_marker", "electrode": "stick_electrode", "wire": "mig_wire wire_rope",
    "welding wire": "mig_wire", "weld wire": "mig_wire", "filler rod": "tig_rod", "pad": "knee_pads", "sandpaper roll": "sandpaper_sheet",
    "bit": "hss_drill cobalt_drill step_drill", "sheet": "sandpaper_sheet", "nitrile": "disposable_gloves nitrile_coated_gloves",
    "protection": "ear_plugs safety_glasses", "rust spray": "rust_inhibitor penetrating_oil", "compound": "anti_seize floor_sweep",
    "coolant": "cutting_fluid", "goggle": "safety_glasses", "seal tape": "ptfe_tape", "thread sealant": "ptfe_tape thread_locker", "through bolt": "wedge_anchor", "thru bolt": "wedge_anchor", "wedge bolt": "wedge_anchor", "barrel nipple": "pipe_nipple",
    "set bolt": "hex_bolt", "steel rope": "wire_rope",
    "painters tape": "masking_tape", "scotch brite": "surface_disc", "scotch brite disc": "surface_disc", "anchor bolt": "wedge_anchor",
    "machine bolt": "hex_bolt", "hex set bolt": "hex_bolt", "hex set screw": "hex_bolt", "cap screw": "hex_bolt socket_cap_screw", "tap bolt": "hex_bolt", "hex tap bolt": "hex_bolt", "welding tip": "mig_tip", "cutoff blade": "cutoff_wheel",
    "cut off blade": "cutoff_wheel", "wire brush": "wire_cup_brush wire_wheel", "loctite": "thread_locker",
    "hacksaw": "hacksaw_blade", "chop saw": "chop_saw_wheel", "chopsaw": "chop_saw_wheel", "silicone": "silicone_sealant", "nipple": "pipe_nipple",
    "lithium": "lithium_grease", "moly": "moly_grease", "roloc disc": "surface_disc", "wire tie": "cable_tie", "pneumatic tubing": "pu_tubing",
    "air tubing": "pu_tubing", "wire cable": "wire_rope", "wedge belt": "v_belt", "stop nut": "nylon_lock_nut",
}

# Real products we do not stock, with the nearest families we do stock.
NOT_STOCKED = {
    "hex_bolt": "lag bolt|lag screw|hex lag bolt|hex lag screw|flange bolt|hex flange bolt|flanged bolt|hex flange screw|"
                "structural bolt|eye bolt|eyebolt|u bolt|j bolt|toggle bolt|shoulder bolt|elevator bolt|stud bolt|t bolt|"
                "hanger bolt|square head bolt|penta bolt|banjo bolt|hook bolt|plow bolt|swivel bolt|eye screw",
    "hex_nut": "wing nut|cap nut|acorn nut|dome nut|flange nut|hex flange nut|flanged nut|coupling nut|square nut|jam nut|hex jam nut|"
               "thin nut|half nut|castle nut|slotted nut|cage nut|t nut|weld nut|heavy hex nut|rivet nut|rivnut|serrated flange nut|"
               "k lock nut|keps nut|speed nut|push nut|toplock nut|barrel nut|all metal lock nut|nut driver|spring nut|strut nut",
    "flat_washer": "fender washer|penny washer|repair washer|bonded washer|sealing washer|neoprene washer|belleville washer|cup washer|"
                   "bevel washer|square washer|thrust washer|crush washer|copper washer|dock washer|sae washer|uss washer|"
                   "structural washer|finishing washer|nylon washer|rubber washer|fibre washer|fiber washer|shim washer|pressure washer",
    "split_lock_washer": "star washer|tooth lock washer|internal tooth lock washer|external tooth lock washer|serrated washer|"
                         "wave washer|wedge lock washer|toothed lock washer|shakeproof washer|internal star washer|external star washer",
    "socket_cap_screw": "flat head socket cap screw|fhcs|fhscs|button head socket cap screw|bhcs|bhscs|button head cap screw|button head screw|"
                        "flat head cap screw|countersunk socket screw|countersunk screw|flat head screw|set screw|grub screw|"
                        "socket set screw|socket shoulder screw|shoulder screw|low head cap screw|low head socket cap screw|"
                        "flat head socket screw|button head socket screw|csk screw|csk socket screw|hex key|allen key|allen wrench|"
                        "socket button head cap screw|socket flat head cap screw|socket set|socket wrench|impact socket|thumb screw|"
                        "button head allen screw|countersunk allen screw|cap head shoulder screw|captive screw",
    "self_drilling_screw": "wood screw|sheet metal screw|self tapping screw|self tapper|drywall screw|deck screw|machine screw|"
                           "concrete screw|tapcon|tapcon screw|roofing screw|chipboard screw|pan head screw|thread cutting screw|"
                           "thread forming screw|phillips screw|truss head screw|round head screw|oval head screw|torx screw|"
                           "security screw|coach screw|self tapping metal screw|particle board screw|lead screw|ball screw",
    "threaded_rod": "weld stud|threaded stud|stud|round bar|flat bar|drill rod|tie rod|rod end|brazing rod|heim joint|clevis rod end|"
                    "steel rod|fiberglass rod|connecting rod|fishing rod",
    "wedge_anchor": "sleeve anchor|drop in anchor|dropin anchor|strike anchor|drywall anchor|toggle anchor|epoxy anchor|chemical anchor|"
                    "lag shield|plastic anchor|hollow wall anchor|hammer drive anchor|drive anchor|screw anchor|nail anchor|"
                    "anchor epoxy|anchoring adhesive|anchor chain|anchor shackle|earth anchor|zamac anchor|conical anchor",
    "cotter_pin": "roll pin|spring pin|dowel pin|clevis pin|hitch pin|taper pin|lynch pin|linch pin|r clip|hairpin clip|retaining ring|"
                  "snap ring|circlip|e clip|woodruff key|key stock|keystock|quick release pin|detent pin|shear pin|hair pin cotter|"
                  "coiled spring pin|slotted spring pin|grooved pin|quick pin|wheel pin|locating pin|rolling pin",
    "blind_rivet": "solid rivet|semi tubular rivet|drive rivet|rivet gun|riveter|structural rivet|tubular rivet|rivet tool",
    "compression_elbow": "push to connect fitting|push in fitting|push fitting|flare fitting|flare nut|sweat elbow|street elbow|pipe elbow|"
                         "threaded elbow|ferrule|compression sleeve|compression nut|compression cap|sharkbite fitting|pex fitting|"
                         "crimp fitting|solder elbow|copper elbow|push to connect elbow|push in elbow|flare elbow|barb elbow|barbed elbow|"
                         "pvc elbow|insert elbow|tube nut|compression spring|compression plug|compression insert|black iron elbow|"
                         "compression latch|compression valve|compression glove|compression gauge|compression adapter|compression coupling",
    "compression_tee": "pipe tee|threaded tee|street tee|push to connect tee|barb tee|barbed tee|copper tee|sweat tee|pvc tee|push in tee",
    "pipe_nipple": "pipe fitting|pipe coupling|pipe union|pipe bushing|bushing|reducer|reducing bushing|pipe cap|pipe flange|flange|pipe|"
                   "steel pipe|copper pipe|pvc pipe|close nipple|reducing nipple|swage nipple|hydraulic nipple|pipe adapter|"
                   "pipe reducer|pipe strap|pipe hanger|copper tube|copper tubing|steel tube|stainless tube|stainless tubing|"
                   "steel tubing|conduit|emt|dust cap|baby bottle nipple|bell reducer|hex nipple|chase nipple|coupling",
    "jic_straight": "orfs fitting|orfs adapter|sae adapter|bspp adapter|bspp fitting|bspt fitting|npt adapter|jic tee|jic cap|jic plug|jic bulkhead|"
                    "jic swivel|jic to npt|jic to orb|jic nut|jic sleeve|jic union tee|jic union|jic cross|orb adapter|orb fitting|"
                    "hydraulic coupler|hydraulic coupling|hydraulic quick coupler|flat face coupler|hydraulic crimp fitting|"
                    "hydraulic hose end|hose end|jic hose end|hydraulic hose fitting|bulkhead fitting|camlock|cam lock fitting|"
                    "jic hose fitting|jic bulkhead union",
    "ball_valve": "gate valve|check valve|globe valve|butterfly valve|needle valve|solenoid valve|relief valve|safety valve|foot valve|"
                  "pressure relief valve|float valve|mini ball valve|valve handle|valve stem|valve actuator|pressure regulator|regulator|"
                  "drain valve|plug valve|shut off valve|angle valve|three way ball valve|3 way ball valve|diaphragm valve|y strainer",
    "hose_clamp": "t bolt clamp|spring clamp|c clamp|ear clamp|beam clamp|pipe clamp|pinch clamp|bar clamp|toggle clamp|band clamp|"
                  "constant tension clamp|v band clamp|exhaust clamp|cushion clamp|p clamp|oetiker clamp|muffler clamp|u clamp|"
                  "wire rope clip|cable clamp|ground clamp|spring hose clamp|hose ferrule|hose mender|hose reel|hose splicer|clamp meter",
    "grease_fitting": "grease gun|grease coupler|grease cap|grease hose|grease gun coupler|grease gun hose|grease needle",
    "pipe_plug": "drain plug|expansion plug|test plug|spark plug|square head plug|electrical plug|plug tap|wall plug|hub plug|magnetic plug",
    "flap_disc": "flap wheel|fiber disc|fibre disc|resin fiber disc|sanding disc|sander disc|psa disc|hook and loop disc|velcro disc|"
                 "strip disc|diamond blade|diamond disc|diamond wheel|polishing disc|polishing pad|buffing wheel|buffing pad|"
                 "strip it disc|backing pad|mounted point|flap brush|cone stone|bench grinding wheel|bench wheel|cup wheel|"
                 "cup grinding wheel|abrasive wheel|saw disc|sanding sponge|scouring pad|scotch brite pad|steel wool|"
                 "mop disc|disc brake pad|discbrake|random orbit disc|orbital sanding disc|grinding stone|sharpening stone",
    "wire_cup_brush": "end brush|wire end brush|wire scratch brush|scratch brush|tube brush|bottle brush|hand wire brush|wire hand brush|"
                      "paint brush|chip brush|parts brush|scrub brush|toilet brush|crimped cup brush",
    "duct_tape": "gaffer tape|caution tape|barricade tape|reflective tape|strapping tape|filament tape|measuring tape|tape measure|"
                 "double sided tape|double sided carpet tape|carpet tape|transfer tape|friction tape|self fusing tape|silicone tape|"
                 "rubber tape|vhb tape|marking tape|floor marking tape|kapton tape|splicing tape|rescue tape|"
                 "warning tape|hazard tape|glass cloth tape|repair tape|tape gun|tape dispenser|stretch wrap|kraft tape|gummed tape|"
                 "magnetic tape|sealing tape|butyl tape|seam tape|grade tape|surveyors tape|danger tape|scotch tape|floor tape|"
                 "invisible tape|copper foil tape|copper tape|stretch film|rubber splicing tape",
    "nitrile_coated_gloves": "latex glove|vinyl glove|vinyl disposable glove|latex disposable glove|chemical glove|chemical resistant glove|pvc glove|"
                             "rubber glove|neoprene glove|cotton glove|winter glove|insulated glove|heat resistant glove|"
                             "electrical glove|electricians glove|impact glove|mechanic glove|mechanics glove|knit glove|string knit glove|"
                             "anti vibration glove|butyl glove|polyurethane coated glove|pu coated glove|latex coated glove|"
                             "disposable latex glove|disposable vinyl glove|jersey glove|canvas glove|glove liner|thermal glove|freezer glove|"
                             "fingerless glove|rigger glove|garden glove|gardening glove|glove dispenser|dot glove|glove box",
    "safety_glasses": "safety goggle|splash goggle|chemical goggle|welding goggle|reading glasses|sunglasses|anti fog wipe|lens cleaner|"
                      "lens wipe|glasses case|eye wash|eyewash|prescription safety glasses|sight glass|looking glass|eye wash station",
    "ear_plugs": "ear muff|earmuff|hearing protector|banded ear plug|electronic ear muff",
    "dust_mask": "half mask respirator|full face respirator|respirator cartridge|p100 filter|p100 respirator|surgical mask|kn95|kn95 mask|"
                 "papr|half face respirator|organic vapor cartridge|procedure mask|gas mask|welding mask|face mask|p95 respirator|"
                 "reusable respirator|respirator filter|r95 respirator|n99 respirator|n100 respirator|p100 mask|ffp2 mask|ffp3 mask|ffp2|ffp3",
    "hard_hat": "bump cap|welding helmet|welding hood|hard hat liner|chin strap|hard hat suspension|bike helmet|climbing helmet",
    "hivis_vest": "hi vis jacket|safety jacket|rain suit|rain jacket|coverall|tyvek suit|hi vis shirt|safety harness|fall harness|harness|"
                  "lanyard|safety boot|steel toe boot|shoe cover|boot cover|apron|welding apron|welding jacket|sleeve guard|"
                  "fishing vest|fall protection harness|high visibility jacket|hi vis t shirt|high visibility shirt|cooling vest",
    "knee_pads": "back support belt|elbow pad|back brace|mouse pad|shoulder pad|kneeling pad|kneeling mat",
    "hss_drill": "masonry drill bit|masonry bit|sds bit|sds drill bit|sds plus bit|sds max bit|spade bit|forstner bit|auger bit|center drill|"
                 "countersink|countersink bit|carbide drill|carbide drill bit|taper shank drill|silver deming drill|reduced shank drill bit|"
                 "aircraft drill bit|left hand drill bit|glass drill bit|tile bit|hammer drill bit|drill set|drill bit set|cordless drill|"
                 "drill chuck|drill press|screwdriver bit|driver bit|bit set|insert bit|router bit|reamer|counterbore|"
                 "stub drill|screw machine drill|stub length drill|annular cutter|wood drill bit|brad point bit|drill index|"
                 "electric drill|impact driver|driver bit set|power drill|mag drill|cobalt drill set|spot drill|torx bit|phillips bit|"
                 "carbide tipped drill bit|extension bit|drill stop|drill driver|drill guide",
    "spiral_tap": "hand tap|bottoming tap|taper tap|plug hand tap|spiral flute tap|pipe tap|tap handle|tap wrench|tap set|"
                  "tap and die set|die|round die|hex die|thread insert|helicoil|tap and die|sti tap|roll form tap|forming tap|tap extractor|"
                  "water tap|beer tap|thread mill|tap magic|combination tap|drill tap|spiral fluted tap",
    "end_mill": "hss end mill|ball nose end mill|ball end mill|roughing end mill|carbide insert|face mill|shell mill|turning insert|"
                "milling cutter|slot drill|collet|tool holder|slitting saw|boring bar|lathe tool|tool bit|parting blade|"
                "corner radius end mill|ball mill|end mill holder|chamfer mill|mill file|fly cutter|carbide blank|dovetail cutter",
    "hole_saw": "hole saw arbor|carbide hole saw|hole saw kit|hole saw mandrel|holesaw arbor|diamond hole saw|hole punch|knockout punch",
    "hacksaw_blade": "hacksaw frame|band saw blade|bandsaw blade|circular saw blade|jigsaw blade|jig saw blade|hand saw|scroll saw blade|"
                     "table saw blade|saw chain|power hacksaw blade|miter saw blade|oscillating blade|multi tool blade|hole saw blade|"
                     "chainsaw chain|chain saw chain|coping saw blade|chain saw|chainsaw",
    "recip_blade": "reciprocating saw|sawzall|jab saw",
    "utility_blades": "utility knife|box cutter|razor blade|snap off blade|scraper blade|hook blade|knife|scalpel blade|putty knife|"
                      "single edge razor blade|snap off knife blade|carpet blade|hooked utility blade|fan blade|wiper blade|doctor blade",
    "carbide_burr": "carbide scriber|burr set|deburring tool|carbide burr set|deburring blade|hand file|needle file|file|coffee burr",
    "penetrating_oil": "motor oil|gear oil|hydraulic oil|hydraulic fluid|air tool oil|compressor oil|chain oil|bar oil|spindle oil|"
                       "bar and chain oil|mineral oil|vegetable oil|transmission fluid|engine oil|white oil|3 in 1 oil|cooking oil|"
                       "silicone spray|silicone lubricant|chain lubricant|graphite powder|wire rope lubricant|silicone lubricant spray|"
                       "pneumatic oil|turbine oil|cutting wax|wire pulling lubricant|oil filter|oil can|oil seal|oil pan|quenching oil|"
                       "open gear lubricant|chain and cable lubricant|transformer oil|crude oil|vacuum pump oil",
    "lithium_grease": "white lithium grease|white lithium grease spray|food grade grease|silicone grease|dielectric grease|marine grease|"
                      "bearing grease|wheel bearing grease|high temp grease|calcium grease|aluminum complex grease|red grease|lithium battery|"
                      "synthetic grease|lithium complex grease|polyurea grease|high temperature grease|copper grease|ptfe grease|"
                      "teflon grease|marine grade grease|lithium grease spray|open gear grease|ep2 grease|blue grease|lithium ion battery",
    "brake_cleaner": "carb cleaner|carburetor cleaner|glass cleaner|floor cleaner|all purpose cleaner|parts washer solvent|solvent|acetone|"
                     "mineral spirit|isopropyl alcohol|denatured alcohol|paint thinner|window cleaner|engine degreaser|bleach|disinfectant|"
                     "simple green|toilet bowl cleaner|drain cleaner|pipe cleaner|vacuum cleaner|coil cleaner|adhesive remover|"
                     "citrus degreaser|non chlorinated brake cleaner|chlorinated brake cleaner|brake pad|brake fluid|brake shoe",
    "silicone_sealant": "polyurethane sealant|construction adhesive|gasket maker|pipe dope|pipe sealant|thread sealant paste|acrylic caulk|"
                        "latex caulk|caulking gun|caulk gun|super glue|superglue|cyanoacrylate|wood glue|spray adhesive|butyl sealant|"
                        "fire caulk|firestop sealant|roof sealant|expanding foam|spray foam|gasket sealant|retaining compound|"
                        "contact cement|epoxy putty|epoxy paint|epoxy primer|epoxy coating|epoxy resin|ptfe paste|plumbers putty|hot glue|"
                        "silicone hose|silicone tubing|silicone mold|silicone gasket|loctite pipe sealant|silicone sheet|silicone rubber sheet",
    "hand_cleaner": "hand sanitizer|hand soap|orange hand cleaner|citrus hand cleaner|hand wipe|foam soap|hand lotion|barrier cream|dish soap",
    "marking_paint": "spray paint|primer|spray primer|enamel paint|layout fluid|dykem|latex paint|line striping paint|floor paint|paint roller|"
                     "paint tray|touch up paint|paint remover|paint stripper|tree marking paint|aerosol paint|high heat paint",
    "paint_marker": "permanent marker|sharpie|dry erase marker|soapstone|chalk|marking crayon|lumber crayon|silver streak|highlighter|pencil|"
                    "marker pen|ball point pen|ballpoint pen|chalk marker|marking chalk|soapstone holder|metal marker",
    "mig_wire": "flux core wire|flux cored wire|fluxcore wire|aluminum mig wire|stainless mig wire|gasless wire|gasless mig wire|"
                "submerged arc wire|metal cored wire|bailing wire|baling wire|tie wire|safety wire|barbed wire|hook up wire|thhn wire|"
                "electrical wire|building wire|mig gun|mig liner|mig diffuser|gas diffuser|mig torch|mig welder|lock wire|music wire|"
                "copper wire|speaker wire|romex|extension cord|wire stripper|power cord|network cable|thermocouple wire|primary wire|"
                "welding cable|battery cable|electrical cable|extension cable|thhn|spring wire|mig drive roll|mig gun liner",
    "tig_rod": "tungsten|tungsten electrode|tig torch|tig cup|tig nozzle|tig collet|stainless tig rod|aluminum tig rod|gas lens|collet body|"
               "ceramic cup|tungsten rod|alumina nozzle|tig tungsten|thoriated tungsten|lanthanated tungsten|ceriated tungsten|tig welder",
    "stick_electrode": "gouging rod|gouging electrode|carbon electrode|electrode holder|stinger|rod oven|nickel rod|cast iron rod|"
                       "ph electrode|spot welding electrode|hardfacing rod|hard facing rod|stick welder",
    "mig_tip": "cutting tip|torch tip|plasma tip|plasma electrode|acetylene tip|plasma nozzle|tig tip|screwdriver tip|soldering tip|"
               "caulk tip|cutting torch|cutting torch tip|rubber tip|spray tip",
    "welding_lens": "auto darkening lens|cover lens|cheater lens|auto darkening helmet|auto darkening welding helmet|auto darkening filter|"
                    "welding blanket|welding curtain|welding magnet|welding table|clear cover lens|contact lens|magnifier lens|"
                    "cover plate|clear cover plate|welding screen|welding machine|welder",
    "chipping_hammer": "claw hammer|ball peen hammer|sledge hammer|sledgehammer|rubber mallet|dead blow hammer|jack hammer|"
                       "rotary hammer|hammer drill|air hammer|soft face hammer|drilling hammer|demolition hammer|brick hammer|mallet",
    "anti_spatter": "nozzle dip|nozzle gel|tip dip|anti spatter gel|anti static spray",
    "cable_tie": "stainless cable tie|metal cable tie|releasable cable tie|velcro tie|hook and loop tie|cable tie mount|tie down|"
                 "tie down strap|ratchet strap|cable tie gun|mounting base|cable tie base|bungee cord|twist tie|stainless steel cable tie|"
                 "velcro strap|cable gland|cord grip|cable clip|cable tray|cable staple|railroad tie|screw mount cable tie|"
                 "stainless zip tie|metal zip tie|reusable cable tie|mounting head cable tie|identification cable tie",
    "ring_terminal": "spade terminal|fork terminal|butt splice|butt connector|quick disconnect terminal|female disconnect|male disconnect|"
                     "bullet connector|bullet terminal|pin terminal|terminal block|ferrule terminal|crimp connector|copper lug|"
                     "compression lug|battery terminal|battery lug|heat shrink ring terminal|heat shrink butt connector|crimper|crimp tool|"
                     "female spade terminal|male spade terminal|heat shrink terminal|flag terminal|spade connector|spade lug|"
                     "heat shrink connector|blade terminal|terminal strip|mechanical lug|splice connector|terminal kit",
    "wire_connector": "lever connector|wago connector|wago|lever nut|push in wire connector|push in connector|waterproof wire connector|"
                      "conduit connector|wire marker|wire loom|wire duct|wire ferrule|gel wire connector|direct burial wire connector|"
                      "emt connector|cable connector|split bolt connector|usb connector|liquid tight connector|liquidtight connector|"
                      "wire mesh|wire cutter|wire hook|wire shelf",
    "heat_shrink": "cold shrink|cold shrink tubing|heat gun|braided sleeve|spiral wrap|dual wall heat shrink|adhesive lined heat shrink|"
                   "shrink wrap|shrink film|adhesive heat shrink|heat shrink kit|heat shrink end cap|heat shrink label",
    "air_hose": "garden hose|water hose|fuel hose|fuel line|suction hose|discharge hose|fire hose|steam hose|welding hose|coiled air hose|"
                "radiator hose|vacuum hose|heater hose|chemical hose|braided hose|pvc air hose|hybrid air hose|polyurethane air hose|"
                "recoil hose|coil hose|lay flat hose|pressure washer hose|duct hose|flexible duct|braided pvc hose|braided vinyl hose|"
                "hose nozzle|hose bib|hose adapter|hose coupling|hose fitting|hose assembly|hydraulic hose assembly|hose guard|"
                "braided vinyl tubing|braided clear hose|braided clear tubing|clear braided hose|clear braided tubing|reinforced pvc hose|"
                "reinforced clear hose|clear reinforced hose|braided tubing|metal hose|flexible metal hose|sandblast hose|oxygen hose|"
                "twin welding hose|propane hose|gas hose|teflon hose|ptfe hose|propane gas hose|air brake hose|brake hose|reinforced vinyl tubing",
    "pu_tubing": "nylon tubing|nylon tube|polyethylene tubing|polyethylene tube|pe tubing|ptfe tubing|teflon tubing|rubber tubing|"
                 "latex tubing|tygon tubing|pex tubing|surgical tubing|inner tube|test tube|fluorescent tube|copper coil|"
                 "coiled tubing|air brake tubing|air brake tube|tubing cutter|tube cutter|viton tubing|norprene tubing|square tube|square tubing",
    "wire_rope": "nylon rope|manila rope|poly rope|polypropylene rope|stainless wire rope|stainless cable|shackle|turnbuckle|thimble|sling|"
                 "web sling|cable puller|swage sleeve|vinyl coated cable|coated cable|cotton rope|paracord|chain sling|wire rope sling|"
                 "lifting sling|stainless aircraft cable|coated wire rope|vinyl coated wire rope|round sling|polyester rope|twine|"
                 "wire rope thimble|wire rope cutter|wire rope clamp|rope ratchet",
    "proof_chain": "transport chain|high test chain|binder chain|load chain|lifting chain|alloy chain|security chain|hoist chain|"
                   "stainless chain|jack chain|sash chain|passing link chain|chain hoist|chain binder|chain hook|tire chain|tow chain|"
                   "decorative chain|machine chain|double loop chain|swivel hook|bicycle chain|chain wrench|plastic chain|"
                   "long link chain|leaf chain|silent chain",
    "ball_bearing": "needle bearing|roller bearing|tapered roller bearing|taper roller bearing|cylindrical roller bearing|thrust bearing|"
                    "spherical bearing|spherical roller bearing|sleeve bearing|bronze bearing|bronze bushing|bearing puller|bearing race|"
                    "linear bearing|wheel bearing|cam follower|angular contact bearing|angular contact ball bearing|plain bearing|"
                    "thrust ball bearing|miniature bearing|bearing housing|bearing cup|bearing cone|spherical plain bearing|hub bearing|"
                    "self aligning ball bearing|self aligning bearing|insert bearing|bearing insert|ball bearing swivel|steel ball|"
                    "wheel hub|ball transfer|bearing adapter sleeve|bearing press|track roller|clutch bearing|split bearing",
    "pillow_block": "flange bearing|flange block bearing|two bolt flange bearing|four bolt flange bearing|flange mount bearing|"
                    "take up bearing|2 bolt flange bearing|4 bolt flange bearing|flanged bearing|split pillow block|hanger bearing",
    "v_belt": "timing belt|conveyor belt|serpentine belt|cogged v belt|cogged belt|link belt|flat belt|tool belt|round belt|synchronous belt|"
              "poly v belt|ribbed belt|safety belt|fan belt|drive belt|banded v belt|double v belt|variable speed belt|pulley|sheave|gear|"
              "belt dressing|belt lacing|micro v belt|narrow v belt|belt tensioner|belt clip|back belt",
    "roller_chain": "sprocket|double strand roller chain|double strand chain|duplex chain|conveyor chain|heavy roller chain|"
                    "stainless roller chain|chain breaker|duplex roller chain|attachment chain|triple strand chain|chain tensioner|"
                    "nickel plated roller chain|chain guard|double pitch chain|double pitch roller chain|agricultural chain|chain tool",
    "chain_link": "offset link|quick link|threaded quick link|half link|roller link|offset half link|repair link|connecting link sling|"
                  "chain link fence|cold shut|hammerlock|hammerlock coupling|cotter link|snap link",
    "o_ring": "o ring kit|oring kit|quad ring|x ring|backup ring|back up ring|gasket|shaft seal|lip seal|rotary shaft seal|o ring cord|"
              "u cup seal|u cup|wiper seal|o ring pick|gasket sheet|flange gasket|o ring lubricant|o ring chain|key ring|piston ring|"
              "sealing ring|d ring|metric o ring|o ring assortment|o ring splicing kit|spiral wound gasket|ring gasket|packing gland",
    "shaft_collar": "shaft coupling|shaft coupler|jaw coupling|clamp collar|split collar|clamping shaft collar|one piece shaft collar|"
                    "two piece shaft collar|split shaft collar|clamp on shaft collar|clamping collar|one piece clamp collar|"
                    "two piece clamp collar|threaded shaft collar|shaft key|drive shaft|shaft|lovejoy coupling|spider insert|"
                    "clamp shaft collar|clamp style shaft collar|flexible coupling|hinged shaft collar",
    "shop_rags": "microfiber cloth|paper towel|shop towel|blue shop towel|wiper|disposable wiper|wipe|tack cloth|terry towel|cheesecloth|"
                 "cleaning cloth|wiping cloth|towel|hand towel|toilet paper|tissue|oil absorbent pad|sponge|mop|mop head|mop bucket|chamois|"
                 "bath tissue|facial tissue|rag mop|blue shop roll|towel dispenser|red shop towel",
    "oil_dry": "absorbent pad|absorbent sock|absorbent boom|spill kit|cat litter|oil sorbent pad|absorbent roll|ice melt|rock salt|"
               "absorbent mat|oil absorbent sock|oil absorbent boom|oil sorbent|diatomaceous earth|universal absorbent pad|oil sock",
    "trash_liner": "trash can|garbage can|waste basket|wastebasket|zip bag|poly bag|plastic bag|bubble wrap|contractor bag|sand bag|sandbag|"
                   "recycling bin|recycle bin|bucket|pail|drum liner|dustbin|storage bin|biohazard bag|tool bag|vacuum bag|burlap bag|tarp",
    "push_broom": "angle broom|corn broom|dust pan|dustpan|broom handle|squeegee|floor squeegee|hand broom|bench brush|dust mop|"
                  "lobby broom|whisk broom|broom head|street broom|snow shovel|shovel|rake|broom and dustpan set|broom handle bracket",
    "spray_bottle": "pump sprayer|wash bottle|trigger sprayer|squeeze bottle|water bottle|sprayer|garden sprayer|spray gun|water cooler|"
                    "gas can|safety can|spray nozzle|empty bottle|sample bottle|oil bottle|spray trigger|glass bottle",
    "steel_funnel": "plastic funnel|flexible funnel|drum pump|drip pan|drain pan|funnel cap|plastic measuring funnel|poly funnel|drum funnel",
}

# phrase -> {what it says about the item: value}. "metal" covers finish and material.
FACTS = {
    # metal, finish and other materials
    "zinc": {"metal": "zinc"}, "zinc plated": {"metal": "zinc"}, "zinc plate": {"metal": "zinc"}, "zinc plating": {"metal": "zinc"},
    "zp": {"metal": "zinc"}, "zinc pl": {"metal": "zinc"}, "zn pl": {"metal": "zinc"}, "zn plate": {"metal": "zinc"}, "bzp": {"metal": "zinc"}, "bright zinc": {"metal": "zinc"},
    "bright zinc plated": {"metal": "zinc"}, "zn": {"metal": "zinc"}, "zn plated": {"metal": "zinc"}, "zinc finish": {"metal": "zinc"},
    "zinc plated steel": {"metal": "zinc"}, "zinc coated": {"metal": "zinc"}, "steel zinc plated": {"metal": "zinc"},
    "stainless": {"metal": "stainless"}, "stainless steel": {"metal": "stainless"},
    "a2": {"metal": "stainless A2"}, "18-8": {"metal": "stainless A2"}, "304": {"metal": "stainless A2"},
    "a4": {"metal": "stainless A4", "cut": "A4"}, "316": {"metal": "stainless A4"}, "316l": {"metal": "stainless A4"},
    "marine grade": {"metal": "stainless A4"}, "marine grade stainless": {"metal": "stainless A4"},
    "black oxide": {"metal": "black oxide"}, "black ox": {"metal": "black oxide"}, "blackened": {"metal": "black oxide"},
    "black": {"metal": "black oxide", "color": "black"},
    "galvanized": {"metal": "galvanized"}, "galvanized steel": {"metal": "galvanized"}, "hot dip": {"metal": "hot dip galvanized"},
    "hot dip galvanized": {"metal": "hot dip galvanized"}, "hot dipped": {"metal": "hot dip galvanized"},
    "hot dipped galvanized": {"metal": "hot dip galvanized"}, "hdg": {"metal": "hot dip galvanized"},
    "yellow zinc": {"metal": "yellow zinc"}, "zinc yellow": {"metal": "yellow zinc"}, "yellow chromate": {"metal": "yellow zinc"},
    "zinc yellow chromate": {"metal": "yellow zinc"}, "yellow passivated": {"metal": "yellow zinc"}, "yz": {"metal": "yellow zinc"},
    "yellow zinc plated": {"metal": "yellow zinc"}, "zinc yellow plated": {"metal": "yellow zinc"}, "zyc": {"metal": "yellow zinc"},
    "black zinc": {"metal": "black zinc"}, "black zinc plated": {"metal": "black zinc"},
    "plain": {"metal": "plain"}, "plain finish": {"metal": "plain"}, "plain steel": {"metal": "plain"}, "uncoated": {"metal": "plain"},
    "self color": {"metal": "plain"}, "unplated": {"metal": "plain"}, "bare steel": {"metal": "plain"},
    "brass": {"metal": "brass"}, "solid brass": {"metal": "brass"}, "bronze": {"metal": "bronze"}, "silicon bronze": {"metal": "bronze"},
    "copper": {"metal": "copper"}, "aluminum": {"metal": "aluminum"}, "steel": {"metal": "steel"}, "monel": {"metal": "monel"},
    "titanium": {"metal": "titanium"}, "chrome plated": {"metal": "chrome"}, "nickel plated": {"metal": "nickel"},
    "cast iron": {"metal": "cast iron"}, "black iron": {"metal": "black iron"}, "phosphate": {"metal": "phosphate"},
    "buna": {"rubber": "Buna-N"}, "buna n": {"rubber": "Buna-N"}, "nbr": {"rubber": "Buna-N"}, "nitrile": {"rubber": "Buna-N"},
    "nitrile rubber": {"rubber": "Buna-N"}, "viton": {"rubber": "Viton"}, "fkm": {"rubber": "Viton"}, "epdm": {"rubber": "EPDM"},
    "silicone": {"rubber": "silicone"}, "neoprene": {"rubber": "neoprene"}, "ptfe": {"rubber": "PTFE"}, "teflon": {"rubber": "PTFE"},
    # colours
    "red": {"color": "red"}, "blue": {"color": "blue"}, "white": {"color": "white"}, "green": {"color": "green"},
    "yellow": {"color": "yellow"}, "orange": {"color": "orange"}, "clear": {"color": "clear"}, "transparent": {"color": "clear"},
    "silver": {"color": "silver"}, "tan": {"color": "tan"}, "brown": {"color": "brown"}, "beige": {"color": "beige"},
    "grey": {"color": "grey"}, "natural": {"color": "natural"}, "amber": {"color": "amber"}, "smoke": {"color": "smoke"},
    "smoked": {"color": "smoke"}, "tinted": {"color": "tinted"}, "purple": {"color": "purple"}, "pink": {"color": "pink"},
    "lime": {"color": "lime"}, "mixed color": {"color": "mixed color"}, "assorted color": {"color": "mixed color"},
    "mixed": {"color": "mixed color"}, "assorted": {"color": "mixed color"}, "multi color": {"color": "mixed color"},
    "multicolor": {"color": "mixed color"}, "fluorescent yellow": {"color": "fluorescent yellow"},
    # strength of thread locker: red is high, blue is medium
    "high strength": {"hold": "red"}, "medium strength": {"hold": "blue"}, "low strength": {"hold": "purple"},
    # clothing sizes
    "s": {"wear": "S"}, "small": {"wear": "S"}, "m": {"wear": "M"}, "medium": {"wear": "M", "coarseness": "medium"},
    "l": {"wear": "L"}, "large": {"wear": "L"}, "lg": {"wear": "L"}, "xl": {"wear": "XL"}, "2xl": {"wear": "2XL"},
    "3xl": {"wear": "3XL"}, "4xl": {"wear": "4XL"}, "xs": {"wear": "XS"},
    # other properties
    "coarse": {"coarseness": "coarse"}, "fine": {"coarseness": "fine"}, "very fine": {"coarseness": "very fine"},
    "extra coarse": {"coarseness": "extra coarse"}, "super fine": {"coarseness": "super fine"},
    "2rs": {"seal": "2RS"}, "2rs1": {"seal": "2RS"}, "sealed": {"seal": "2RS"}, "rubber sealed": {"seal": "2RS"},
    "sealed both side": {"seal": "2RS"}, "both side sealed": {"seal": "2RS"}, "double sealed": {"seal": "2RS"},
    "rubber seal both side": {"seal": "2RS"}, "sealed bearing": {"seal": "2RS"},
    "2z": {"seal": "2Z"}, "zz": {"seal": "2Z"}, "shielded": {"seal": "2Z"}, "metal shield": {"seal": "2Z"}, "double shielded": {"seal": "2Z"},
    "rs": {"seal": "one seal"}, "one seal": {"seal": "one seal"}, "single seal": {"seal": "one seal"}, "single sealed": {"seal": "one seal"},
    "sealed one side": {"seal": "one seal"}, "one side sealed": {"seal": "one seal"}, "open": {"seal": "open"}, "unsealed": {"seal": "open"},
    "no seal": {"seal": "open"}, "without seal": {"seal": "open"}, "open type": {"seal": "open"},
    "corded": {"cords": "corded"}, "with cord": {"cords": "corded"}, "uncorded": {"cords": "uncorded"},
    "cordless": {"cords": "uncorded"}, "without cord": {"cords": "uncorded"}, "no cord": {"cords": "uncorded"}, "non corded": {"cords": "uncorded"},
    "hex washer head": {"head": "hex washer head"}, "hwh": {"head": "hex washer head"}, "pan head": {"head": "pan head"},
    "flat head": {"head": "flat head"}, "wafer head": {"head": "wafer head"}, "truss head": {"head": "truss head"},
    "full port": {"port": "full port"}, "full bore": {"port": "full port"}, "fp": {"port": "full port"}, "full flow": {"port": "full port"},
    "standard port": {"port": "standard port"}, "reduced port": {"port": "reduced port"}, "reduced bore": {"port": "reduced port"},
    "straight": {"angle": "straight"}, "90-deg": {"angle": "90 deg"}, "45-deg": {"angle": "45 deg"}, "30-deg": {"angle": "30 deg"},
    "65-deg": {"angle": "65 deg"}, "right angle": {"angle": "90 deg"},
    "cylinder": {"shape": "cylinder"}, "cylindrical": {"shape": "cylinder"}, "ball": {"shape": "ball"}, "ball shape": {"shape": "ball"},
    "tree": {"shape": "tree"}, "tree shape": {"shape": "tree"}, "oval": {"shape": "oval"}, "cone": {"shape": "cone"}, "flame": {"shape": "flame"},
    "cylinder shape": {"shape": "cylinder"}, "spherical": {"shape": "ball"},
    "metal": {"cuts": "metal"}, "for metal": {"cuts": "metal"}, "metal cutting": {"cuts": "metal"}, "for cutting metal": {"cuts": "metal"}, "for metal cutting": {"cuts": "metal"},
    "wood": {"cuts": "wood"}, "for wood": {"cuts": "wood"}, "wood cutting": {"cuts": "wood"}, "for cutting wood": {"cuts": "wood"}, "for wood cutting": {"cuts": "wood"},
    "demolition": {"cuts": "demolition"}, "n95": {"mask": "N95"}, "n99": {"mask": "N99"}, "n100": {"mask": "N100"}, "p100": {"mask": "P100"},
    "knotted": {"wires": "knotted"}, "knot": {"wires": "knotted"}, "twist knot": {"wires": "knotted"}, "crimped": {"wires": "crimped"},
    "male": {"gender": "male"}, "female": {"gender": "female"}, "carbide": {"cutter": "carbide"}, "solid carbide": {"cutter": "carbide"},
    "hss": {"cutter": "hss"}, "cobalt": {"cutter": "cobalt"},
    "spring handle": {"handle": "spring"}, "wood handle": {"handle": "wood"}, "wooden handle": {"handle": "wood"},
    "one-size": {"fit": "one size"}, "gel": {"padding": "gel"}, "foam": {"padding": "foam"}, "ratchet": {"strap": "ratchet"},
    "ratchet suspension": {"strap": "ratchet"}, "pinlock": {"strap": "pinlock"}, "cotton": {"cloth": "cotton"},
}

# Which kind of fact fills which attribute. An attribute that is not here is a size or a code.
FACT_ATTRIBUTES = {
    "finish": "metal", "color": "color", "lens": "color", "strength": "color", "glove_size": "wear",
    "vest_size": "wear", "cut_level": "cut", "seal": "seal", "cords": "cords", "head": "head", "port": "port",
    "angle": "angle", "shape": "shape", "for_material": "cuts",
}
FACT_ATTRIBUTES_BY_FAMILY = {
    ("o_ring", "material"): "rubber", ("ball_valve", "material"): "metal", ("hose_clamp", "material"): "metal",
    ("blind_rivet", "material"): "metal", ("surface_disc", "grit"): "coarseness", ("dust_mask", "grade"): "mask",
}

# What every item of a family is, although it is not a separate attribute.
FAMILY_FACTS = {
    "compression_elbow": {"metal": "brass", "angle": "90 deg"}, "compression_tee": {"metal": "brass"}, "compression_union": {"metal": "brass"},
    "compression_connector": {"metal": "brass"}, "pipe_nipple": {"metal": "brass"}, "hose_barb": {"metal": "brass"},
    "pipe_plug": {"metal": "steel"}, "steel_funnel": {"metal": "steel"}, "wire_rope": {"metal": "galvanized"},
    "foil_tape": {"metal": "aluminum"}, "jic_straight": {"gender": "male", "angle": "straight"},
    "jic_elbow": {"gender": "male", "angle": "90 deg"}, "pvc_tubing": {"color": "clear"}, "face_shield": {"color": "clear"},
    "wire_cup_brush": {"wires": "knotted"}, "wire_wheel": {"wires": "crimped"}, "end_mill": {"cutter": "carbide"},
    "carbide_burr": {"cutter": "carbide"}, "hss_drill": {"cutter": "hss"}, "cobalt_drill": {"cutter": "cobalt"},
    "knee_pads": {"fit": "one size", "padding": "gel"}, "hard_hat": {"strap": "ratchet"}, "chipping_hammer": {"handle": "spring"},
    "shop_rags": {"cloth": "cotton"}, "disposable_gloves": {"rubber": "Buna-N"}, "nitrile_coated_gloves": {"rubber": "Buna-N"},
    "ptfe_tape": {"rubber": "PTFE"}, "ear_plugs": {},
}

# Materials and finishes without a value in our data. Beside an item of another material they are a difference.
MATERIAL_WORDS = set("""
leather cotton rubber pvc polyurethane nylon plastic vinyl latex chrome nickel polyester polyethylene polypropylene polycarbonate ceramic fiberglass wooden dacromet geomet xylan chromate tungsten
""".split())

# Products of metal whose finish or material the catalogue does not record.
METAL_NOT_RECORDED = set("""
self_drilling_screw jic_straight jic_elbow coupler_plug coupler_socket grease_fitting proof_chain roller_chain chain_link shaft_collar pillow_block ball_bearing
wire_cup_brush wire_wheel mig_wire stick_electrode tig_rod cable_tie ring_terminal
""".split())

# Pairs that may or may not be the same thing. A person decides.
UNSURE_PAIRS = {
    ("metal", "stainless A2", "stainless"), ("metal", "stainless A4", "stainless"), ("metal", "steel", "zinc"),
    ("metal", "steel", "stainless A2"), ("metal", "steel", "stainless"), ("metal", "steel", "black oxide"), ("metal", "steel", "galvanized"),
    ("metal", "zinc", "galvanized"), ("metal", "hot dip galvanized", "galvanized"), ("metal", "plain", "steel"),
    ("metal", "zinc", "steel"), ("metal", "galvanized", "steel"), ("metal", "black oxide", "steel"), ("metal", "black iron", "steel"),
    ("metal", "stainless", "steel"), ("color", "grey", "silver"), ("color", "white", "natural"), ("color", "clear", "natural"),
    ("color", "brown", "tan"), ("color", "beige", "tan"), ("color", "tinted", "smoke"), ("color", "grey", "smoke"),
    ("color", "yellow", "amber"),
}

# Extra words that only describe what every item of the family is anyway.
FAMILY_WORDS = {
    "hex_bolt": "hex", "socket_cap_screw": "hex allen", "self_drilling_screw": "self drilling tapping",
    "penetrating_oil": "aerosol spray can", "brake_cleaner": "aerosol spray can", "contact_cleaner": "aerosol spray can",
    "dry_film_lube": "aerosol spray can", "rust_inhibitor": "aerosol spray can", "marking_paint": "aerosol spray can",
    "cold_galv": "aerosol spray can", "anti_spatter": "aerosol spray can welding", "lithium_grease": "cartridge tube",
    "moly_grease": "cartridge tube", "silicone_sealant": "cartridge tube", "thread_locker": "bottle", "way_oil": "jug",
    "cutting_fluid": "jug", "hand_cleaner": "pumice jug", "face_shield": "headgear", "mig_wire": "spool", "jic_straight": "hydraulic",
    "jic_elbow": "hydraulic", "wire_rope": "cable", "stick_electrode": "smaw", "ball_bearing": "groove radial deep",
    "pillow_block": "mounted unit", "roller_chain": "ansi single strand", "chain_link": "ansi", "proof_chain": "coil",
    "cut_gloves": "ansi level", "cutoff_wheel": "thin abrasive metal", "chop_saw_wheel": "abrasive metal", "grinding_wheel": "metal abrasive",
    "sandpaper_sheet": "abrasive", "sanding_belt": "abrasive", "utility_blades": "knife replacement", "wire_connector": "twist",
    "disposable_gloves": "exam", "trash_liner": "bag can", "hacksaw_blade": "hand", "recip_blade": "saw", "hydraulic_hose": "sae",
    "oil_dry": "granules clay", "ring_terminal": "crimp stud", "safety_glasses": "lens", "welding_lens": "filter plate",
    "step_drill": "bit", "hose_clamp": "worm gear drive", "coupler_plug": "pneumatic", "coupler_socket": "pneumatic",
}

# Words that cannot change which item is meant.
HARMLESS = set("""
please pls plz standard std good quality new size item shape shaped of the a an and for with in on to our us we i you
need want require required each per dia diameter width length x qty quantity regular normal type style color
finish material stock line number nr thread thickness is are be should
have if possible thanks thank rated product part ref sized measuring following these those it them all
""".split())

# Words about the request, not about the item. Accepted in headings and side sentences only.
TALK = set("""
shopping almost low
fastener fixing hardware consumable abrasive tool tooling ppe safety gear plumbing welding electrical janitorial cleaning
hello hi dear team sir madam quote quotation price pricing prices cost costs quoted best your my me can could would will may might
send give provide confirm advise availability available lead time delivery deliver delivered asap urgent urgently soon today tomorrow
week weeks month monday tuesday wednesday thursday friday saturday sunday january february march april june july august september
october november december jan feb mar apr jun jul aug sep sept oct nov dec date due before after by until end next last this that
let know also below above listed list attached attachment see here there request rfq enquiry inquiry order orders project job site
shop plant maintenance repair repairs customer account company contact call phone email mail regards sincerely cheers many
as from at so but do does did any some few just only everything every entire both unless otherwise noted stated specified
specify needs needed needing looking look like get got been being were was has had they their what when where which who how
items lines things parts section group category supplies supply products description unit units uom total amount paid pay target
budget usd dollar dollars currently usually usual previously previous before again more other others another same as must preferred
prefer brand equivalent ok okay great appreciate appreciated help forward back reply respond response
use used using goes go into going fit fits works work working machine machines line lines run running stocked ship shipping shipped
pickup pick freight terms net valid good afternoon morning evening day days year years note notes remark remarks comment comments
""".split())

# Properties the catalogue does not record. Always a question for a person.
PROPERTIES = set("""
kevlar heavy duty grade same long wide thick inside outside class fully partially partial full half left right hand lh rh metric imperial flanged flange serrated insulated uninsulated
lined unlined lining waterproof weatherproof weather resistant fireproof flame retardant fire food fda medical sterile powdered powder
free latex vinyl oem original genuine loctite locktite permatex wd40 skf timken nsk ntn fag koyo ina gates dayco goodyear parker swagelok
norton bosch dewalt milwaukee makita lenox starrett hilti simpson ansell showa mcr radians honeywell uvex pyramex moldex lincoln
esab hobart miller bernard tweco gorilla scotch rust-oleum rustoleum krylon crc lps tough cogged matched reinforced braided
insert drilled tapped slotted phillips torx countersunk csk button flat round square pan truss oval pointed point tapered taper
unc unf un bsw bsp bspp bspt npsm nptf npt mnpt fnpt mpt fpt din iso astm asme jis bs en sae uss mil spec
certified cert certificate rohs reach usa made import domestic american china chinese german high low strength temp temperature pressure
hardened alloy carbon tungsten tin tio2 ticn altin coated uncoated coating plated painted primed polished brushed
chrome chromate dacromet geomet xylan plastic nylon polyethylene polypropylene pvc rubber wooden fiberglass ceramic
concrete masonry marine outdoor indoor adhesive magnetic insulating conductive antistatic esd
touchscreen touch impact padded winter thermal thin stronger thicker thinner
double single triple twin dual stranded solid flexible rigid swivel reducing reducer equal setting
non not never without except excluding instead alternative alternate alt equivalent equal substitute sub similar or either
approx approximately about roughly around maybe unsure custom
shank arbor hole mandrel pilot screwdown handle locking lock 
bent curved angled angle offset center centre unthreaded backing
masked taper hot cold dry wet extra super ultra mini micro
jumbo economy premium pro professional kit set assortment refill replacement spare open closed end ends sided
refurbished fine extra-long oversize undersize 
imperial gold platinum c3 c4 h7 hrc aerosol bulk loose foam anti fog scratch prescription
""".split())

# Conditions a buyer sets beside the item. Together with PROPERTIES they stop a line when they stand in a heading.
CONDITIONS = set("""
drawing sample picture photo sketch opposite reverse special used refurbished assembled smaller larger longer shorter bigger oversize undersize extra similar alternative
abec duplex zirconia durometer tensile matching mixed imported drawn partially sherardized dacromet drinking potable temperature markings security tamper secondhand rejected
""".split())
# Property words that are everyday words in a sentence about something else. There they are only read by a person.
EVERYDAY_PROPERTIES = set("""
about around roughly maybe made end ends sided touch gate reach handle spare weather winter economy professional setting open closed left right free fire food point lock hole full half
hand high low strength pressure flat round never except instead or either non not without no same long wide thick inside outside tough impact set kit loose cold hot dry wet temp temperature
center centre angle approx approximately fine spec partial sample photo picture certified cert certificate single foam replacement refill
""".split()) - set("left right half double long wide thick loose".split())

# Product words that also stand in mails about something else: the sheet, the file, the end of the week.
EVERYDAY_THINGS = set("""
sheet file end pencil insert paper letter packing bit rate key order book desk board card label pen line print stock plate cover form post point clip stamp folder light
""".split())

# Everyday words that look like a trade word with a typing mistake. They are never "repaired".
NOT_A_TYPO = set("""
plan wedding quick fast slow special short old usual vintage market while write reading hearing wearing possibly probably perhaps print joint standing sample samples as brand fit fits cheap cheapest cheaper clean cleaned blank block lever bend drain vent brads brad spade crimper sealer welder cutter paper water linear longer shorter larger smaller bigger lighter chuck
weather leather lumber sleeve strain drawer order board steal stain train brain grain slack stack crack track lined grease
reach teach there where three metal medal pedal petal level lever shape share shade shame stage sheet sheer shear greed
""".split())

CONTAINER_WORDS = {
    "box": "BX", "bx": "BX", "bag": "BG", "bg": "BG", "pack": "PK", "pk": "PK", "pkg": "PK", "package": "PK", "packet": "PK", "case": "CS",
    "cs": "CS", "ctn": "CS", "carton": "CS", "dispenser": "DP",
}

# Every unit word a buyer may write, also units we do not sell by.
UNIT_CODES = {word: code for code, words in {
    "EA": "pcs pc piece ea each nos off stk stck", "PR": "pr prs pair", "RL": "rl roll", "DZ": "doz dz dozen", "FT": "ft foot feet lf", "LB": "lb lbs pound",
    "BX": "box bx", "PK": "pack pk pkg package packet", "BG": "bag bg", "CS": "case cs ctn carton", "DP": "dispenser", "CAN": "can", "TUBE": "tube",
    "CARTRIDGE": "cartridge", "SPOOL": "spool", "GAL": "gal gallon", "JUG": "jug", "SHEET": "sheet", "BOTTLE": "bottle", "SET": "set", "M": "metre meter mtr",
    "REEL": "reel", "COIL": "coil", "DRUM": "drum", "PALLET": "pallet", "SKID": "skid", "BUNDLE": "bundle", "PAIL": "pail", "KEG": "keg", "TRAY": "tray",
    "CRATE": "crate", "GROSS": "gross", "STRIP": "strip", "BUCKET": "bucket", "TIN": "tin", "JAR": "jar", "KIT": "kit",
}.items() for word in words.split()}
# These are units only directly after a number: "set screw" and "price each" are not.
LOOSE_UNITS = set("each nos off stk stck can tube cartridge spool sheet bottle set metre meter gal gallon jug strip coil tin tray drum kit bundle jar bucket pail".split())
UNIT_WORDS = {w for w in UNIT_CODES if w not in LOOSE_UNITS} - set("reel pallet skid keg crate gross mtr".split()) | {"nos", "off"}

# Measures that are part of our own items: a roller chain is a "10 ft box".
OWN_MEASURES = {
    "roller_chain": "10 ft", "heat_shrink": "4 ft", "mig_wire": "33 lb", "oil_dry": "40 lb", "cutting_fluid": "1 gal", "way_oil": "1 gal",
    "hand_cleaner": "1 gal", "trash_liner": "55 gal", "penetrating_oil": "12 oz", "lithium_grease": "14 oz", "moly_grease": "14 oz", "brake_cleaner": "14 oz",
    "thread_locker": "50 ml", "anti_seize": "8 oz", "silicone_sealant": "10 oz", "contact_cleaner": "11 oz", "marking_paint": "17 oz", "cold_galv": "13 oz",
    "epoxy": "50 ml", "dry_film_lube": "11 oz", "rust_inhibitor": "12 oz", "anti_spatter": "16 oz", "spray_bottle": "32 oz", "steel_funnel": "1 qt",
}

# "6 cans" of a spray, "3 spools" of MIG wire and "12 pairs" of safety glasses count pieces.
ONE_PIECE_UNITS = {
    "CAN": "penetrating_oil brake_cleaner contact_cleaner dry_film_lube rust_inhibitor marking_paint cold_galv anti_spatter",
    "TUBE": "lithium_grease moly_grease silicone_sealant epoxy", "CARTRIDGE": "lithium_grease moly_grease silicone_sealant epoxy",
    "SPOOL": "mig_wire", "GAL": "way_oil cutting_fluid hand_cleaner", "JUG": "way_oil cutting_fluid hand_cleaner",
    "SHEET": "sandpaper_sheet", "BOTTLE": "thread_locker", "SET": "tip_cleaner", "PR": "safety_glasses",
}

# Families meant by a general word in a remark: "stainless for all fasteners".
CATEGORIES = {
    "fastener": "hex_bolt hex_nut flat_washer split_lock_washer nylon_lock_nut socket_cap_screw self_drilling_screw carriage_bolt threaded_rod "
                "wedge_anchor cotter_pin blind_rivet",
    "ppe": "nitrile_coated_gloves leather_gloves cut_gloves welding_gloves knee_pads disposable_gloves safety_glasses ear_plugs dust_mask "
           "hard_hat hivis_vest face_shield",
}

# Sizes that belong to a standard. They agree silently, like the coarse pitch of a metric thread.
ARBOR = {"cutoff_wheel": "7/8", "flap_disc": "7/8", "grinding_wheel": "7/8", "chop_saw_wheel": "1"}
BEARING_SIZES = {6200: (10, 30, 9), 6201: (12, 32, 10), 6202: (15, 35, 11), 6203: (17, 40, 12), 6204: (20, 47, 14), 6205: (25, 52, 15),
                 6206: (30, 62, 16), 6208: (40, 80, 18)}
SELF_DRILLING_THREADS = {"8": 18, "10": 16, "12": 14}

# Usual titles of columns. They say nothing about a product.
TABLE_WORDS = set("""
number nr kind thing item line pos position row seq serial ref reference mat material code article art part cat catalogue catalog stock id key qty quantity quant amount menge anzahl einheit
unit uom um measure meas per count how many much annual required needed requirement order ordered description desc particulars goods product text bezeichnung wording detail name what remark note comment
type size finish color spec specification length width diameter thickness thread price rate value total cost date delivery our your supplier customer buyer of and ident
""".split())
