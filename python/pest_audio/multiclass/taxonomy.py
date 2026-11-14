"""Label mapping from public dataset labels to the OpenRover pest-sound classes.

DESIGN: classes follow the data. A class ships only if it has disjoint train,
validation and test sources (checked by splits.check_class_support).
"""

# Insect genera seen in InsectSet32 and InsectSet66, by family.
INSECT_GENERA = {
    'cicada': ['Platypleura', 'Yoyetta', 'Galanga', 'Aleeta', 'Cicada', 'Clinopsalta',
               'Atrapsalta', 'Neotibicen', 'Psaltoda', 'Popplepsalta', 'Cyclochila',
               'Diceroprocta', 'Azanicada', 'Brevisiana', 'Kikihia', 'Myopsalta', 'Pycna'],
    'cricket': ['Gryllus', 'Acheta', 'Nemobius', 'Oecanthus', 'Melanogryllus',
                'Eumodicogryllus'],
    'katydid': ['Tettigonia', 'Conocephalus', 'Roeseliana', 'Decticus', 'Ephippiger',
                'Pholidoptera', 'Gampsocleis', 'Platycleis', 'Metrioptera', 'Barbitistes',
                'Leptophyes', 'Phaneroptera', 'Tylopsis', 'Eupholidoptera', 'Ruspolia',
                'Bicolorana'],
    'grasshopper': ['Chorthippus', 'Stenobothrus', 'Omocestus', 'Gomphocerippus',
                    'Pseudochorthippus', 'Myrmeleotettix', 'Chrysochraon', 'Gomphocerus',
                    'Stauroderus'],
}

ESC50_MAP = {
    'crickets': 'cricket', 'insects': 'flying_insect',
    'frog': 'frog', 'crow': 'crow', 'dog': 'dog',
    'cow': 'livestock', 'pig': 'livestock', 'sheep': 'livestock',
    'rooster': 'livestock', 'hen': 'livestock',
    'chirping_birds': 'other_bird',
    'rain': 'rain', 'thunderstorm': 'rain', 'wind': 'wind',
    'engine': 'machinery', 'chainsaw': 'machinery', 'hand_saw': 'machinery',
    'helicopter': 'machinery', 'airplane': 'machinery', 'train': 'machinery',
    'laughing': 'human', 'crying_baby': 'human', 'coughing': 'human',
    'sneezing': 'human', 'snoring': 'human', 'breathing': 'human',
    'footsteps': 'human', 'clapping': 'human',
}
ESC50_OTHER = ['cat', 'church_bells', 'clock_alarm', 'clock_tick', 'can_opening',
               'door_wood_creaks', 'door_wood_knock', 'drinking_sipping', 'glass_breaking',
               'keyboard_typing', 'mouse_click', 'pouring_water', 'sea_waves',
               'toilet_flush', 'water_drops', 'crackling_fire', 'fireworks',
               'brushing_teeth', 'car_horn', 'siren', 'vacuum_cleaner', 'washing_machine']

# iNaturalist taxon query name to class. Filled from the counts we can support.
INAT_MAP = {
    'Procyon lotor': 'raccoon',
    'Canis latrans': 'coyote',
    'Corvus brachyrhynchos': 'crow',
    'Sturnus vulgaris': 'starling',
    'Anura': 'frog',
    'Agelaius phoeniceus': 'blackbird',
    'Odocoileus virginianus': 'deer',
    'Sus scrofa': 'wild_boar',
}

DISPLAY = {
    'cicada': 'Cicada', 'cricket': 'Cricket', 'katydid': 'Katydid (bush cricket)',
    'grasshopper': 'Grasshopper', 'flying_insect': 'Flying insect buzz',
    'mosquito': 'Mosquito', 'raccoon': 'Raccoon', 'coyote': 'Coyote',
    'deer': 'White-tailed deer', 'wild_boar': 'Wild boar or feral hog',
    'crow': 'Crow', 'starling': 'European starling', 'blackbird': 'Red-winged blackbird',
    'other_bird': 'Other bird', 'frog': 'Frog or toad', 'dog': 'Dog',
    'livestock': 'Livestock or poultry', 'rain': 'Rain', 'wind': 'Wind',
    'machinery': 'Engine or machinery', 'human': 'Human sounds or speech',
    'other_background': 'Other background',
}

BACKGROUND = {'rain', 'wind', 'machinery', 'human', 'other_background'}


def insect_class(species):
    """InsectSet species string (genus and epithet concatenated) to class."""
    best = None
    for cls, genera in INSECT_GENERA.items():
        for g in genera:
            if species.startswith(g) and (best is None or len(g) > len(best[1])):
                best = (cls, g)
    if best is None:
        raise KeyError(f'unmapped insect species: {species}')
    return best[0]


def esc50_class(category):
    if category in ESC50_MAP:
        return ESC50_MAP[category]
    if category in ESC50_OTHER:
        return 'other_background'
    raise KeyError(f'unmapped ESC-50 category: {category}')


def inat_class(taxon_query):
    return INAT_MAP[taxon_query]
