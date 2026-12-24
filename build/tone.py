"""Which colour would a real scanner show?

    0 orange  cloth, food, wood, paper, leather
    1 blue    metal and electronics
    2 green   glass, plastic, liquids

It's a guess: first from a material in the product's name, then from what kind of thing it is.
"""
import re

BLUE = set("""ring necklace earring bracelet necklacebraceletanklet jewelry charm watch clock lamp lamps light lighting lighter bulb hardware handle lock safe faucet hinge screwdriver wrench pliers
drill bits scissors knife blade saw stapler tools tool multitool flatware utensil pan ovens oven casseroles cooker cookers toaster blender processor mixer juicer slicer kettle boiler griddle stove burner grill microwave refrigerator
refrigeration appliance appliances fan humidifier dehumidifier conditioner_air cable electronic electronics electric battery charging adapter hub computer component keyboards mouse drive memory monitor projector camera tripod
microphone headphones speaker speakers audio radio receiver antenna remote power system device wheel ladder rack towel_holder paper_holder microscopes scale gauge machine opener instrument mechanical auto_part vacuum iron sound flash""".split())
GREEN = set("""case cover_phone protector bottle jar jars cup pitcher vase drinkware glass glasses eyewear sunglasses mirror planter bucket bin can_trash box_storage container storage suitcase luggage toy toys figure slime blocks block pacifier
filament dishware bowl plate drinking straw shampoo cleaning cleaner detergent soap skin beauty moisturizer mouthwash sunscreen conditioner vitamin medication supplement health water juice drink wine vinegar oil sauce dressing
wipe bag_waste plumbing toothbrush comb hose tub toilet dispenser pump lens lenses goggle goggles ink pen label cosmetic lip hair honey""".split())
METAL = re.compile(r'\b(steel|metal|iron|alumini?um|brass|bronze|copper|chrome|nickel|titanium|sterling|silver-plated|gold-plated|platinum|gold vermeil|1\dk|usb|hdmi|led|bluetooth|wireless|lithium|surge|volt)\b')
CLEAR = re.compile(r'\b(plastic|glass|crystal mug|acrylic|silicone|vinyl|pvc|tpu|polycarbonate|ceramic|porcelain|stoneware|earthenware|gel|liquid|serum|lotion|spray)\b')
CLOTH = re.compile(r'\b(wood|wooden|oak|pine|walnut|teak|bamboo|cotton|linen|wool|leather|suede|velvet|fabric|upholstered|canvas|jute|down-filled|microfiber|polyester|paper|cardboard|snack|organic|ground coffee|whole bean)\b')
PAIRS = {'air conditioner': 1, 'trash can': 2, 'waste bag': 2, 'cellular phone case': 2, 'screen protector': 2, 'storage box': 2, 'storage bag': 2, 'food storage bag': 2, 'towel holder': 1, 'toilet paper holder': 1, 'paper towel holder': 1,
         'conditioner': 2, 'exercise mat': 2, 'furniture cover': 0, 'shipping box': 0, 'jewelry storage': 0, 'camera bags and cases': 0, 'cosmetic case': 0, 'home bed and bath': 0, 'health personal care': 2, 'cabinet': 0,
         'pet supplies': 0, 'sporting goods': 1, 'auto accessory': 1, 'office products': 0, 'kitchen': 1, 'janitorial supply': 2, 'food service supply': 2, 'computer add on': 1, 'clothes rack': 1, 'clothes hanger': 0, 'bottle rack': 1}


def tone(kind, name):
    kind, name = kind.lower().replace('_', ' ').replace('fine', '').strip(), name.lower()
    for i, rule in ((1, METAL), (2, CLEAR), (0, CLOTH)):
        if rule.search(name[:110]): return i
    if kind in PAIRS: return PAIRS[kind]
    words = set(kind.replace('fashion', '').split())
    return 1 if words & BLUE else 2 if words & GREEN else 0
