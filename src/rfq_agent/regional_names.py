"""How buyers in the US, UK, Ireland, Germany, India, Australia and Canada name our families. Data only.

Names that also mean a product we do not sell are not here: they are in VAGUE_NAMES or NOT_STOCKED of vocabulary.py.
"""

REGIONAL_NAMES = {
    "hex_bolt": "hex cap bolt|hex head cap bolt|hexagon cap bolt|hexagon head cap bolt|hexagon head bolt|hexagon bolt|hexagon head screw|hexagon screw|hexagon cap screw|hh bolt|hhb bolt|hex bolt screw|hexagon headed bolt|hex headed bolt|hexagon hd bolt|"
                "hexagonal head bolt",
    "hex_nut": "hexagon nut|hexagonal nut|standard hex nut|hexagon full nut|finish hex nut",
    "flat_washer": "form a flat washer|flat round washer|usual flat washer",
    "split_lock_washer": "spring lock washer|split spring washer|spring split washer|single coil spring washer|square section spring washer|coil spring washer|helical lock washer|helical spring lock washer|"
                         "split ring lock washer|lock spring washer|spring type lock washer",
    "nylon_lock_nut": "nylon locking nut|nylon insert locknut|nylon insert locking nut|nylon ring lock nut|self lock nut|prevailing torque nut nylon|nyloc hex nut|nyloc self locking nut|nylon self locking nut|"
                      "polyamide insert lock nut|nyloc insert nut|nylon insert stop nut|nylon collar nut|hexagon nyloc nut",
    "socket_cap_screw": "allen head socket screw|hex socket head bolt|hexagon socket head cap screw|hexagon socket cap screw|hexagon socket screw|cylinder head screw|cylinder head allen screw|cylinder head bolt|"
                        "socket head allen screw|allen key bolt|allen key screw|inbus screw|inbus bolt|imbus screw|cap allen screw|allen cap bolt|allen socket head cap screw|allen socket screw|"
                        "allen socket cap screw|socket hd cap bolt|hex socket cap bolt|hex key bolt|socket head capscrew|socket capscrew|allen capscrew|shc screw|cap socket screw",
    "self_drilling_screw": "self drill metal screw|tek self drilling screw|drill tip screw|self drilling sheet metal screw|tek type screw|self drilling fixing|hex head tek screw|hex tek screw|"
                           "self drilling hex screw|self drilling hex washer head screw|metal tek screw|self driller screw|drilling screw self|tek bolt",
    "carriage_bolt": "cup square neck bolt|cup square neck carriage bolt|round head square neck bolt|mushroom head square neck bolt|coach head bolt|cup head square neck bolt|carriage type bolt|carriage head screw|"
                     "round head carriage bolt",
    "threaded_rod": "threaded rod bar|fully threaded rod|full thread rod|all threaded rod|allthread bar|all thread bar|thread bar|screwed bar|threaded studding|studding bar|stud rod|metric threaded rod|"
                    "gewinde rod|threaded length|continuous threaded rod",
    "wedge_anchor": "wedge anchor stud|anchor stud wedge|wedge expansion bolt|expansion bolt anchor|stud type wedge anchor|wedge type expansion anchor|torque controlled anchor|"
                    "concrete stud anchor|masonry wedge anchor|concrete wedge bolt|wedge anchor concrete",
    "cotter_pin": "split cotter|split cotter key|cotter split pin|split pin cotter|cottar pin|splint pin|cotter pin split type",
    "blind_rivet": "blind pop rivet|open end blind rivet|open end pop rivet|pull rivet|aluminum pop rivet|aluminum blind rivet|blind fastener rivet",
    "compression_elbow": "compression elbow fitting|elbow compression joint|compression bend|elbow tube fitting compression|brass elbow compression|equal elbow compression|compression elbow joint|elbow with compression end|"
                         "compression type elbow|compression elbow coupling",
    "compression_tee": "compression tee fitting|equal tee compression|compression equal tee|compression tee piece|tee piece compression|compression t piece|compression type tee|brass tee compression|t piece compression|compression tee joint",
    "compression_union": "compression straight union|straight compression union|compression coupler union|union for compression|compression type union|brass union compression|straight union compression|compression union joint",
    "compression_connector": "compression type connector|straight compression connector|compression male connector body|brass connector compression|compression straight connector fitting|connector compression type|compression connector fitting",
    "pipe_nipple": "brass threaded nipple|threaded pipe nipple|npt nipple|brass nipple pipe|nipple pipe brass|pipe nipple brass|threaded brass pipe nipple|pipe nip|brass pipe nip",
    "jic_straight": "straight male jic adapter|male straight jic|jic straight male|jic male connector straight|jic straight connector|jic male straight connector|straight male jic|jic straight coupling|jic male male straight",
    "jic_elbow": "jic elbow male|jic elbow connector|jic male elbow fitting|jic male elbow adapter|male jic elbow adapter|elbow male jic|jic bend|elbow adapter jic|jic angle fitting|jic angle adapter",
    "coupler_plug": "air line coupler plug|air line coupling plug|airline plug|airline coupler plug|airline coupling plug|quick release plug|quick release coupling plug|quick release air plug|compressed air plug|air hose coupler plug|air nipple plug|coupler nipple|air coupler nipple|"
                    "quick coupler nipple|air tool plug|pneumatic quick connect plug|snap coupler plug|air chuck plug|quick fit air plug|pneumatic coupling plug|male air coupler plug|air compressor plug",
    "coupler_socket": "air line coupler socket|air line coupling socket|airline socket|airline coupler socket|airline coupling socket|quick release socket|quick release coupling socket|compressed air socket|air hose coupler socket|air line coupler body|female air coupler|"
                      "pneumatic quick connect socket|snap coupler socket|pneumatic coupling socket|air coupler female|quick connect air socket|quick release coupling body|air tool coupler socket|air coupling socket|quick coupling body",
    "ball_valve": "ball cock valve|quarter turn ball valve|full port ball valve|full bore ball valve|ball type valve|ball stop valve|ball shut off valve|ball isolation valve|full flow ball valve",
    "hose_clamp": "hose clip worm drive|worm drive hose clip|jubilee hose clip|jubilee hose clamp|worm gear hose clip|worm screw clamp|hose band clamp worm|screw hose clamp|screw type hose clamp|band hose clamp|"
                  "worm drive band clamp|hose fixing clip worm|jubilee",
    "hose_barb": "hose barb connector|barbed hose connector|barbed connector|hose tail fitting|hose tail connector|hose nipple barbed|barbed hose tail|barb hose tail|barb connector|male hose barb|"
                 "hose barb male|brass hose tail|hose barb end|barbed hose adapter|hose spigot barbed|hose connector barbed",
    "grease_fitting": "zerk grease fitting|zerk grease nipple|grease point nipple|lube fitting|lube point nipple|hydraulic grease nipple|lubrication point fitting|grease nipple fitting|grease zerk fitting|alemite nipple|"
                      "lubricator nipple|lubricating nipple|tecalemit nipple|hydraulic grease fitting|alemite grease fitting",
    "pipe_plug": "pipe plug threaded|threaded pipe stopper|npt pipe plug|pipe thread plug|steel threaded plug|taper thread plug|pipe stopper plug|pipe blanking plug|threaded blanking plug|blanking plug threaded|steel plug npt|pipe end plug threaded|"
                 "male pipe plug",
    "flap_disc": "flap sanding disc|sanding flap wheel disc|flap grinding disc|grinder flap disc|angle grinder flap disc|flap pad|lamellar disc|lamella disc|fan disc abrasive|flap type disc|flap abrasive disc|mop disc flap|"
                 "abrasive flap wheel disc|flap disc wheel",
    "cutoff_wheel": "metal cutting off wheel|angle grinder cutting wheel|grinder cutting disc|grinder cutting wheel|metal slitting disc|thin metal cutting disc|slicer wheel|slicing disc|"
                    "grinder cut off disc|grinder cut off wheel|steel cutting disc",
    "chop_saw_wheel": "chop saw cutting off wheel|cut off saw disc|cutoff saw wheel|abrasive cut off saw blade|chop saw abrasive disc|chop saw metal cutting disc|metal chop saw blade|metal chop saw wheel|steel chop saw blade|chop saw cut off disc|"
                      "stationary cut off wheel|abrasive saw blade chop",
    "grinding_wheel": "depressed centre grinding disc|depressed centre grinding wheel|angle grinder grinding disc|angle grinder disc grinding|metal grinding wheel|steel grinding disc|grinding wheel depressed center|dpc grinding wheel|"
                      "dpc grinding disc|dc grinding wheel|grinding disc dpc|hand grinder wheel|ag grinding wheel|rough grinding disc|roughing disc|snagging disc|grinder grinding wheel",
    "sanding_belt": "sanding machine belt|belt for belt sander|sandpaper sanding belt|linishing sanding belt|linisher abrasive belt|sanding belt cloth|abrasive cloth belt|belt sander sanding belt|emery belt|emery cloth belt|grit belt|"
                    "sanding band|abrasive band|polishing sanding belt|portable sander belt|sander sanding belt",
    "sandpaper_sheet": "abrasive paper sheet|emery paper sheet|sanding paper|sanding paper sheet|glass paper|glasspaper|glass paper sheet|abrasive sanding sheet|sand paper abrasive|sheet of sand paper|sandpaper full sheet|"
                       "sheet of sanding paper|sheet of abrasive paper|grit paper|grit paper sheet|sheet sand paper",
    "wire_cup_brush": "steel wire cup brush|wire brush cup|cup shape wire brush|cup type wire brush|twisted wire cup brush|twist knot wire cup brush|knotted wire cup brush|cup wire wheel brush|grinder cup brush|angle grinder cup brush|"
                      "knot wire cup brush|wire cup wheel brush",
    "wire_wheel": "steel wire wheel|wire wheel for bench grinder|grinder wire wheel|circular wire brush|round wire wheel brush|crimped wire wheel|crimped wire wheel brush|wire disc brush wheel|rotary wire wheel|steel wire wheel brush|"
                  "bench wire wheel|wheel wire brush",
    "surface_disc": "surface conditioning sanding disc|surface finish disc|non woven surface conditioning disc|surface prep pad|quick change surface conditioning disc|surface treatment disc|conditioning pad|roll on surface disc|non woven conditioning disc|"
                    "surface preparation disc",
    "duct_tape": "cloth duct tape roll|duct sealing tape|ducting cloth tape|gaffa duct tape|tank tape|cloth tape duct|duct cloth tape",
    "masking_tape": "masking paper tape|crepe paper tape|paper masking tape|crepe tape|general purpose masking tape|masking crepe tape|masking tape roll|malerkrepp tape",
    "electrical_tape": "electrical insulation tape|electrical insulating tape|electrician insulation tape|electrician insulating tape|pvc electric tape|vinyl insulating tape|vinyl insulation tape|isolation tape|isolating tape|"
                       "insulation electrical tape|electrical pvc tape|e tape electrical|sparky tape|electric insulation tape",
    "ptfe_tape": "ptfe sealing tape|ptfe sealant tape|teflon sealing tape|teflon sealant tape|teflon seal tape|teflon plumbing tape|ptfe plumbing tape|ptfe pipe tape|thread sealant tape|plumbing tape|pipe sealing tape|pipe thread seal tape|"
                 "pipe thread sealing tape|ptfe tape roll|plumbers ptfe tape|ptfe thread sealing tape|ptfe thread sealant tape|teflon pipe tape|teflon thread sealing tape",
    "packing_tape": "carton packing tape|packaging sealing tape|parcel packing tape|box packing tape|bopp tape|bopp packing tape|sellotape packing|carton closing tape|cello packing tape|polyprop packing tape|sealing tape carton|"
                    "packaging packing tape|packing sealing tape|packers tape",
    "foil_tape": "aluminum tape foil|alu foil tape|alu tape|aluminum foil sealing tape|foil duct tape aluminum|foil sealing tape|foil insulation tape|aluminum duct tape foil|foil backed tape|aluminum hvac tape|duct foil tape",
    "foam_tape": "double sided foam mounting tape|double faced foam tape|double coated foam tape|sticky foam tape double sided|foam double sided tape|double sided adhesive foam tape|double sided sticky foam tape|two sided foam mounting tape|"
                 "self adhesive foam tape double sided|double side foam tape|foam adhesive tape double sided",
    "antislip_tape": "anti slip grip tape|anti slip stair tape|non slip grip tape|anti skid floor tape|non slip stair tape|anti slip floor tape|non slip floor tape|safety walk tape|safety tread tape|slip resistant tape|anti slip safety tape|"
                     "abrasive grip tape|step grip tape|non slip safety tape|skid tape anti",
    "nitrile_coated_gloves": "work glove with nitrile coating|glove with nitrile coating|nitrile coating work glove|nitrile coating glove|work glove nitrile coating|glove nitrile coating|nitrile coat glove|nitrile palm dipped glove|nitrile palm coated work glove|nitrile grip glove|nitrile grip work glove|nitrile assembly glove|work glove nitrile coated|glove nitrile coated|"
                             "nitrile dip glove|nitrile coated safety glove|nitrile coated hand glove",
    "leather_gloves": "drivers leather glove|leather drivers work glove|leather driver style glove|leather work driver glove|leather hand glove|leather safety glove|"
                      "drivers style leather glove",
    "cut_gloves": "cut resistant hand glove|cut resistant safety glove|cut protective glove|cut protection work glove|cut safe glove|anti cut work glove|cut level work glove|cut resistant level glove|ansi cut level glove|"
                  "cut proof work glove|glove cut resistant|knife proof glove|slash resistant glove",
    "welding_gloves": "welders gauntlet|welding hand glove|welding leather glove|welder gauntlet|welders leather glove|mig tig welding glove|arc welding glove|leather welders glove|welding work glove|gauntlet welding|welding safety glove|"
                      "leather welding gauntlet|gauntlet for welding",
    "knee_pads": "knee pad gel|gel knee protector|knee guard|knee cushion pad|gel filled knee pad|work knee pad|knee protection pad|pair of knee pad|professional knee pad|kneepad gel",
    "disposable_gloves": "nitrile examination hand glove|nitrile glove disposable|disposable nitrile hand glove|disposable exam glove|disposable nitrile examination glove|throwaway nitrile glove|"
                         "one way nitrile glove|disposable nitrile safety glove|single use exam glove",
    "safety_glasses": "safety eye glass|eye safety glass|protective eye glass|protective glass|eye protection spectacle|work safety glass|safety glass spectacle|protective spectacle|specs safety|safety spex|"
                      "safety lens glass|eyewear safety",
    "ear_plugs": "ear plug foam|foam ear bung|ear bung|hearing plug|noise plug|ear protection plug|soft foam ear plug|ear stopple|hearing protection ear plug|noise protection ear plug",
    "dust_mask": "n95 face mask|n95 dust respirator|n95 disposable mask|n95 particle mask|n95 filter mask|n95 safety mask|disposable n95 mask|disposable n95 respirator|dust mask respirator n95|dust respirator|particle filter mask|n95 filtering facepiece",
    "hard_hat": "safety hat|safety hard helmet|site helmet|construction hard hat|construction safety helmet|industrial safety helmet|protective helmet|work helmet|building site helmet|ratchet safety helmet|industrial helmet|site hard hat|safety helmet ratchet",
    "hivis_vest": "hi vis waistcoat|hi viz waistcoat|high vis waistcoat|high visibility waistcoat|reflective waistcoat|reflective jacket sleeveless|warning vest|high visibility work vest|fluorescent vest|fluoro vest|fluorescent safety vest|"
                  "hi vis tabard|day glo vest|hi vis reflective vest|safety reflective vest|visibility safety vest|hi vis work vest",
    "face_shield": "face shield with headgear|clear face visor|face protection shield|browguard with visor|brow guard visor|full face visor|face guard shield|safety visor face|clear visor with headgear|grinding face shield|"
                   "clear safety face shield|protective face shield|headgear with visor",
    "hss_drill": "hss jobber|hss jobber twist drill|jobber series drill|jobber length twist drill|jobber series twist drill|hss drill bit jobber|high speed steel twist drill|high speed steel jobber drill|hss straight shank drill|"
                 "parallel shank hss drill|hss parallel shank twist drill|hss metal drill bit|hss metal drill|hss spiral drill|jobber bit hss|jobber metal drill bit|high speed twist drill",
    "cobalt_drill": "cobalt hss drill bit|hss cobalt drill|hss cobalt drill bit|hss co drill bit|cobalt steel drill bit|cobalt steel drill|cobalt twist drill jobber|hss e cobalt drill|"
                    "cobalt metal drill bit|cobalt jobber twist drill|cobalt spiral drill",
    "spiral_tap": "spiral point machine screw tap|gun nose tap|spiral point hss tap|machine tap spiral point|spiral pointed machine tap|hss spiral point tap|chip driver tap|spiral point threading tap|gun point tap",
    "end_mill": "carbide endmill cutter|end milling cutter|carbide milling cutter end|solid carbide mill end|carbide end milling cutter|end mill carbide|solid carbide milling cutter|vhm end mill|"
                "carbide finger mill",
    "hole_saw": "hole saw bimetal|bimetal hole cutter|bimetal holesaw cutter|hole saw blade cutter|hole cutter saw|hole cutting saw|cup hole saw|bi metal hole cutter|metal hole saw|hole saw bi metal|crown saw|bi metal h saw|bimetal h saw",
    "hacksaw_blade": "blade for hack saw|hand hack saw blade|hacksaw replacement blade|metal hand saw blade hacksaw|spare hacksaw blade|h saw blade|hack blade",
    "recip_blade": "recipro saw blade|recipro blade|sawzall type blade|tiger saw blade|reciprocating power saw blade|reciprocal saw blade|saber blade|sabre blade|"
                   "bimetal reciprocating saw blade",
    "utility_blades": "stanley type blade|trimming knife blade|cutter knife blade|craft knife blade utility|utility knife spare blade|spare utility blade|spare knife blade|carton knife blade|trapezoid blade|trapezoidal blade|"
                      "utility cutter blade|knife replacement blade|universal knife blade",
    "step_drill": "stepped drill|stepped bit|stepped cone drill|cone cutter drill|step cone bit|step drill cutter|christmas tree drill bit|multi step drill bit|conical step drill|stepped cone bit|step type drill bit|unibit step drill|"
                  "sheet metal step drill|cone step drill|stage drill bit",
    "carbide_burr": "carbide burr bit|carbide rotary burr bit|die grinder bit carbide|carbide die grinder bit|carbide die grinder burr|tungsten carbide rotary burr|tungsten carbide rotary file|carbide deburring bit|tct burr|tc burr|"
                    "rotary burr carbide|carbide rotary cutter|carbide grinder burr|solid carbide burr|carbide burring bit|rotary file burr",
    "penetrating_oil": "penetrating oil aerosol|penetrating oil can|rust release oil|rust penetrating oil|freeing oil|bolt loosening spray|nut loosening spray|rust loosener|rust loosening spray|rust releasing spray|easing oil|"
                       "penetrating release oil|bolt release spray|release spray penetrating|release oil spray",
    "cutting_fluid": "metal cutting oil|cutting fluid oil|metalworking fluid|metal working fluid|drilling fluid metal|drilling and tapping fluid|cutting and tapping fluid|machining fluid|"
                     "threading oil|cutting lube|metal cutting lubricant|machining coolant|cooling lubricant cutting",
    "lithium_grease": "lithium grease cartridge tube|lithium based grease|lithium multi purpose grease|multipurpose lithium grease|lithium soap grease|general purpose lithium grease|cartridge of lithium grease|"
                      "tube of lithium grease|lithium grease refill|lithium lube cartridge",
    "moly_grease": "molybdenum disulphide grease cartridge|moly based grease|moly lube cartridge|cartridge of moly grease|tube of moly grease|molybdenum grease cartridge|moly disulfide grease|"
                   "molybdenum based grease|moly grease refill",
    "brake_cleaner": "brake cleaning fluid|brake cleaning aerosol|brake disc cleaner|brake and clutch cleaner|brake dust cleaner|brake parts cleaning spray|brake cleaner aerosol|brake cleaner can|brake clean spray|brake parts spray cleaner|"
                     "brake degreaser spray|brake cleaner fluid",
    "thread_locker": "thread lock fluid|thread lock liquid|thread locking liquid|thread lock compound|thread locking glue|screw lock adhesive|screw locking fluid|screw lock fluid|nut lock fluid|nut locking compound|threadlock adhesive|"
                     "threadlock fluid|thread locking agent|bolt locking compound|stud lock fluid|screw locker|threadlocker liquid|bolt thread locker",
    "anti_seize": "anti seize grease|anti seize lube|anti seizing compound|anti seizing paste|anti galling compound|anti seize assembly compound|anti seize lubricant paste|never seize compound|anti seize lubricating compound",
    "silicone_sealant": "silicone sealing compound|silicone sealant tube|silicone gasket sealant tube|silicone mastic|silicone joint sealant|silicone sealant cartridge|rtv silicone sealer|rtv silicone caulk|silicone sealer tube|silicone filler sealant|"
                        "silicone adhesive sealant",
    "contact_cleaner": "contact cleaning spray|electrical contact cleaning spray|electro contact cleaner|electro cleaner|contact spray|electrical parts cleaner|electrical cleaner spray|electronic cleaner spray|electronic contact spray|"
                       "contact cleaner aerosol|contact cleaner can|electrical switch cleaner|electrical contact cleaner spray|circuit board cleaner spray",
    "way_oil": "slideway lubricant|slideway lube|machine slideway oil|guideway oil|guide way oil|bed way oil|lathe way oil|slide oil machine|machine tool way oil|way lube oil|waylube oil|slide way lubricant|way oil machine",
    "hand_cleaner": "pumice hd cleaner|workshop hand cleaner|garage hand cleaner|industrial hand cleaner|pumice hand cleaner gel|pumice hand scrub|hand scrub pumice|gritty hand cleaner|mechanic hand soap|mechanics hand soap|"
                    "beaded hand cleaner|hand cleaning paste|hand wash paste|pumice hand cleaning paste",
    "marking_paint": "utility marking paint|utility marking spray|marking pt|spot marking paint|site marking paint|site marker paint|site marking spray|ground marking spray|surveyors marking paint|surveying marking paint|survey marker paint|inverted marking spray|marking aerosol paint|"
                     "construction marking paint|marking paint aerosol|marking spray can|line marker spray|spray marking paint|marking out paint|road marking spray paint|upside down marker paint",
    "cold_galv": "cold galv spray|cold galv paint|cold galvanising paint|galv spray|galv spray paint|galvanising spray paint|zinc rich galv spray|cold zinc spray|zinc primer spray galv|zinc galv spray|galvanizing repair spray|galv repair spray|"
                 "cold galvanizing aerosol|galvanizing paint spray|zinc rich cold galv spray|cold galv compound|zinc aerosol spray",
    "epoxy": "epoxy adhesive two part|epoxy glue two part|two pack epoxy|two pack epoxy adhesive|two component epoxy adhesive|two component epoxy glue|two part epoxy resin adhesive|epoxy syringe|twin tube epoxy|epoxy dual syringe|"
             "epoxy resin glue|two part epoxy resin glue|2k epoxy adhesive|2k epoxy|epoxy bonding adhesive",
    "dry_film_lube": "dry film lube spray|dry film coating spray lubricant|dry lube|dry lube spray|dry moly film spray|dry graphite lube spray|dry spray lubricant|dry lubricating film|dry film spray lube|dry film lubricating spray|dry lubricating spray",
    "rust_inhibitor": "rust inhibiting spray|rust inhibiting oil spray|rust inhibitor aerosol|corrosion preventive spray|corrosion preventative spray|corrosion protection spray|anti corrosion spray|anti corrosive spray|rust guard spray|"
                      "rust preventative spray|rust proofing spray|rust proof spray|rust protective spray|rust preventer spray|rust inhibiting fluid|rust protection aerosol|corrosion inhibiting spray|rust protection oil spray",
    "mig_wire": "mig welding filler wire|co2 mig wire|mig mag wire|mag welding wire|mag wire|gas shielded welding wire|solid welding wire|solid mig welding wire|wire for mig welding|wire for mig|"
                "mig steel wire|mig reel wire|welding wire mig|mig wire reel",
    "stick_electrode": "arc welding electrode rod|manual arc electrode|manual arc welding electrode|mma electrode|mma rod|mma welding rod|mma welding electrode|coated electrode|covered electrode|covered welding electrode|stick welding electrode rod|"
                       "stick electrode rod|arc welding stick|arc stick|electrode welding rod|welding stick electrode|arc welding rod electrode|stick weld rod|rod electrode",
    "tig_rod": "tig filler rod steel|tig filler wire rod|tig welding filler rod|tig welding filler wire|tig welding filler|filler rod tig|filler rod for tig|filler wire for tig|tig welding wire|argon welding rod|argon filler rod|wig rod|"
               "tig filler metal rod|steel tig rod|steel tig filler rod|gtaw filler|gtaw welding rod|rod for tig welding",
    "mig_tip": "mig torch tip|mig torch contact tip|mig gun contact tube|contact tube tip|current contact tip|mig welding contact tip|contact tip for mig|contact tip for mig gun|contact tip for mig torch|tip for mig gun|tip for mig torch|welding gun contact tip|"
               "mig gun tip contact|mig contact tube",
    "mig_nozzle": "mig gun gas nozzle|mig torch gas nozzle|mig torch shroud|mig gun shroud|mig gas shroud|gas shroud mig|nozzle for mig gun|nozzle for mig torch|gas nozzle for mig gun|gas nozzle for mig torch|welding gun nozzle|mig cone nozzle|"
                  "mig welding gun nozzle|mig gas cup",
    "welding_lens": "weld filter lens|welding helmet filter lens|welding helmet filter|welding mask lens|welding mask filter lens|welding hood filter lens|welding filter shade|welding shade filter|welding glass shade|welding glass filter|"
                    "welders lens|welders filter lens|welders filter glass|filter glass welding|filter lens for welding helmet|lens for welding helmet|filter lens for welding mask|helmet filter lens welding|welders shade lens|weld shade lens|"
                    "welding dark glass",
    "chipping_hammer": "slag chipping hammer|slagging hammer|deslagging hammer|welders slag hammer|welder chipping hammer|weld slag hammer|hammer chipping|chipping hammer welding|scaling hammer welding|welders chip hammer|"
                       "hammer for welding slag|slag removal hammer",
    "tip_cleaner": "nozzle cleaner set torch|torch nozzle cleaner set|cutting tip cleaner|cutting tip cleaner set|gas torch tip cleaner|gas torch tip cleaner set|welding torch tip cleaner|acetylene tip cleaner set|tip cleaner file set|"
                   "tip cleaning file set|tip cleaners|oxy tip cleaner set|nozzle tip cleaner set",
    "anti_spatter": "anti spatter aerosol|weld anti spatter spray|anti spatter weld spray|spatter release spray|anti splatter spray|anti splatter|welding anti splatter spray|welding spatter spray|spatter guard spray|spatter release|weld release spray|"
                    "anti spatter fluid spray|anti spatter welding spray|weld spatter release spray|anti spatter liquid spray|welding separation spray",
    "cable_tie": "cable wrap tie|zip tie cable|zip cable tie|cable strap tie|nylon cable strap|wiring tie|tie wrap cable|plastic tie wrap|nylon tie wrap|nylon zip tie cable|self locking cable tie|kabelbinder|cable binder|cable binding tie|"
                 "cable tie nylon|electrical tie wrap|electrical zip tie|tie wraps|cable tidy tie",
    "ring_terminal": "ring type wire terminal|ring style wire terminal|ring style terminal|stud ring terminal|ring crimp lug|ring cable lug|ring type terminal|ring type lug|crimp ring lug|ring crimp connector|ring terminal connector|ring tongue lug|ring wire terminal|ring eye terminal|eyelet crimp terminal|"
                     "ring end terminal|ring electrical terminal|ring crimp terminal connector|eye terminal|ring terminal crimp",
    "wire_connector": "twist wire connector|twist on wire nut connector|twist connector wire|wire twist cap|wire twist nut|wire nut connector|screw on wire nut|electrical wire nut|twist lock wire connector|spin on wire connector|"
                      "wire cap connector|electrical wire connector twist|twist on cable connector|merrette|wire marrette",
    "heat_shrink": "heat shrink tubing length|heat shrinking tube|heat shrinking tubing|heat shrinkable tube|heat shrinkable sleeve|heat shrinkable sleeving|heatshrink sleeve|heatshrink sleeving|heatshrink tube|shrink sleeve|shrink sleeving|shrink hose|"
                   "shrinking tube|shrinkable tube|shrinkable tubing|schrumpfschlauch|heat shrink hose",
    "air_hose": "rubber compressor hose|rubber compressed air hose|rubber airline hose|airline hose|air line rubber hose|rubber air line|rubber pneumatic hose|rubber shop air hose|air compressor rubber hose|compressor air hose|hose for compressed air|"
                "hose for air compressor|air hose rubber|air supply hose|air tool hose|rubber air compressor hose|air pressure hose",
    "pvc_tubing": "clear flexible pvc tubing|clear flexible pvc tube|clear flexible pvc hose|clear pvc pipe flexible|transparent pvc hose|transparent pvc tube|transparent pvc tubing|transparent tube|transparent plastic tubing|transparent vinyl tubing|"
                  "transparent vinyl tube|see through hose|see through tubing|see through tube|clear plastic hose|clear plastic tube|clear flexible hose|clear flexible tube|clear pvc flexible hose|crystal clear pvc tube|"
                  "vinyl clear tubing|vinyl clear hose|clear soft pvc hose",
    "pu_tubing": "polyurethane air tube|polyurethane pneumatic tubing|polyurethane pneumatic tube|polyurethane airline tube|polyurethane airline tubing|polyurethane air line|pu pneumatic tube|pu pneumatic tubing|pu air tube|pu air line|pu airline|"
                 "pu airline tube|pur tube|pur tubing|pur hose|polyurethane air hose tubing|polyurethane plastic tubing|pu plastic tube",
    "wire_rope": "galvanized wire rope|galvanized steel rope|galvanized steel wire rope|steel rope galvanized|galvanized aircraft wire rope|wire rope cable|steel wire rope galvanized|gi wire rope|galvanized rope wire|"
                 "wire rope steel|galv steel cable|galvanized wire rope cable|drahtseil",
    "proof_chain": "proof coil link chain|proof coil chain link|common proof coil|common coil chain|proof coil welded chain|welded coil chain|steel proof coil chain",
    "hydraulic_hose": "hydraulic pressure hose|hydraulic hose pipe|hydraulic flexible hose|hydraulic hose rubber|rubber hydraulic hose|hydraulic hose by the foot|hydraulic pipe flexible|"
                      "flexible hydraulic hose|hydraulic oil hose|hose hydraulic|hydraulics hose",
    "ball_bearing": "deep groove ball race|ball race|ball race bearing|single row ball bearing|single row deep groove ball bearing|single row radial ball bearing|grooved ball bearing|deep groove radial bearing|radial deep groove ball bearing|"
                    "dgbb|kugellager bearing|bearing deep groove",
    "v_belt": "vee drive belt|v drive belt section a|classical vee belt|a section vee belt|industrial v belt|rubber v belt|v belt rubber|v belt drive|vee rope|v rope belt|keilriemen|machine v belt|v type belt|belt v type|"
              "vee type belt|v shaped belt",
    "pillow_block": "ucp bearing|ucp bearing unit|ucp pillow block|ucp pillow block bearing|pedestal bearing|pedestal bearing unit|pedestal block bearing|plummer block bearing unit|plummer block unit|pillow bearing|pillow bearing block|"
                    "cast iron pillow block bearing|bearing pillow block|bearing pedestal|bearing plummer block|stehlager",
    "roller_chain": "roller chain simplex|simplex roller chain|simplex chain|drive roller chain|power transmission chain|transmission roller chain|chain drive roller|ansi roller drive chain|single row roller chain|roller type chain|sprocket chain|"
                    "simplex drive chain|bush roller chain|rollenkette",
    "chain_link": "roller chain joining link|chain joiner|chain joiner link|roller chain joiner|chain split link|roller chain split link|spring clip connecting link|roller chain spring link|connecting link chain|chain coupling link|"
                  "split link roller chain|connecting link for chain|master link for chain|joining link for roller chain|joining link for chain|chain clip link",
    "o_ring": "o ring rubber|round rubber ring seal|oring seal|o ring gasket|o seal ring|toroidal ring seal|rubber oring|rubber o seal|o ring sealing|sealing o ring|o ring dash|toroidal seal|nitrile rubber o ring|rundring",
    "shaft_collar": "shaft collar with grub screw|shaft stop collar|shaft locating collar|set screw type shaft collar|shaft retaining collar|collar for shaft|set collar for shaft|shaft locking collar|adjusting ring shaft|set ring shaft|"
                    "locating collar|stop collar|shaft ring collar|collar shaft|stop collar shaft|grub screw collar|grub screw shaft collar|stellring",
    "shop_rags": "cotton wiping rag|cotton wiper rag|workshop rag|cotton cleaning rag|cotton cloth rag|cotton waste rag|industrial wiping rag|cotton wiper|machine wiping cloth cotton|bag of cotton rag|cleaning rag cotton|"
                 "workshop wiping rag|industrial rag|mechanics rag|putzlappen",
    "floor_sweep": "floor sweeping powder|sweeping powder|sweep powder|dust control sweeping compound|dust sweeping compound|floor dust compound|floor cleaning sweeping compound|warehouse sweeping compound|"
                   "floor sweep powder",
    "oil_dry": "oil absorbing granules|absorbent granule|absorbent clay granules|oil absorber granules|oil absorbing clay|clay oil absorbent|spill granules|oil spill granules|oil spill absorbent granules|oil granules absorbent|floor absorbent granules|"
               "oil binder|oil binding granules|oil sweep absorbent|granulated oil absorbent|granulated absorbent|absorbent for oil spill|floor dry absorbent|oil dry granules",
    "trash_liner": "bin liner bag|dustbin liner|dustbin bag|rubbish sack|refuse sack liner|garbage bin liner|garbage can bag|trash can bag|waste bag|waste bin liner|waste bin bag|waste sack|rubbish bin liner|rubbish bin bag|trash sack|garbage sack|"
                   "drum trash liner|garbage bin bag|garbo bag",
    "push_broom": "warehouse push broom|yard broom|platform broom|floor sweeping broom|factory broom|push type broom|workshop broom|sweeping broom floor|floor push broom|garage broom|industrial push broom|industrial broom|"
                  "wide floor broom",
    "spray_bottle": "spray bottle trigger|trigger sprayer with bottle|hand spray bottle|plastic spray bottle|empty spray bottle|trigger spray|refillable spray bottle|spritzer bottle|atomiser bottle|atomizer bottle|squirt bottle trigger|"
                    "bottle with spray trigger|bottle with spray head|mist spray bottle",
    "steel_funnel": "funnel steel|metal oil funnel|workshop funnel steel|steel oil funnel|funnel metal|metal workshop funnel|sheet metal funnel",
    "paint_marker": "paint marker pen|marking paint pen|industrial paint marker|metal paint marker|paint marker industrial|steel paint marker|paint marking marker|oil based paint marker|paint stick pen|"
                    "valve action paint marker",
}
