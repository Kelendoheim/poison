"""Built-in per-topic start sites and link keywords (v1).

Large, ad-supported sites are preferred: they carry the trackers that Poison
aims to feed. A signed remote feed will replace this list later.
"""

from __future__ import annotations

TOPIC_SITES: dict[str, tuple[str, ...]] = {
    "hiking": (
        "https://www.rei.com/learn/expert-advice/hiking.html",
        "https://www.backpacker.com/",
        "https://www.alltrails.com/",
    ),
    "camping": (
        "https://www.rei.com/learn/expert-advice/camping.html",
        "https://thedyrt.com/magazine/",
        "https://koa.com/",
    ),
    "birdwatching": (
        "https://www.allaboutbirds.org/",
        "https://www.audubon.org/",
        "https://www.birdwatchingdaily.com/",
    ),
    "fishing": (
        "https://www.takemefishing.org/",
        "https://fieldandstream.com/fishing",
        "https://www.bassmaster.com/",
    ),
    "gardening": (
        "https://www.bhg.com/gardening/",
        "https://www.almanac.com/gardening",
        "https://www.gardeningknowhow.com/",
    ),
    "national_parks": (
        "https://www.nps.gov/",
        "https://www.nationalparks.org/",
        "https://www.outsideonline.com/adventure-travel/national-parks/",
    ),
    "baking": (
        "https://www.kingarthurbaking.com/recipes",
        "https://sallysbakingaddiction.com/",
        "https://www.allrecipes.com/recipes/156/bread/",
    ),
    "bbq": (
        "https://amazingribs.com/",
        "https://www.traeger.com/recipes",
        "https://heygrillhey.com/",
    ),
    "plant_based_cooking": (
        "https://minimalistbaker.com/",
        "https://www.forksoverknives.com/recipes/",
        "https://www.noracooks.com/",
    ),
    "coffee": (
        "https://www.homegrounds.co/",
        "https://sprudge.com/",
        "https://perfectdailygrind.com/",
    ),
    "home_brewing": (
        "https://homebrewersassociation.org/",
        "https://byo.com/",
        "https://www.northernbrewer.com/",
    ),
    "weeknight_recipes": (
        "https://www.allrecipes.com/",
        "https://www.budgetbytes.com/",
        "https://www.delish.com/",
    ),
    "pc_building": (
        "https://www.tomshardware.com/",
        "https://pcpartpicker.com/guide/",
        "https://www.pcgamer.com/hardware/",
    ),
    "smart_home": (
        "https://www.theverge.com/smart-home",
        "https://www.cnet.com/home/smart-home/",
        "https://www.pcworld.com/",
    ),
    "retro_gaming": (
        "https://retrorgb.com/",
        "https://www.timeextension.com/",
        "https://racketboy.com/",
    ),
    "mechanical_keyboards": (
        "https://www.keychron.com/",
        "https://www.rtings.com/keyboard",
        "https://drop.com/mechanical-keyboards/home",
    ),
    "photography_gear": (
        "https://www.dpreview.com/",
        "https://petapixel.com/",
        "https://www.bhphotovideo.com/explora/photography",
    ),
    "soccer": (
        "https://www.espn.com/soccer/",
        "https://www.goal.com/en-us",
        "https://www.mlssoccer.com/",
    ),
    "basketball": (
        "https://www.espn.com/nba/",
        "https://www.nba.com/news",
        "https://bleacherreport.com/nba",
    ),
    "cycling": (
        "https://www.bicycling.com/",
        "https://www.cyclingweekly.com/",
        "https://www.bikeradar.com/",
    ),
    "running": (
        "https://www.runnersworld.com/",
        "https://www.irunfar.com/",
        "https://www.runnersworld.com/training/",
    ),
    "golf": (
        "https://www.golfdigest.com/",
        "https://golf.com/",
        "https://www.pgatour.com/news",
    ),
    "formula_1": (
        "https://www.formula1.com/en/latest",
        "https://www.autosport.com/f1/",
        "https://www.the-race.com/category/formula-1/",
    ),
    "classical_music": (
        "https://www.classicfm.com/",
        "https://www.gramophone.co.uk/",
        "https://www.wqxr.org/",
    ),
    "jazz": (
        "https://www.allaboutjazz.com/",
        "https://www.jazztimes.com/",
        "https://downbeat.com/",
    ),
    "film": (
        "https://www.indiewire.com/",
        "https://www.rogerebert.com/",
        "https://letterboxd.com/films/popular/",
    ),
    "theater": (
        "https://www.broadway.com/",
        "https://playbill.com/",
        "https://www.broadwayworld.com/",
    ),
    "poetry": (
        "https://www.poetryfoundation.org/",
        "https://poets.org/",
        "https://www.newyorker.com/magazine/poems",
    ),
    "anime": (
        "https://www.crunchyroll.com/news",
        "https://www.animenewsnetwork.com/",
        "https://myanimelist.net/",
    ),
    "knitting": (
        "https://www.lionbrand.com/",
        "https://www.purlsoho.com/create/",
        "https://www.yarnspirations.com/",
    ),
    "woodworking": (
        "https://www.finewoodworking.com/",
        "https://www.popularwoodworking.com/",
        "https://www.woodcraft.com/",
    ),
    "pottery": (
        "https://ceramicartsnetwork.org/",
        "https://www.thesprucecrafts.com/pottery-4162364",
        "https://thepotterywheel.com/",
    ),
    "model_trains": (
        "https://www.trains.com/mrr/",
        "https://modeltrainstuff.com/",
        "https://walthers.com/",
    ),
    "interior_design": (
        "https://www.architecturaldigest.com/",
        "https://www.apartmenttherapy.com/",
        "https://www.housebeautiful.com/",
    ),
    "diy_repair": (
        "https://www.familyhandyman.com/",
        "https://www.thisoldhouse.com/",
        "https://www.bobvila.com/",
    ),
    "home_organization": (
        "https://www.thespruce.com/",
        "https://www.containerstore.com/",
        "https://www.goodhousekeeping.com/home/organizing/",
    ),
    "budget_travel": (
        "https://www.nomadicmatt.com/",
        "https://thepointsguy.com/",
        "https://www.lonelyplanet.com/",
    ),
    "road_trips": (
        "https://roadtrippers.com/",
        "https://www.roadsideamerica.com/",
        "https://www.travelandleisure.com/trip-ideas/road-trips",
    ),
    "cruises": (
        "https://www.cruisecritic.com/",
        "https://www.royalcaribbean.com/",
        "https://www.cruisehive.com/",
    ),
    "classic_cars": (
        "https://www.hemmings.com/",
        "https://www.hagerty.com/media/",
        "https://bringatrailer.com/",
    ),
    "electric_vehicles": (
        "https://electrek.co/",
        "https://insideevs.com/",
        "https://www.caranddriver.com/ev/",
    ),
    "motorcycles": (
        "https://www.cycleworld.com/",
        "https://www.revzilla.com/common-tread",
        "https://www.motorcycle.com/",
    ),
    "dogs": (
        "https://www.akc.org/",
        "https://www.rover.com/blog/",
        "https://www.chewy.com/b/dog-288",
    ),
    "cats": (
        "https://www.catster.com/",
        "https://www.chewy.com/b/cat-325",
        "https://icatcare.org/",
    ),
    "aquariums": (
        "https://www.aquariumcoop.com/blogs/aquarium",
        "https://www.fishlore.com/",
        "https://www.aquariumcoop.com/",
    ),
    "astronomy": (
        "https://skyandtelescope.org/",
        "https://www.space.com/",
        "https://earthsky.org/",
    ),
    "world_history": (
        "https://www.history.com/",
        "https://www.smithsonianmag.com/category/history/",
        "https://www.worldhistory.org/",
    ),
    "paleontology": (
        "https://www.nhm.ac.uk/discover.html",
        "https://www.sci.news/paleontology",
        "https://www.amnh.org/explore",
    ),
    "language_learning": (
        "https://www.fluentu.com/blog/",
        "https://www.babbel.com/en/magazine",
        "https://www.lingq.com/blog/",
    ),
}

TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "hiking": ("hike", "hiking", "trail", "trek", "backpack"),
    "camping": ("camp", "camping", "tent", "campground", "rv"),
    "birdwatching": ("bird", "birding", "warbler", "owl", "hawk", "feeder"),
    "fishing": ("fish", "fishing", "bass", "trout", "lure", "reel"),
    "gardening": ("garden", "plant", "seed", "soil", "vegetable", "flower", "grow"),
    "national_parks": ("park", "parks", "national", "trail", "ranger"),
    "baking": ("bake", "baking", "bread", "cake", "cookie", "dough", "pie"),
    "bbq": ("bbq", "grill", "smoke", "smoker", "rib", "brisket"),
    "plant_based_cooking": ("vegan", "plant", "tofu", "lentil", "recipe"),
    "coffee": ("coffee", "espresso", "brew", "bean", "roast"),
    "home_brewing": ("brew", "beer", "hops", "ale", "lager", "yeast"),
    "weeknight_recipes": ("recipe", "dinner", "easy", "quick", "chicken", "pasta"),
    "pc_building": ("gpu", "cpu", "build", "motherboard", "pc", "ssd"),
    "smart_home": ("smart", "home", "alexa", "thermostat", "camera", "hub"),
    "retro_gaming": ("retro", "nes", "snes", "sega", "console", "emulat"),
    "mechanical_keyboards": ("keyboard", "switch", "keycap", "mechanical"),
    "photography_gear": ("camera", "lens", "photo", "mirrorless", "review"),
    "soccer": ("soccer", "football", "league", "goal", "transfer", "mls"),
    "basketball": ("nba", "basketball", "game", "playoff", "draft"),
    "cycling": ("bike", "cycling", "ride", "gravel", "road"),
    "running": ("run", "running", "marathon", "race", "training", "shoe"),
    "golf": ("golf", "club", "course", "swing", "pga"),
    "formula_1": ("f1", "formula", "grand prix", "race", "driver"),
    "classical_music": ("classical", "symphony", "orchestra", "concerto", "composer"),
    "jazz": ("jazz", "album", "saxophone", "trio", "quartet"),
    "film": ("film", "movie", "review", "director", "cinema"),
    "theater": ("broadway", "show", "musical", "theater", "theatre", "tickets"),
    "poetry": ("poem", "poetry", "poet", "verse"),
    "anime": ("anime", "manga", "season", "episode"),
    "knitting": ("knit", "yarn", "pattern", "crochet", "sweater"),
    "woodworking": ("wood", "woodworking", "joinery", "router", "table", "project"),
    "pottery": ("pottery", "clay", "glaze", "kiln", "wheel", "ceramic"),
    "model_trains": ("train", "model", "layout", "ho scale", "locomotive"),
    "interior_design": ("design", "interior", "room", "decor", "living"),
    "diy_repair": ("repair", "diy", "fix", "install", "tool", "how to"),
    "home_organization": ("organiz", "storage", "closet", "declutter", "pantry"),
    "budget_travel": ("travel", "budget", "cheap", "guide", "itinerary", "destination"),
    "road_trips": ("road trip", "drive", "route", "roadside", "attraction"),
    "cruises": ("cruise", "ship", "port", "caribbean", "alaska"),
    "classic_cars": ("classic", "car", "restoration", "auction", "vintage"),
    "electric_vehicles": ("ev", "electric", "tesla", "battery", "charging"),
    "motorcycles": ("motorcycle", "bike", "ride", "helmet", "harley"),
    "dogs": ("dog", "puppy", "breed", "training"),
    "cats": ("cat", "kitten", "feline", "litter"),
    "aquariums": ("aquarium", "fish", "tank", "planted", "shrimp"),
    "astronomy": ("astronomy", "telescope", "planet", "star", "eclipse", "moon"),
    "world_history": ("history", "war", "ancient", "empire", "medieval"),
    "paleontology": ("dinosaur", "fossil", "paleontology", "prehistoric"),
    "language_learning": ("language", "learn", "spanish", "french", "vocabulary"),
}
