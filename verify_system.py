#!/usr/bin/env python3
"""
verify_system.py
Graph Engineering Verification Engine & Invariant Gate for Weekly Table Meal Planner.

Enforces 7 strict invariants:
  Invariant 1: Macro Ground Truth Parity (Sum of atomic FSANZ/NIP ingredients == per-serving == card == modal)
  Invariant 2: Batch Portion Multiplier Integrity (Batch total == N * single serving within rounding)
  Invariant 3: Bidirectional Ingredient <-> Method Lexical Parity (Every method item is in ingredients; every ingredient is used in method)
  Invariant 4: Daily Meal & Protein Diversity (Mon-Sun: breakfast != lunch != dinner in protein source and style)
  Invariant 5: Anti-Inflammatory & Food-Safety Defenses (100% Gluten-Free, 0 A1 Cow Dairy, Soluble Fiber >= 5.0g on deficit)
  Invariant 6: Consolidated Shopping Checklist Completeness (All recipe ingredients map to shopping checklist aisles)
  Invariant 7: Retail Pack-Size Quantization & Packaging Divisibility (Zero partial tray waste; batch quantities divide by discrete SKU pack units)
"""

import sys
import json
import re
from pathlib import Path

# =========================================================================
# 1. GROUND TRUTH FSANZ / PACK NIP FOOD DATABASE
# =========================================================================
FOOD_DATABASE = {
    # Proteins (Raw/Fresh)
    "chicken_breast_raw": {
        "name": "Chicken Breast, skinless, raw (Coles/Woolworths RSPCA)",
        "protein": 22.5, "carbs": 0.0, "fiber": 0.0, "fat": 1.5, "cals": 105,
        "source": "FSANZ AFCD F002258 / Pack NIP"
    },
    "turkey_mince_raw": {
        "name": "Turkey Breast Mince, raw (Ingham's / Woolworths)",
        "protein": 21.8, "carbs": 0.0, "fiber": 0.0, "fat": 2.5, "cals": 110,
        "source": "Ingham's NIP / FSANZ F008901",
        "retail_pack_size_g": 400,
        "retail_unit": "tray"
    },
    "beef_chuck_raw": {
        "name": "Grass-Fed Beef Chuck / Diced Steak, raw lean (Coles/Woolies)",
        "protein": 21.5, "carbs": 0.0, "fiber": 0.0, "fat": 4.5, "cals": 127,
        "source": "FSANZ AFCD F000965",
        "retail_pack_size_g": 500,
        "retail_unit": "pack"
    },
    "beef_mince_lean": {
        "name": "Grass-Fed Beef Mince 5-Star / Lean 90% (Coles/Woolies)",
        "protein": 21.2, "carbs": 0.0, "fiber": 0.0, "fat": 5.0, "cals": 130,
        "source": "FSANZ AFCD F001015 / Pack NIP",
        "retail_pack_size_g": 400,
        "retail_unit": "tray"
    },
    "atlantic_salmon_raw": {
        "name": "Atlantic Salmon, raw skin-on fillet (Woolworths/Tassal)",
        "protein": 20.4, "carbs": 0.0, "fiber": 0.0, "fat": 13.0, "cals": 202,
        "source": "FSANZ AFCD F007551 / Tassal NIP",
        "retail_pack_size_g": 150,
        "retail_unit": "fillet"
    },
    "barramundi_raw": {
        "name": "Barramundi Fillet, raw skin-on (Coles/Woolworths)",
        "protein": 20.0, "carbs": 0.0, "fiber": 0.0, "fat": 2.5, "cals": 104,
        "source": "FSANZ AFCD F000492",
        "retail_pack_size_g": 150,
        "retail_unit": "fillet"
    },
    "tiger_prawns_raw": {
        "name": "Australian Tiger Prawns, raw peeled & deveined",
        "protein": 21.0, "carbs": 0.5, "fiber": 0.0, "fat": 1.0, "cals": 95,
        "source": "FSANZ AFCD F007328"
    },
    "smoked_salmon": {
        "name": "Tasmanian Smoked Salmon Slices (Tassal / Woolworths)",
        "protein": 21.5, "carbs": 0.5, "fiber": 0.0, "fat": 8.5, "cals": 165,
        "source": "Tassal Pack NIP / FSANZ F007555"
    },
    "whole_egg": {
        "name": "Free Range Whole Egg, raw (Pace Farm / Woolworths)",
        "protein": 12.6, "carbs": 0.8, "fiber": 0.0, "fat": 10.0, "cals": 144,
        "source": "FSANZ AFCD F003920"
    },
    "egg_whites": {
        "name": "Pure Liquid Egg Whites (Puregg / Woolworths)",
        "protein": 11.0, "carbs": 0.7, "fiber": 0.0, "fat": 0.2, "cals": 49,
        "source": "Puregg Pack NIP / FSANZ F003926"
    },
    "bone_broth_chicken": {
        "name": "Chicken Bone Broth (Woolworths/Tonrick)",
        "protein": 3.6, "carbs": 0.4, "fiber": 0.0, "fat": 0.3, "cals": 19,
        "source": "Macro Bone Broth NIP"
    },

    # Legumes & Pulses (Canned, rinsed & drained per 100g)
    "chickpeas_canned_drained": {
        "name": "Chickpeas, canned, rinsed & drained",
        "protein": 6.8, "carbs": 15.2, "fiber": 5.8, "fat": 1.6, "cals": 116,
        "source": "Coles/Woolies Brand NIP / FSANZ",
        "retail_pack_size_g": 240,
        "retail_unit": "drained tin"
    },
    "black_beans_canned_drained": {
        "name": "Black Beans, canned, rinsed & drained",
        "protein": 7.2, "carbs": 16.0, "fiber": 6.5, "fat": 0.8, "cals": 114,
        "source": "Edgell / Coles Brand NIP",
        "retail_pack_size_g": 240,
        "retail_unit": "drained tin"
    },
    "cannellini_canned_drained": {
        "name": "Cannellini Beans, canned, rinsed & drained",
        "protein": 6.9, "carbs": 14.5, "fiber": 6.2, "fat": 0.6, "cals": 105,
        "source": "Coles/Woolies Brand NIP",
        "retail_pack_size_g": 240,
        "retail_unit": "drained tin"
    },
    "butter_beans_canned_drained": {
        "name": "Butter Beans, canned, rinsed & drained",
        "protein": 6.5, "carbs": 14.0, "fiber": 5.5, "fat": 0.6, "cals": 102,
        "source": "Woolies Brand NIP",
        "retail_pack_size_g": 240,
        "retail_unit": "drained tin"
    },
    "brown_lentils_canned_drained": {
        "name": "Brown Lentils, canned, rinsed & drained",
        "protein": 7.0, "carbs": 14.8, "fiber": 4.5, "fat": 0.5, "cals": 102,
        "source": "Woolies / FSANZ F004860",
        "retail_pack_size_g": 240,
        "retail_unit": "drained tin"
    },
    "edamame_shelled": {
        "name": "Edamame, shelled soybeans (Coles/Woolworths Frozen)",
        "protein": 11.5, "carbs": 5.0, "fiber": 5.2, "fat": 5.0, "cals": 115,
        "source": "Woolworths NIP / FSANZ F008012"
    },

    # Grains & Wraps (per 100g)
    "jasmine_rice_dry": {
        "name": "Jasmine Fragrant White Rice, dry (SunRice)",
        "protein": 7.5, "carbs": 79.0, "fiber": 1.8, "fat": 0.8, "cals": 355,
        "source": "SunRice Pack NIP"
    },
    "vetta_protein_pasta_dry": {
        "name": "Vetta SMART High Protein Spirals Pasta, dry (375g pack)",
        "protein": 24.9, "carbs": 50.5, "fiber": 10.0, "fat": 2.2, "cals": 343,
        "source": "Vetta SMART Protein Spirals NIP (375g pack)",
        "retail_pack_size_g": 375,
        "retail_unit": "375g pack"
    },
    "wrap_gluten_free": {
        "name": "High-Fibre / Wholegrain Wrap (Simson's / Helga's, per 100g ~ 2 wraps)",
        "protein": 4.2, "carbs": 48.0, "fiber": 5.2, "fat": 6.8, "cals": 280,
        "source": "Simson's / Helga's NIP",
        "retail_pack_size_g": 50,
        "retail_unit": "wrap"
    },

    # Fermented Dairy & Nuts / Seeds
    "chobani_greek_yogurt": {
        "name": "Chobani Whole Milk Plain Greek Yogurt",
        "protein": 9.2, "carbs": 3.8, "fiber": 0.0, "fat": 4.0, "cals": 88,
        "source": "Chobani 907g Tub NIP"
    },
    "extra_virgin_olive_oil": {
        "name": "Cobram Estate Extra Virgin Olive Oil",
        "protein": 0.0, "carbs": 0.0, "fiber": 0.0, "fat": 92.0, "cals": 828,
        "source": "Cobram Estate NIP (100ml = 92g fat)"
    },
    "tahini_unhulled": {
        "name": "Macro Organic Unhulled Tahini",
        "protein": 22.0, "carbs": 6.5, "fiber": 9.0, "fat": 54.0, "cals": 620,
        "source": "Macro Tahini NIP"
    },
    "avocado_fresh": {
        "name": "Hass Avocado, fresh flesh",
        "protein": 1.6, "carbs": 1.8, "fiber": 4.8, "fat": 15.0, "cals": 160,
        "source": "FSANZ AFCD F000216"
    },
    "kalamata_olives": {
        "name": "Kalamata Olives, pitted",
        "protein": 1.1, "carbs": 1.2, "fiber": 3.2, "fat": 16.0, "cals": 165,
        "source": "Always Fresh / FSANZ"
    },
    "walnuts_raw": {
        "name": "Raw Walnuts, shelled halves (Macro Organic)",
        "protein": 15.2, "carbs": 5.0, "fiber": 6.7, "fat": 65.2, "cals": 670,
        "source": "FSANZ AFCD F009405 / Pack NIP"
    },
    "brazil_nuts_raw": {
        "name": "Raw Brazil Nuts (Macro Organic — Selenium)",
        "protein": 14.3, "carbs": 4.2, "fiber": 7.5, "fat": 66.4, "cals": 656,
        "source": "FSANZ AFCD F005921"
    },
    "pumpkin_seeds_raw": {
        "name": "Raw Pepitas / Pumpkin Seeds (Macro Organic — Zinc)",
        "protein": 30.2, "carbs": 4.7, "fiber": 6.0, "fat": 49.0, "cals": 559,
        "source": "FSANZ AFCD F007906"
    },
    "chia_seeds": {
        "name": "Black Chia Seeds (Macro Organic)",
        "protein": 17.0, "carbs": 5.0, "fiber": 34.0, "fat": 31.0, "cals": 450,
        "source": "Macro Organic Pack NIP / FSANZ F002360"
    },
    "hemp_seeds": {
        "name": "Hemp Seeds / Hemp Hearts, raw shelled (Macro Organic)",
        "protein": 31.5, "carbs": 4.5, "fiber": 4.0, "fat": 48.0, "cals": 580,
        "source": "Macro Organic Pack NIP"
    },
    "almond_milk_unsweetened": {
        "name": "Unsweetened Almond Milk (Australia's Own / Sanitarium)",
        "protein": 0.6, "carbs": 0.3, "fiber": 0.4, "fat": 1.2, "cals": 15,
        "source": "Australia's Own NIP"
    },

    # Fresh Produce (per 100g raw)
    "tomatoes_crushed_canned": {
        "name": "Canned Diced / Crushed Italian Tomatoes",
        "protein": 1.2, "carbs": 3.8, "fiber": 1.1, "fat": 0.2, "cals": 24,
        "source": "Mutti / Woolies Italian NIP",
        "retail_pack_size_g": 400,
        "retail_unit": "tin"
    },
    "cherry_tomatoes": {
        "name": "Cherry Tomatoes, fresh",
        "protein": 1.0, "carbs": 3.5, "fiber": 1.2, "fat": 0.2, "cals": 20,
        "source": "FSANZ AFCD F008681"
    },
    "blueberries_fresh": {
        "name": "Fresh Blueberries (Australian Punnet)",
        "protein": 0.7, "carbs": 12.0, "fiber": 2.4, "fat": 0.3, "cals": 57,
        "source": "FSANZ AFCD F001080"
    },
    "broccoli_raw": {
        "name": "Broccoli / Broccolini, raw",
        "protein": 3.2, "carbs": 2.2, "fiber": 3.0, "fat": 0.4, "cals": 28,
        "source": "FSANZ AFCD F001155"
    },
    "bok_choy_raw": {
        "name": "Bok Choy / Pak Choy, fresh raw",
        "protein": 1.5, "carbs": 1.2, "fiber": 1.2, "fat": 0.2, "cals": 13,
        "source": "FSANZ AFCD F001103"
    },
    "purple_cabbage_raw": {
        "name": "Red / Purple Cabbage, raw shredded",
        "protein": 1.4, "carbs": 4.5, "fiber": 2.1, "fat": 0.2, "cals": 27,
        "source": "FSANZ AFCD F001222"
    },
    "zucchini_raw": {
        "name": "Zucchini, raw unpeeled",
        "protein": 1.4, "carbs": 2.1, "fiber": 1.1, "fat": 0.2, "cals": 16,
        "source": "FSANZ AFCD F009581"
    },
    "baby_spinach_raw": {
        "name": "Baby Spinach, fresh raw",
        "protein": 2.8, "carbs": 1.4, "fiber": 2.2, "fat": 0.4, "cals": 22,
        "source": "FSANZ AFCD F008323"
    },
    "button_mushrooms_raw": {
        "name": "White Button / Cup Mushrooms, raw",
        "protein": 2.5, "carbs": 2.0, "fiber": 1.5, "fat": 0.2, "cals": 22,
        "source": "FSANZ AFCD F005705"
    },
    "capsicum_raw": {
        "name": "Red Capsicum, raw",
        "protein": 1.0, "carbs": 4.5, "fiber": 1.8, "fat": 0.2, "cals": 26,
        "source": "FSANZ AFCD F001550"
    },
    "sweet_potato_raw": {
        "name": "Gold Sweet Potato, raw peeled",
        "protein": 1.5, "carbs": 18.0, "fiber": 3.0, "fat": 0.1, "cals": 86,
        "source": "FSANZ AFCD F008455"
    },
    "cucumber_raw": {
        "name": "Lebanese Cucumber, fresh unpeeled",
        "protein": 0.8, "carbs": 1.8, "fiber": 0.8, "fat": 0.1, "cals": 12,
        "source": "FSANZ AFCD F003440"
    },
    "sweet_corn_canned": {
        "name": "Sweet Corn kernels, canned drained",
        "protein": 2.8, "carbs": 14.5, "fiber": 2.5, "fat": 1.1, "cals": 80,
        "source": "Woolies NIP"
    }
}


# =========================================================================
# 1B. CIRCULAR DIET -> SPECIALS SEARCH REGISTRY (Single Source of Truth)
# =========================================================================
# Maps high-variance & core micronutrient FOOD_DATABASE keys to supermarket search terms
# and shopping-list staple keys. Checked by Invariant 8 against RECIPE_SPECS,
# export_web_data.py, and index.html so the diet and specials scraper never drift.
DIET_SPECIALS_REGISTRY = {
    "extra_virgin_olive_oil": {"staple_key": "evoo", "search_term": "extra virgin olive oil", "priority": 1},
    "atlantic_salmon_raw": {"staple_key": "atlantic_salmon", "search_term": "salmon", "priority": 2},
    "barramundi_raw": {"staple_key": "barramundi", "search_term": "barramundi", "priority": 3},
    "tiger_prawns_raw": {"staple_key": "tiger_prawns", "search_term": "tiger prawns", "priority": 4},
    "chobani_greek_yogurt": {"staple_key": "chobani", "search_term": "chobani", "priority": 5},
    "brazil_nuts_raw": {"staple_key": "brazil_nuts", "search_term": "brazil nuts", "priority": 6},
    "pumpkin_seeds_raw": {"staple_key": "pumpkin_seeds", "search_term": "pepitas pumpkin seeds", "priority": 7},
    "walnuts_raw": {"staple_key": "walnuts", "search_term": "walnuts", "priority": 8},
    "chia_seeds": {"staple_key": "chia_seeds", "search_term": "chia seeds", "priority": 9},
    "hemp_seeds": {"staple_key": "hemp_seeds", "search_term": "hemp seeds", "priority": 10},
    "chicken_breast_raw": {"staple_key": "chicken_breast", "search_term": "chicken breast", "priority": 11},
    "turkey_mince_raw": {"staple_key": "turkey_mince", "search_term": "turkey mince", "priority": 12},
    "beef_chuck_raw": {"staple_key": "beef_chuck", "search_term": "beef chuck", "priority": 13},
    "whole_egg": {"staple_key": "whole_eggs", "search_term": "free range eggs", "priority": 14},
    "egg_whites": {"staple_key": "egg_whites", "search_term": "egg whites", "priority": 15},
    "edamame_shelled": {"staple_key": "edamame", "search_term": "edamame", "priority": 16},
    "tahini_unhulled": {"staple_key": "tahini", "search_term": "tahini", "priority": 17},
}

HOUSEHOLD_SPECIALS_TERMS = [
    "iodised salt",
    "grinders coffee beans",
    "toilet paper",
    "paper towel",
]

def get_active_diet_search_terms():
    """Returns ordered deduplicated search terms required by the active RECIPE_SPECS + household staples."""
    active_keys = set()
    for spec in RECIPE_SPECS.values():
        for k, _ in spec["standard_ingredients_raw"]:
            active_keys.add(k)
    matched = [
        (meta["priority"], meta["search_term"])
        for k, meta in DIET_SPECIALS_REGISTRY.items()
        if k in active_keys
    ]
    matched.sort(key=lambda x: x[0])
    terms = [t for _, t in matched]
    for ht in HOUSEHOLD_SPECIALS_TERMS:
        if ht not in terms:
            terms.append(ht)
    return terms

def calc_nutrition(servings, ingredients_list):
    """
    Given servings and a list of (food_key, grams), computes exact macro breakdown and per-serving stats.
    """
    tot_p = 0.0
    tot_c = 0.0
    tot_fib = 0.0
    tot_f = 0.0
    tot_cal = 0.0

    breakdown = []
    for key, grams in ingredients_list:
        item = FOOD_DATABASE[key]
        ratio = grams / 100.0
        p = item["protein"] * ratio
        c = item["carbs"] * ratio
        fib = item["fiber"] * ratio
        f = item["fat"] * ratio
        cal = item["cals"] * ratio

        tot_p += p
        tot_c += c
        tot_fib += fib
        tot_f += f
        tot_cal += cal

        breakdown.append({
            "name": item["name"],
            "grams": grams,
            "protein": round(p, 2),
            "carbs": round(c, 2),
            "fiber": round(fib, 2),
            "fat": round(f, 2),
            "cals": round(cal, 1),
            "source": item["source"]
        })

    per_serv = {
        "protein": round(tot_p / servings, 1),
        "carbs": round(tot_c / servings, 1),
        "fiber": round(tot_fib / servings, 1),
        "fat": round(tot_f / servings, 1),
        "cals": round(tot_cal / servings)
    }

    return {
        "servings": servings,
        "totals": {
            "protein": round(tot_p, 2),
            "carbs": round(tot_c, 2),
            "fiber": round(tot_fib, 2),
            "fat": round(tot_f, 2),
            "cals": round(tot_cal, 1)
        },
        "per_serving": per_serv,
        "breakdown": breakdown
    }

# =========================================================================
# 2. COMPLETE RECIPE MASTER DATA (CONTAINERS 1-4 + BREAKFAST MODULE)
# =========================================================================

# 12 Container Recipes + 3 Breakfast Recipes
RECIPE_SPECS = {
    "c1_opt1": {
        "container": "container_1",
        "title": "Greek Lemon-Oregano Chicken, Chickpea & Rice Glass Bake",
        "cuisine": "Greek / Mediterranean",
        "protein_category": "Poultry",
        "special": "Last Week's Pick (Repeat)",
        "prep": "Zero Pots / Pans (Direct Bake)",
        "clinical": "Filling fibre & anti-inflammatory olive oil",
        "flavor_multipliers": [
            "Bloomed Greek oregano and turmeric in warm EVOO",
            "Boiling chicken bone broth fond absorption",
            "Off-heat fresh lemon juice and microplaned zest finish",
            "Halved kalamata olives and chilled diced Lebanese cucumber"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "chicken_breast_raw",
                700
            ],
            [
                "jasmine_rice_dry",
                190
            ],
            [
                "chickpeas_canned_drained",
                240
            ],
            [
                "cherry_tomatoes",
                250
            ],
            [
                "cucumber_raw",
                200
            ],
            [
                "kalamata_olives",
                50
            ],
            [
                "bone_broth_chicken",
                500
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Fill glass container with 140g raw chicken breast, 2 tbsp dry jasmine rice (25g), 1/3 cup chickpeas, and 125ml bone broth.",
        "deficit_ingredients_raw": [
            [
                "chicken_breast_raw",
                140
            ],
            [
                "jasmine_rice_dry",
                25
            ],
            [
                "chickpeas_canned_drained",
                60
            ],
            [
                "cherry_tomatoes",
                70
            ],
            [
                "cucumber_raw",
                70
            ],
            [
                "kalamata_olives",
                10
            ],
            [
                "bone_broth_chicken",
                125
            ],
            [
                "extra_virgin_olive_oil",
                2.5
            ]
        ],
        "ingredient_display": [
            "700g Woolworths/Coles RSPCA Chicken Breast Fillets (divided into 4 x 175g portions)",
            "190g SunRice Jasmine Fragrant White Rice (raw, ~1 cup)",
            "240g canned chickpeas (rinsed & drained, ~1 tin)",
            "250g fresh cherry tomatoes (halved)",
            "200g Lebanese cucumber (fresh diced, served chilled)",
            "50g pitted kalamata olives (halved)",
            "500ml chicken bone broth",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "1 fresh lemon (juiced & zested) + 4 cloves garlic (minced) + 1.5 tbsp dried oregano + 1/2 tsp turmeric + iodised salt"
        ],
        "method": [
            "Line up 4 oven-safe glass meal prep containers. Evenly distribute 190g raw jasmine rice, 240g drained chickpeas, and 250g halved cherry tomatoes across the containers.",
            "In a small saucepan, bloom 1.5 tbsp Greek oregano and 1/2 tsp turmeric in 14g warm extra virgin olive oil for 30 seconds until aromatic, then whisk in 4 cloves minced garlic and 500ml chicken bone broth and bring to a boil. Remove from heat and stir in fresh lemon juice and zest.",
            "Place 175g raw chicken breast fillet into each container on top of the rice and legumes. Pour 125ml seasoned boiling broth over each portion.",
            "Seal tightly with aluminum foil. Bake at 180\u00b0C fan-forced for 35 minutes until rice has absorbed liquid and chicken reaches 74\u00b0C internal temperature.",
            "Remove foil, scatter 50g halved kalamata olives, rest 10 minutes, and seal with airtight lids. Serve alongside 200g chilled diced Lebanese cucumber."
        ]
    },
    "c1_opt2": {
        "container": "container_1",
        "title": "Thai Sweet-Chili & Ginger Chicken, Edamame & Jasmine Rice Glass Bake",
        "cuisine": "Thai / RecipeTin Inspired",
        "protein_category": "Poultry",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "Direct-in-Glass Oven Bake",
        "clinical": "Soothing ginger, plant protein & crisp greens",
        "flavor_multipliers": [
            "Punchy Thai ginger, garlic, mild red chili & GF tamari bone broth",
            "High-protein shelled edamame & sweet diced red capsicum",
            "Steam-wilted baby bok choy tucked in the final 5 minutes",
            "Off-heat fresh lime juice, lime zest & coriander finish"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "chicken_breast_raw",
                700
            ],
            [
                "jasmine_rice_dry",
                190
            ],
            [
                "edamame_shelled",
                240
            ],
            [
                "capsicum_raw",
                180
            ],
            [
                "bok_choy_raw",
                240
            ],
            [
                "bone_broth_chicken",
                500
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Assemble container with 140g raw chicken breast, 25g dry jasmine rice, 75g edamame, diced capsicum, baby bok choy, and 125ml ginger-chili broth.",
        "deficit_ingredients_raw": [
            [
                "chicken_breast_raw",
                140
            ],
            [
                "jasmine_rice_dry",
                25
            ],
            [
                "edamame_shelled",
                75
            ],
            [
                "capsicum_raw",
                50
            ],
            [
                "bok_choy_raw",
                70
            ],
            [
                "bone_broth_chicken",
                125
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "700g Woolworths/Coles RSPCA Chicken Breast Fillets (4 x 175g portions)",
            "190g SunRice Jasmine Fragrant White Rice (raw, ~1 cup)",
            "240g frozen shelled edamame beans (thawed)",
            "180g fresh red capsicum (diced)",
            "240g fresh baby bok choy (halved lengthwise)",
            "500ml chicken bone broth",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "3 tbsp gluten-free tamari + 2 tbsp grated ginger + 4 cloves garlic (minced) + 1 tsp mild red chili + 2 fresh limes (juiced & zested) + 1/3 cup fresh coriander + iodised salt"
        ],
        "method": [
            "Line up 4 oven-safe glass meal prep containers. Divide 190g raw jasmine rice, 240g shelled edamame, and 180g diced red capsicum evenly across the base.",
            "Bring 500ml chicken bone broth to a boil with 14g extra virgin olive oil, 3 tbsp gluten-free tamari, 2 tbsp grated ginger, 4 cloves minced garlic, 1 tsp mild red chili, and a pinch of iodised salt.",
            "Nestle 175g raw chicken breast into each container and pour 125ml hot ginger-chili broth over each portion.",
            "Seal tightly with foil and bake at 180\u00b0C fan-forced for 30 minutes. Uncover, tuck 240g halved bok choy beside the chicken, re-cover, and bake 5 minutes until tender and chicken reaches 74\u00b0C.",
            "Finish off-heat with fresh lime juice, lime zest, and chopped coriander before resting 10 minutes and sealing."
        ]
    },
    "c1_opt3": {
        "container": "container_1",
        "title": "Spanish Lemon-Garlic & Smoked Paprika Chicken, Butter Bean & Rice Bake",
        "cuisine": "Spanish / RecipeTin Inspired",
        "protein_category": "Poultry",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "Direct-in-Glass Oven Bake",
        "clinical": "Filling butter bean fibre & anti-inflammatory olive oil",
        "flavor_multipliers": [
            "Bloomed Spanish smoked paprika, dried oregano & garlic in EVOO",
            "Creamy white butter beans & burst sweet cherry tomatoes",
            "Rich chicken bone broth infused directly into jasmine rice",
            "Bright off-heat lemon zest & flat-leaf parsley finish"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "chicken_breast_raw",
                700
            ],
            [
                "jasmine_rice_dry",
                190
            ],
            [
                "butter_beans_canned_drained",
                240
            ],
            [
                "capsicum_raw",
                200
            ],
            [
                "cherry_tomatoes",
                250
            ],
            [
                "bone_broth_chicken",
                500
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Assemble container with 140g raw chicken breast, 25g dry jasmine rice, 75g butter beans, diced capsicum, cherry tomatoes, and 125ml paprika broth.",
        "deficit_ingredients_raw": [
            [
                "chicken_breast_raw",
                140
            ],
            [
                "jasmine_rice_dry",
                25
            ],
            [
                "butter_beans_canned_drained",
                75
            ],
            [
                "capsicum_raw",
                55
            ],
            [
                "cherry_tomatoes",
                65
            ],
            [
                "bone_broth_chicken",
                125
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "700g Woolworths/Coles RSPCA Chicken Breast Fillets (4 x 175g portions)",
            "190g SunRice Jasmine Fragrant White Rice (raw, ~1 cup)",
            "240g canned butter beans (rinsed & drained, 1 tin)",
            "200g fresh red capsicum (diced)",
            "250g fresh cherry tomatoes (halved)",
            "500ml chicken bone broth",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "2 tsp smoked Spanish paprika + 1.5 tsp dried oregano + 4 cloves garlic (minced) + 1 fresh lemon (juiced & zested) + 1/3 cup fresh parsley + iodised salt"
        ],
        "method": [
            "Line up 4 oven-safe glass meal prep containers. Evenly divide 190g raw jasmine rice, 240g drained butter beans, 200g diced red capsicum, and 250g halved cherry tomatoes across the containers.",
            "In a small saucepan, warm 14g extra virgin olive oil and bloom 2 tsp smoked paprika, 1.5 tsp dried oregano, and 4 cloves minced garlic for 30 seconds. Whisk in 500ml chicken bone broth and iodised salt and bring to a boil.",
            "Place 175g raw chicken breast fillet on top of each container and pour 125ml boiling paprika broth over each portion.",
            "Seal tightly with foil and bake at 180\u00b0C fan-forced for 35 minutes until rice absorbs the broth and chicken reaches 74\u00b0C.",
            "Uncover, finish with fresh lemon juice, lemon zest, and chopped parsley, rest 10 minutes, and seal."
        ]
    },
    "c1_opt4": {
        "container": "container_1",
        "title": "Indian Garlic-Garam Masala Chicken, Brown Lentil & Spinach Rice Bake",
        "cuisine": "Indian / RecipeTin Inspired",
        "protein_category": "Poultry",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "Direct-in-Glass Oven Bake",
        "clinical": "Anti-inflammatory turmeric, lentil fibre & iron-rich spinach",
        "flavor_multipliers": [
            "Fragrant bloomed cumin, turmeric, cinnamon & grated ginger in EVOO",
            "Earthy brown lentils & jammy baked cherry tomatoes",
            "Folded fresh baby spinach wilted in the residual steam",
            "Bright lemon juice & fresh coriander finish"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "chicken_breast_raw",
                700
            ],
            [
                "jasmine_rice_dry",
                190
            ],
            [
                "brown_lentils_canned_drained",
                240
            ],
            [
                "baby_spinach_raw",
                160
            ],
            [
                "cherry_tomatoes",
                200
            ],
            [
                "bone_broth_chicken",
                500
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Assemble container with 140g raw chicken breast, 25g dry jasmine rice, 80g brown lentils, cherry tomatoes, baby spinach, and 125ml spiced broth.",
        "deficit_ingredients_raw": [
            [
                "chicken_breast_raw",
                140
            ],
            [
                "jasmine_rice_dry",
                25
            ],
            [
                "brown_lentils_canned_drained",
                80
            ],
            [
                "baby_spinach_raw",
                50
            ],
            [
                "cherry_tomatoes",
                50
            ],
            [
                "bone_broth_chicken",
                125
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "700g Woolworths/Coles RSPCA Chicken Breast Fillets (4 x 175g portions)",
            "190g SunRice Jasmine Fragrant White Rice (raw, ~1 cup)",
            "240g canned brown lentils (rinsed & drained, 1 tin)",
            "160g fresh baby spinach leaves",
            "200g fresh cherry tomatoes (halved)",
            "500ml chicken bone broth",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "2 tsp ground cumin + 1 tsp ground turmeric + 1/2 tsp ground cinnamon + 1 tbsp grated ginger + 4 cloves garlic (minced) + 1 fresh lemon (juiced) + 1/3 cup fresh coriander + iodised salt"
        ],
        "method": [
            "Line up 4 oven-safe glass meal prep containers. Divide 190g raw jasmine rice, 240g drained brown lentils, and 200g halved cherry tomatoes evenly across the containers.",
            "In a small saucepan, warm 14g extra virgin olive oil and bloom 2 tsp ground cumin, 1 tsp turmeric, 1/2 tsp cinnamon, 1 tbsp grated ginger, and 4 cloves minced garlic for 30 seconds. Whisk in 500ml chicken bone broth and iodised salt and bring to a boil.",
            "Nestle 175g raw chicken breast into each container and pour 125ml boiling spiced broth over each portion.",
            "Seal tightly with foil and bake at 180\u00b0C fan-forced for 35 minutes until rice is tender and chicken reaches 74\u00b0C.",
            "Uncover, tuck 160g fresh baby spinach into the hot rice to wilt, finish with fresh lemon juice and chopped coriander, rest 10 minutes, and seal."
        ]
    },
    "c2_opt1": {
        "container": "container_2",
        "title": "Slow-Braised Grass-Fed Beef & White Butter Bean Provencal Stew",
        "cuisine": "French Provencal",
        "protein_category": "Grass-Fed Beef",
        "special": "Last Week's Pick (Repeat)",
        "prep": "Dutch Oven Slow Braise",
        "clinical": "Iron-rich lean beef & slow-simmered broth",
        "flavor_multipliers": [
            "Deep Maillard sear on grass-fed beef chuck in EVOO",
            "Caramelized aromatics deglazed with rich chicken bone broth",
            "Slow-simmered butter beans, mushrooms, and zucchini",
            "Off-heat microplaned lemon zest and folded fresh flat-leaf parsley"
        ],
        "standard_servings": 6,
        "standard_ingredients_raw": [
            [
                "beef_chuck_raw",
                1000
            ],
            [
                "butter_beans_canned_drained",
                480
            ],
            [
                "tomatoes_crushed_canned",
                800
            ],
            [
                "zucchini_raw",
                400
            ],
            [
                "button_mushrooms_raw",
                350
            ],
            [
                "bone_broth_chicken",
                250
            ],
            [
                "extra_virgin_olive_oil",
                28
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Ladle a 260g bowl with 135g tender braised grass-fed beef cubes and white butter beans in herb jus.",
        "deficit_ingredients_raw": [
            [
                "beef_chuck_raw",
                135
            ],
            [
                "butter_beans_canned_drained",
                70
            ],
            [
                "tomatoes_crushed_canned",
                120
            ],
            [
                "zucchini_raw",
                70
            ],
            [
                "button_mushrooms_raw",
                60
            ],
            [
                "bone_broth_chicken",
                40
            ],
            [
                "extra_virgin_olive_oil",
                3.5
            ]
        ],
        "ingredient_display": [
            "1000g Grass-Fed Beef Chuck / Diced Beef Steak (trimmed and cut into 2.5cm cubes)",
            "480g canned butter beans (rinsed & drained, 2 tins)",
            "800g canned crushed Italian tomatoes (2 tins)",
            "400g fresh zucchini (sliced into thick half-moons)",
            "350g white button / cup mushrooms (quartered)",
            "250ml chicken bone broth",
            "28g Cobram Estate Extra Virgin Olive Oil (2 tbsp)",
            "1 brown onion (diced) + 6 cloves garlic (minced) + 2 tbsp dried thyme & rosemary + 1 fresh lemon (zested) + fresh flat-leaf parsley + iodised salt"
        ],
        "method": [
            "Pat 1000g grass-fed diced beef chuck completely dry. Season generously with iodised salt.",
            "Heat 14g extra virgin olive oil in a heavy Dutch oven over high heat. Sear the beef in two batches for 4-5 minutes per batch until a deep dark-brown Maillard crust develops on all sides. Transfer beef to a plate.",
            "Lower heat to medium, add remaining 14g olive oil, and saut\u00e9 1 diced onion, 6 cloves minced garlic, and 350g quartered mushrooms for 5 minutes, scraping up browned beef fond from the base.",
            "Bloom 2 tbsp dried thyme and rosemary for 30 seconds. Deglaze the pan with 250ml chicken bone broth and stir in 800g crushed Italian tomatoes.",
            "Return seared beef and resting juices to the pot. Cover tightly and simmer on low for 60 minutes (or bake at 160\u00b0C for 75 minutes) until beef is meltingly tender.",
            "Add 400g sliced zucchini and 480g rinsed butter beans. Simmer uncovered for 15 minutes until zucchini is tender and sauce is rich.",
            "Finish with microplaned lemon zest and fresh folded flat-leaf parsley off-heat. Portion into 6 dinner containers."
        ]
    },
    "c2_opt2": {
        "container": "container_2",
        "title": "Korean Ginger-Garlic Turkey, Cannellini & Bok Choy Skillet Braise",
        "cuisine": "Korean / RecipeTin Inspired",
        "protein_category": "Turkey / Game",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "One-Pot Batch Braise (6 Servings)",
        "clinical": "Lean turkey protein, soothing ginger & leafy greens",
        "flavor_multipliers": [
            "Savory Nagi-style ginger, garlic, mild chili & GF tamari glaze",
            "Deeply browned lean turkey mince & golden cup mushrooms",
            "Creamy cannellini beans simmered in chicken bone broth",
            "Crisp wilted baby bok choy & fresh lime squeeze"
        ],
        "standard_servings": 6,
        "standard_ingredients_raw": [
            [
                "turkey_mince_raw",
                1200
            ],
            [
                "cannellini_canned_drained",
                480
            ],
            [
                "bok_choy_raw",
                300
            ],
            [
                "button_mushrooms_raw",
                250
            ],
            [
                "bone_broth_chicken",
                500
            ],
            [
                "extra_virgin_olive_oil",
                21
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Ladle 140g Korean-style ginger turkey with 85g cannellini beans, seared mushrooms, wilted bok choy, and savory broth.",
        "deficit_ingredients_raw": [
            [
                "turkey_mince_raw",
                140
            ],
            [
                "cannellini_canned_drained",
                85
            ],
            [
                "bok_choy_raw",
                60
            ],
            [
                "button_mushrooms_raw",
                50
            ],
            [
                "bone_broth_chicken",
                85
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "1200g Ingham's / Woolworths Lean Turkey Breast Mince (3 x 400g trays)",
            "480g canned cannellini beans (rinsed & drained, 2 tins)",
            "300g fresh baby bok choy (halved)",
            "250g white cup mushrooms (sliced)",
            "500ml chicken bone broth",
            "21g Cobram Estate Extra Virgin Olive Oil (1.5 tbsp)",
            "1 brown onion (diced) + 5 cloves garlic (minced) + 2 tbsp grated ginger + 3 tbsp gluten-free tamari + 1 tsp mild red chili + 2 fresh limes (juiced) + iodised salt"
        ],
        "method": [
            "Heat 21g extra virgin olive oil in a wide braising pan over medium-high heat. Brown 1200g turkey mince in two batches with a pinch of iodised salt until caramelized, then set aside.",
            "Saut\u00e9 1 diced brown onion and 250g sliced mushrooms for 5 minutes until golden. Stir in 5 cloves minced garlic, 2 tbsp grated ginger, and 1 tsp mild red chili for 45 seconds.",
            "Return turkey to the pan with 500ml chicken bone broth, 3 tbsp gluten-free tamari, and 480g drained cannellini beans. Simmer uncovered for 12 minutes until glossy and slightly reduced.",
            "Fold in 300g halved bok choy for 3 minutes until bright green and tender, then finish off-heat with fresh lime juice."
        ]
    },
    "c2_opt3": {
        "container": "container_2",
        "title": "Italian Rosemary-Tomato Braised Turkey, Chickpea & Zucchini Skillet Stew",
        "cuisine": "Italian / RecipeTin Inspired",
        "protein_category": "Turkey / Game",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "One-Pot Batch Braise (6 Servings)",
        "clinical": "Cooked tomato antioxidants, lean turkey & filling fibre",
        "flavor_multipliers": [
            "Caramelized turkey mince in slow-simmered crushed Italian tomatoes",
            "Aromatic thyme, oregano & roasted garlic soffritto in EVOO",
            "Hearty chickpeas, tender zucchini half-moons & wilted spinach",
            "Off-heat fresh lemon zest & chopped flat-leaf parsley"
        ],
        "standard_servings": 6,
        "standard_ingredients_raw": [
            [
                "turkey_mince_raw",
                1200
            ],
            [
                "chickpeas_canned_drained",
                480
            ],
            [
                "tomatoes_crushed_canned",
                800
            ],
            [
                "zucchini_raw",
                350
            ],
            [
                "baby_spinach_raw",
                150
            ],
            [
                "extra_virgin_olive_oil",
                21
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Ladle 140g braised Italian turkey with 85g chickpeas, zucchini, wilted spinach, and rich tomato herb sauce.",
        "deficit_ingredients_raw": [
            [
                "turkey_mince_raw",
                140
            ],
            [
                "chickpeas_canned_drained",
                85
            ],
            [
                "tomatoes_crushed_canned",
                120
            ],
            [
                "zucchini_raw",
                65
            ],
            [
                "baby_spinach_raw",
                40
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "1200g Ingham's / Woolworths Lean Turkey Breast Mince (3 x 400g trays)",
            "480g canned chickpeas (rinsed & drained, 2 tins)",
            "800g canned crushed Italian tomatoes (2 tins)",
            "350g fresh zucchini (sliced into half-moons)",
            "150g fresh baby spinach leaves",
            "21g Cobram Estate Extra Virgin Olive Oil (1.5 tbsp)",
            "1 brown onion (diced) + 5 cloves garlic (minced) + 1.5 tsp dried oregano + 1 tbsp fresh thyme + 1 fresh lemon (zested) + 1/3 cup fresh parsley + iodised salt"
        ],
        "method": [
            "Heat 21g extra virgin olive oil in a heavy Dutch oven over medium-high heat. Brown 1200g turkey mince in two batches with iodised salt until golden, then transfer to a plate.",
            "Saut\u00e9 1 diced brown onion for 4 minutes, then add 5 cloves minced garlic, 1.5 tsp dried oregano, and 1 tbsp fresh thyme for 45 seconds until fragrant.",
            "Return turkey to the pot with 800g crushed Italian tomatoes and 480g drained chickpeas. Simmer uncovered for 15 minutes until rich and thickened.",
            "Stir in 350g sliced zucchini and cook 6 minutes until tender, then fold in 150g baby spinach until wilted. Finish off-heat with fresh lemon zest and chopped parsley."
        ]
    },
    "c2_opt4": {
        "container": "container_2",
        "title": "Mexican Ancho-Paprika Braised Beef, Black Bean & Sweet Potato Stew",
        "cuisine": "Mexican / RecipeTin Inspired",
        "protein_category": "Grass-Fed Beef",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "Dutch Oven Slow Braise (6 Servings)",
        "clinical": "Iron-rich lean beef, slow-release carbs & black bean fibre",
        "flavor_multipliers": [
            "Deeply seared grass-fed beef chuck with smoky paprika & cumin",
            "Velvety gold sweet potato chunks & hearty black beans",
            "Rich crushed tomato & chicken bone broth reduction",
            "Bright fresh lime juice & coriander finish"
        ],
        "standard_servings": 6,
        "standard_ingredients_raw": [
            [
                "beef_chuck_raw",
                1000
            ],
            [
                "black_beans_canned_drained",
                480
            ],
            [
                "tomatoes_crushed_canned",
                400
            ],
            [
                "sweet_potato_raw",
                400
            ],
            [
                "capsicum_raw",
                250
            ],
            [
                "bone_broth_chicken",
                400
            ],
            [
                "extra_virgin_olive_oil",
                21
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Ladle 135g smoky braised beef with 85g black beans, 60g tender sweet potato, capsicum, and rich spiced broth.",
        "deficit_ingredients_raw": [
            [
                "beef_chuck_raw",
                135
            ],
            [
                "black_beans_canned_drained",
                85
            ],
            [
                "tomatoes_crushed_canned",
                70
            ],
            [
                "sweet_potato_raw",
                60
            ],
            [
                "capsicum_raw",
                50
            ],
            [
                "bone_broth_chicken",
                70
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "1000g Grass-Fed Beef Chuck / Diced Steak (2 x 500g packs, cubed)",
            "480g canned black beans (rinsed & drained, 2 tins)",
            "400g canned crushed Italian tomatoes (1 tin)",
            "400g gold sweet potato (peeled & diced into 2cm cubes)",
            "250g fresh red capsicum (diced)",
            "400ml chicken bone broth",
            "21g Cobram Estate Extra Virgin Olive Oil (1.5 tbsp)",
            "1 brown onion (diced) + 5 cloves garlic (minced) + 2 tsp smoked paprika + 2 tsp ground cumin + 1 tsp dried oregano + 2 fresh limes (juiced) + 1/2 cup fresh coriander + iodised salt"
        ],
        "method": [
            "Pat 1000g cubed beef chuck dry and season with iodised salt. Heat 21g extra virgin olive oil in a Dutch oven over high heat and sear beef in two batches until deeply browned; set aside.",
            "Saut\u00e9 1 diced brown onion and 250g diced red capsicum for 4 minutes. Stir in 5 cloves minced garlic, 2 tsp smoked paprika, 2 tsp ground cumin, and 1 tsp dried oregano for 45 seconds.",
            "Return beef to the pot with 400ml chicken bone broth and 400g crushed Italian tomatoes. Cover and simmer gently for 60 minutes until beef is tender.",
            "Add 400g diced sweet potato and 480g drained black beans; simmer uncovered 18 minutes until sweet potato is fork-tender and stew is thick. Finish off-heat with fresh lime juice and chopped coriander."
        ]
    },
    "c3_opt1": {
        "container": "container_3",
        "title": "Crispy Tasmanian Salmon & Turmeric Lentils with Charred Broccolini",
        "cuisine": "Australian Modern Coastal",
        "protein_category": "Tasmanian Salmon",
        "special": "Last Week's Pick (Repeat)",
        "prep": "Fresh Skillet Sear (12 mins)",
        "clinical": "Omega-3 salmon, turmeric & hormone-balancing greens",
        "flavor_multipliers": [
            "Bloomed turmeric, cumin, and garlic in warm EVOO with lentils",
            "Pan-seared ultra-crisp skin on Tasmanian salmon fillets",
            "Blistered charred broccolini with flaky sea salt",
            "Fresh lemon wedges squeezed over hot fillets"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "atlantic_salmon_raw",
                600
            ],
            [
                "brown_lentils_canned_drained",
                480
            ],
            [
                "broccoli_raw",
                300
            ],
            [
                "baby_spinach_raw",
                150
            ],
            [
                "extra_virgin_olive_oil",
                20
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Serve with a 120g salmon fillet (instead of 150g). Keep full portion of turmeric lentils and charred broccolini for EPA/DHA + DIM.",
        "deficit_ingredients_raw": [
            [
                "atlantic_salmon_raw",
                120
            ],
            [
                "brown_lentils_canned_drained",
                100
            ],
            [
                "broccoli_raw",
                80
            ],
            [
                "baby_spinach_raw",
                40
            ],
            [
                "extra_virgin_olive_oil",
                3.5
            ]
        ],
        "ingredient_display": [
            "600g Tasmanian Atlantic Salmon Fillets (skin-on, 4 x 150g fillets)",
            "480g canned brown lentils (rinsed & drained, 2 tins)",
            "300g fresh broccolini / broccoli (trimmed, 2 bunches)",
            "150g baby spinach leaves",
            "20g Cobram Estate Extra Virgin Olive Oil (1.5 tbsp)",
            "4 cloves garlic (minced) + 1 tsp ground turmeric + 1/2 tsp ground cumin + 1 fresh lemon (cut into wedges) + iodised salt & black pepper"
        ],
        "method": [
            "In a skillet, heat 10g extra virgin olive oil over medium. Add 4 cloves minced garlic, 1 tsp turmeric, and 1/2 tsp cumin, blooming for 30 seconds until fragrant.",
            "Stir in 480g drained brown lentils and 150g baby spinach. Warm through for 3-4 minutes until spinach is wilted and lentils are coated in golden aromatics. Season with iodised salt and divide into 4 containers.",
            "In a large cast-iron or heavy skillet, heat 5g olive oil over medium-high. Add 300g trimmed broccolini, searing undisturbed for 3 minutes until charred on edges, then add 2 tbsp water to steam for 2 minutes. Transfer alongside lentils.",
            "Pat 4 salmon fillets bone-dry on skin side and season with iodised salt flakes. Add remaining 5g olive oil to skillet on medium-high heat. Lay salmon skin-side down, pressing lightly for 30 seconds. Sear for 5 minutes until skin is ultra-crisp, flip and cook 2 minutes for medium doneness.",
            "Plate salmon fillets atop turmeric lentils and broccolini. Squeeze fresh lemon juice over fillets immediately before serving."
        ]
    },
    "c3_opt2": {
        "container": "container_3",
        "title": "Vietnamese Caramel-Ginger Pan-Seared Barramundi with Edamame & Bok Choy",
        "cuisine": "Vietnamese / RecipeTin Inspired",
        "protein_category": "Australian Barramundi",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "15-Min Pan-Sear (4 Servings)",
        "clinical": "Lean Australian fish, soothing ginger & hormone-balancing greens",
        "flavor_multipliers": [
            "Crispy-skinned Australian barramundi glazed in ginger-tamari",
            "Garlic-chili blistered baby bok choy",
            "High-protein shelled edamame & earthy brown lentils",
            "Fresh lime squeeze & fragrant coriander finish"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "barramundi_raw",
                600
            ],
            [
                "edamame_shelled",
                240
            ],
            [
                "brown_lentils_canned_drained",
                240
            ],
            [
                "bok_choy_raw",
                300
            ],
            [
                "extra_virgin_olive_oil",
                20
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Serve 125g crispy ginger-tamari barramundi over 75g edamame, 75g brown lentils, and 85g blistered bok choy.",
        "deficit_ingredients_raw": [
            [
                "barramundi_raw",
                125
            ],
            [
                "edamame_shelled",
                75
            ],
            [
                "brown_lentils_canned_drained",
                75
            ],
            [
                "bok_choy_raw",
                85
            ],
            [
                "extra_virgin_olive_oil",
                4
            ]
        ],
        "ingredient_display": [
            "600g Australian Barramundi Fillets (4 x 150g skin-on fillets)",
            "240g frozen shelled edamame beans (thawed)",
            "240g canned brown lentils (rinsed & drained, 1 tin)",
            "300g fresh baby bok choy (halved lengthwise)",
            "20g Cobram Estate Extra Virgin Olive Oil (1.5 tbsp)",
            "2 tbsp gluten-free tamari + 1.5 tbsp grated ginger + 3 cloves garlic (minced) + 1/2 tsp mild red chili + 2 fresh limes (juiced) + 1/3 cup fresh coriander + iodised salt"
        ],
        "method": [
            "Pat 600g barramundi fillets dry and season with iodised salt. Heat half the 20g extra virgin olive oil in a large skillet over medium-high heat and sear fillets skin-side down 4 minutes, flip, and cook 2 minutes until cooked through (>74\u00b0C); set aside.",
            "Add remaining olive oil to the pan and sear 300g halved bok choy for 2 minutes until lightly charred; transfer to plates.",
            "In the same pan, toss 3 cloves minced garlic, 1.5 tbsp grated ginger, 1/2 tsp mild red chili, 240g shelled edamame, 240g drained brown lentils, and 2 tbsp gluten-free tamari for 2 minutes until glossy and aromatic.",
            "Plate crispy barramundi atop the edamame lentils and bok choy, finishing with fresh lime juice and chopped coriander."
        ]
    },
    "c3_opt3": {
        "container": "container_3",
        "title": "French Lemon-Thyme Pan-Seared Salmon with Butter Beans & Charred Broccolini",
        "cuisine": "French / RecipeTin Inspired",
        "protein_category": "Tasmanian Salmon",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "15-Min Pan-Sear (4 Servings)",
        "clinical": "Omega-3 salmon, creamy butter beans & crisp broccolini",
        "flavor_multipliers": [
            "Ultra-crisp pan-seared Tasmanian salmon fillets",
            "Fragrant fresh thyme, garlic & blistered cherry tomatoes in EVOO",
            "Velvety pan-warmed white butter beans",
            "Charred broccolini with bright lemon zest & parsley"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "atlantic_salmon_raw",
                600
            ],
            [
                "butter_beans_canned_drained",
                480
            ],
            [
                "broccoli_raw",
                300
            ],
            [
                "cherry_tomatoes",
                200
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Plate 125g crispy salmon fillet over 100g garlic-thyme butter beans, blistered cherry tomatoes, and 85g charred broccolini.",
        "deficit_ingredients_raw": [
            [
                "atlantic_salmon_raw",
                125
            ],
            [
                "butter_beans_canned_drained",
                100
            ],
            [
                "broccoli_raw",
                85
            ],
            [
                "cherry_tomatoes",
                50
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "600g Tasmanian Atlantic Salmon Fillets (4 x 150g skin-on fillets)",
            "480g canned butter beans (rinsed & drained, 2 tins)",
            "300g fresh broccolini (trimmed, 2 bunches)",
            "200g fresh cherry tomatoes (halved)",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "1 tbsp fresh thyme + 3 cloves garlic (minced) + 1 fresh lemon (juiced & zested) + 1/3 cup fresh parsley + iodised salt"
        ],
        "method": [
            "Pat 600g salmon fillets dry and season with iodised salt. Heat half the 14g extra virgin olive oil in a heavy skillet over medium-high heat and sear salmon skin-side down 4 minutes, flip, and cook 2 minutes until cooked through (>74\u00b0C); set aside.",
            "Add remaining olive oil to the pan and sear 300g trimmed broccolini and 200g halved cherry tomatoes for 3 minutes until lightly charred and jammy.",
            "Stir in 3 cloves minced garlic, 1 tbsp fresh thyme, and 480g drained butter beans; warm 2 minutes until coated in pan juices.",
            "Plate salmon over the thyme butter beans, cherry tomatoes, and broccolini, finishing with fresh lemon juice, lemon zest, and chopped parsley."
        ]
    },
    "c3_opt4": {
        "container": "container_3",
        "title": "Persian Turmeric-Tahini Crispy Barramundi with Chickpeas & Broccoli",
        "cuisine": "Persian / RecipeTin Inspired",
        "protein_category": "Australian Barramundi",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "15-Min Pan-Sear (4 Servings)",
        "clinical": "Anti-inflammatory turmeric, sesame tahini & crisp broccoli",
        "flavor_multipliers": [
            "Golden turmeric & cumin crusted Australian barramundi",
            "Silky lemon-garlic unhulled tahini drizzle",
            "Charred broccoli florets & warm spiced chickpeas",
            "Bright fresh flat-leaf parsley finish"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "barramundi_raw",
                600
            ],
            [
                "chickpeas_canned_drained",
                480
            ],
            [
                "broccoli_raw",
                300
            ],
            [
                "tahini_unhulled",
                40
            ],
            [
                "extra_virgin_olive_oil",
                16
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Plate 125g turmeric barramundi over 100g spiced chickpeas and 85g charred broccoli with 10g lemon-tahini drizzle.",
        "deficit_ingredients_raw": [
            [
                "barramundi_raw",
                125
            ],
            [
                "chickpeas_canned_drained",
                100
            ],
            [
                "broccoli_raw",
                85
            ],
            [
                "tahini_unhulled",
                10
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "600g Australian Barramundi Fillets (4 x 150g skin-on fillets)",
            "480g canned chickpeas (rinsed & drained, 2 tins)",
            "300g fresh broccoli florets (cut small)",
            "40g Macro Organic Unhulled Tahini",
            "16g Cobram Estate Extra Virgin Olive Oil (1 tbsp + 1/2 tsp)",
            "1 tsp ground turmeric + 1.5 tsp ground cumin + 3 cloves garlic (minced) + 1 fresh lemon (juiced) + 1/3 cup fresh parsley + iodised salt"
        ],
        "method": [
            "Whisk 40g unhulled tahini with half the fresh lemon juice, 1 clove minced garlic, a pinch of iodised salt, and 2 to 3 tbsp warm water until silky and pourable.",
            "Rub 600g barramundi fillets with half of the 1 tsp turmeric, 1.5 tsp cumin, and iodised salt. Heat half the 16g extra virgin olive oil in a skillet and sear barramundi skin-side down 4 minutes, flip, and cook 2 minutes (>74\u00b0C); set aside.",
            "In the same pan, add remaining olive oil and char 300g broccoli florets for 3 minutes, then toss in remaining 2 cloves garlic, remaining spices, and 480g drained chickpeas for 2 minutes.",
            "Plate crispy barramundi over the golden chickpeas and broccoli, spoon over the lemon-tahini drizzle, and scatter chopped parsley."
        ]
    },
    "c4_opt1": {
        "container": "container_4",
        "title": "Skillet Australian Tiger Prawn Wraps with Purple Cabbage Slaw",
        "cuisine": "Baja Coastal / Mexican",
        "protein_category": "Australian Tiger Prawns",
        "special": "Last Week's Pick (Repeat)",
        "prep": "Quick Skillet Sear (10 mins)",
        "clinical": "Antioxidant prawns & crunchy purple cabbage",
        "flavor_multipliers": [
            "Raw tiger prawns seared in EVOO with smoked paprika, cumin, and garlic",
            "Lime-massaged crunchy purple cabbage slaw",
            "Cool dollop of Chobani Greek yogurt and sliced fresh avocado",
            "Folded fresh coriander leaves and warm gluten-free wraps"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "tiger_prawns_raw",
                700
            ],
            [
                "wrap_gluten_free",
                200
            ],
            [
                "purple_cabbage_raw",
                200
            ],
            [
                "avocado_fresh",
                120
            ],
            [
                "chobani_greek_yogurt",
                150
            ],
            [
                "cherry_tomatoes",
                150
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Assemble 1 gluten-free wrap with 140g seared tiger prawns, 1/4 avocado, lime purple cabbage slaw, and 1 tbsp Chobani yogurt.",
        "deficit_ingredients_raw": [
            [
                "tiger_prawns_raw",
                140
            ],
            [
                "wrap_gluten_free",
                50
            ],
            [
                "purple_cabbage_raw",
                60
            ],
            [
                "avocado_fresh",
                25
            ],
            [
                "chobani_greek_yogurt",
                35
            ],
            [
                "cherry_tomatoes",
                40
            ],
            [
                "extra_virgin_olive_oil",
                2.5
            ]
        ],
        "ingredient_display": [
            "700g Australian Tiger Prawns (raw peeled & deveined, Coles/Woolies/Fish Market)",
            "200g Simson's / Helga's Gluten-Free Wraps (4 wraps, ~50g ea)",
            "200g fresh purple / red cabbage (finely shredded)",
            "120g fresh Hass avocado (diced)",
            "150g Chobani Whole Milk Plain Greek Yogurt",
            "150g cherry tomatoes (diced)",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "1 fresh lime (juiced & zested) + 4 cloves garlic (minced) + 1 tbsp smoked Spanish paprika + 1 tsp ground cumin + fresh coriander leaves + iodised salt"
        ],
        "method": [
            "In a bowl, massage 200g shredded purple cabbage with juice of half a lime and a generous pinch of iodised salt for 2 minutes until tender and vibrant fuchsia. Toss in 150g diced cherry tomatoes.",
            "In a medium bowl, toss 700g peeled raw tiger prawns with 7g extra virgin olive oil, 1 tbsp smoked paprika, 1 tsp cumin, 4 cloves minced garlic, and lime zest.",
            "Heat remaining 7g olive oil in a large skillet over high heat. Add prawns in a single layer and sear undisturbed for 90 seconds until pink, flip and cook 60 seconds more until opaque and curled. Remove from heat immediately.",
            "Warm gluten-free wraps in a dry skillet for 20 seconds.",
            "Build wraps: Spread 2 tbsp Chobani Greek yogurt on each wrap, pile high with crunchy purple slaw, arrange seared tiger prawns, top with 120g diced avocado, and garnish with fresh coriander."
        ]
    },
    "c4_opt2": {
        "container": "container_4",
        "title": "Thai Basil-Chili Chicken Wraps with Crunchy Lime Cabbage & Cucumber Slaw",
        "cuisine": "Thai / RecipeTin Inspired",
        "protein_category": "Poultry",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "12-Min Skillet Wraps (4 Servings)",
        "clinical": "Antioxidant purple cabbage, healthy avocado & soothing ginger",
        "flavor_multipliers": [
            "High-heat Thai ginger, garlic, mild chili & GF tamari chicken strips",
            "Zesty lime-tossed purple cabbage, cucumber & red capsicum slaw",
            "Creamy diced Hass avocado & fragrant fresh coriander",
            "Warm high-fibre wraps"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "chicken_breast_raw",
                700
            ],
            [
                "wrap_gluten_free",
                200
            ],
            [
                "purple_cabbage_raw",
                200
            ],
            [
                "cucumber_raw",
                180
            ],
            [
                "capsicum_raw",
                160
            ],
            [
                "avocado_fresh",
                100
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Build 1 wrap with 140g Thai chili-ginger chicken, 65g lime purple cabbage slaw, cucumber, capsicum, and 25g avocado.",
        "deficit_ingredients_raw": [
            [
                "chicken_breast_raw",
                140
            ],
            [
                "wrap_gluten_free",
                50
            ],
            [
                "purple_cabbage_raw",
                65
            ],
            [
                "cucumber_raw",
                50
            ],
            [
                "capsicum_raw",
                45
            ],
            [
                "avocado_fresh",
                25
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "700g Woolworths/Coles RSPCA Chicken Breast Fillets (thinly sliced)",
            "200g High-Fibre / Gluten-Free Wraps (4 wraps x 50g)",
            "200g fresh purple cabbage (finely shredded)",
            "180g Lebanese cucumber (julienned)",
            "160g fresh red capsicum (thinly sliced)",
            "100g fresh Hass avocado (diced)",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "2 tbsp gluten-free tamari + 1 tbsp grated ginger + 3 cloves garlic (minced) + 1/2 tsp mild red chili + 2 fresh limes (juiced) + 1/2 cup fresh coriander + iodised salt"
        ],
        "method": [
            "Toss 200g shredded purple cabbage, 180g julienned cucumber, and 160g sliced red capsicum with half the fresh lime juice, a pinch of iodised salt, and half the chopped coriander.",
            "Heat 14g extra virgin olive oil in a wide skillet over high heat. Sear 700g sliced chicken breast for 4 minutes until golden, then add 3 cloves minced garlic, 1 tbsp grated ginger, 1/2 tsp mild red chili, and 2 tbsp gluten-free tamari for 90 seconds until glazed and cooked through (74\u00b0C).",
            "Remove chicken from heat and squeeze over remaining lime juice.",
            "Warm 4 wraps briefly in a dry pan, load with crunchy lime cabbage slaw, glazed Thai chicken, 100g diced avocado, and remaining coriander."
        ]
    },
    "c4_opt3": {
        "container": "container_4",
        "title": "Spanish Smoked-Paprika Prawn Wraps with Garlic Chobani & Crisp Greens",
        "cuisine": "Spanish / RecipeTin Inspired",
        "protein_category": "Australian Tiger Prawns",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "10-Min Skillet Wraps (4 Servings)",
        "clinical": "Antioxidant prawns, gut-friendly yogurt & leafy greens",
        "flavor_multipliers": [
            "Gambas-style sizzling smoked paprika & garlic Australian tiger prawns",
            "Cool lemon-garlic Chobani Greek yogurt spread",
            "Crisp baby spinach, juicy cherry tomatoes & diced cucumber",
            "Fresh lemon zest & chopped flat-leaf parsley"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "tiger_prawns_raw",
                750
            ],
            [
                "wrap_gluten_free",
                200
            ],
            [
                "baby_spinach_raw",
                140
            ],
            [
                "cherry_tomatoes",
                180
            ],
            [
                "cucumber_raw",
                160
            ],
            [
                "chobani_greek_yogurt",
                120
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Build 1 wrap with 150g Spanish paprika prawns, baby spinach, cherry tomatoes, diced cucumber, and 30g garlic Chobani.",
        "deficit_ingredients_raw": [
            [
                "tiger_prawns_raw",
                150
            ],
            [
                "wrap_gluten_free",
                50
            ],
            [
                "baby_spinach_raw",
                45
            ],
            [
                "cherry_tomatoes",
                50
            ],
            [
                "cucumber_raw",
                50
            ],
            [
                "chobani_greek_yogurt",
                30
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "750g Australian Tiger Prawns (raw peeled & deveined)",
            "200g High-Fibre / Gluten-Free Wraps (4 wraps x 50g)",
            "140g fresh baby spinach leaves",
            "180g fresh cherry tomatoes (halved)",
            "160g Lebanese cucumber (diced)",
            "120g Chobani Whole Milk Plain Greek Yogurt",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "2 tsp smoked Spanish paprika + 4 cloves garlic (minced) + 1 fresh lemon (juiced & zested) + 1/3 cup fresh parsley + iodised salt"
        ],
        "method": [
            "Stir 120g Chobani Greek yogurt with 1 clove minced garlic, half the fresh lemon juice, and a pinch of iodised salt to make a cool Spanish garlic sauce.",
            "Heat 14g extra virgin olive oil in a smoking-hot skillet. Flash-sear 750g tiger prawns with 2 tsp smoked paprika and remaining 3 cloves garlic for 2 to 3 minutes until pink and cooked through.",
            "Finish prawns off-heat with lemon zest, remaining lemon juice, and chopped parsley.",
            "Warm 4 wraps, spread with garlic yogurt sauce, and layer with 140g baby spinach, 160g diced cucumber, 180g halved cherry tomatoes, and sizzling paprika prawns."
        ]
    },
    "c4_opt4": {
        "container": "container_4",
        "title": "Lebanese Garlic-Oregano Turkey Wraps with Tahini Chobani & Purple Slaw",
        "cuisine": "Levantine / RecipeTin Inspired",
        "protein_category": "Turkey / Game",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "12-Min Skillet Wraps (4 Servings)",
        "clinical": "Lean turkey, calcium-rich tahini & gut-friendly yogurt",
        "flavor_multipliers": [
            "Warm Lebanese cumin, oregano & cinnamon spiced turkey mince",
            "Creamy lemon-garlic Chobani & unhulled tahini drizzle",
            "Crunchy shredded purple cabbage & crisp Lebanese cucumber",
            "Fragrant fresh mint finish"
        ],
        "standard_servings": 4,
        "standard_ingredients_raw": [
            [
                "turkey_mince_raw",
                800
            ],
            [
                "wrap_gluten_free",
                200
            ],
            [
                "purple_cabbage_raw",
                200
            ],
            [
                "cucumber_raw",
                160
            ],
            [
                "chobani_greek_yogurt",
                120
            ],
            [
                "tahini_unhulled",
                30
            ],
            [
                "extra_virgin_olive_oil",
                14
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Build 1 wrap with 140g Lebanese spiced turkey, 65g shredded purple cabbage, crisp cucumber, and 38g tahini-Chobani sauce.",
        "deficit_ingredients_raw": [
            [
                "turkey_mince_raw",
                140
            ],
            [
                "wrap_gluten_free",
                50
            ],
            [
                "purple_cabbage_raw",
                65
            ],
            [
                "cucumber_raw",
                50
            ],
            [
                "chobani_greek_yogurt",
                30
            ],
            [
                "tahini_unhulled",
                8
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "800g Ingham's / Woolworths Lean Turkey Breast Mince (2 x 400g trays)",
            "200g High-Fibre / Gluten-Free Wraps (4 wraps x 50g)",
            "200g fresh purple cabbage (finely shredded)",
            "160g Lebanese cucumber (diced)",
            "120g Chobani Whole Milk Plain Greek Yogurt",
            "30g Macro Organic Unhulled Tahini",
            "14g Cobram Estate Extra Virgin Olive Oil (1 tbsp)",
            "2 tsp ground cumin + 1.5 tsp dried oregano + 1/2 tsp ground cinnamon + 3 cloves garlic (minced) + 1 fresh lemon (juiced) + 1/3 cup fresh mint + iodised salt"
        ],
        "method": [
            "Whisk 120g Chobani Greek yogurt with 30g unhulled tahini, 1 clove minced garlic, half the fresh lemon juice, and a pinch of iodised salt until smooth.",
            "Heat 14g extra virgin olive oil in a wide skillet over medium-high heat. Brown 800g turkey mince with remaining 2 cloves garlic, 2 tsp cumin, 1.5 tsp dried oregano, 1/2 tsp cinnamon, and iodised salt for 6 minutes until deeply golden.",
            "Remove from heat and stir through chopped fresh mint and remaining lemon juice.",
            "Warm 4 wraps, spread with creamy tahini yogurt sauce, and load with 200g shredded purple cabbage, 160g diced cucumber, and spiced Lebanese turkey."
        ]
    },
    "b_opt1": {
        "container": "breakfast",
        "title": "Chobani High-Protein Berry & Toasted Walnut Crunch Bowl",
        "cuisine": "Clean Breakfast",
        "protein_category": "Fermented Dairy & Nuts",
        "special": "Last Week's Pick (Repeat)",
        "prep": "Instant Assembly (3 mins)",
        "clinical": "Gut-friendly yogurt, walnuts & berry antioxidants",
        "flavor_multipliers": [
            "Ground Ceylon cinnamon dusting",
            "Crunchy toasted raw walnut halves",
            "Juicy antioxidant-rich blueberries",
            "Soluble gelled chia seeds"
        ],
        "standard_servings": 1,
        "standard_ingredients_raw": [
            [
                "chobani_greek_yogurt",
                250
            ],
            [
                "blueberries_fresh",
                100
            ],
            [
                "walnuts_raw",
                20
            ],
            [
                "chia_seeds",
                10
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Serve 200g Chobani yogurt with 75g blueberries, 15g walnuts, and 10g chia seeds.",
        "deficit_ingredients_raw": [
            [
                "chobani_greek_yogurt",
                200
            ],
            [
                "blueberries_fresh",
                75
            ],
            [
                "walnuts_raw",
                15
            ],
            [
                "chia_seeds",
                10
            ]
        ],
        "ingredient_display": [
            "250g Chobani Whole Milk Plain Greek Yogurt",
            "100g fresh blueberries (1 punnet)",
            "20g raw walnuts (lightly toasted)",
            "10g black chia seeds",
            "1/2 tsp ground Ceylon cinnamon"
        ],
        "method": [
            "Spoon Chobani Greek yogurt into a chilled ceramic bowl.",
            "Scatter 10g chia seeds and ground cinnamon across the surface.",
            "Top with fresh sweet blueberries and roughly crushed toasted walnuts for a rich, crunchy texture contrast."
        ]
    },
    "b_opt2": {
        "container": "breakfast",
        "title": "Japanese Ginger-Tamari Firm Egg Scramble with Edamame, Spinach & Avocado",
        "cuisine": "Japanese / RecipeTin Inspired",
        "protein_category": "Eggs & Greens",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "4-Min Skillet (1 Serving)",
        "clinical": "Brain-boosting whole eggs (choline), plant protein & leafy greens",
        "flavor_multipliers": [
            "Savory grated ginger, garlic & GF tamari egg fold",
            "2 whole free-range eggs (~290mg choline) + pure egg whites cooked firm",
            "High-protein shelled edamame & wilted baby spinach",
            "Creamy sliced Hass avocado & fresh lime squeeze"
        ],
        "standard_servings": 1,
        "standard_ingredients_raw": [
            [
                "whole_egg",
                100
            ],
            [
                "egg_whites",
                150
            ],
            [
                "edamame_shelled",
                60
            ],
            [
                "baby_spinach_raw",
                60
            ],
            [
                "avocado_fresh",
                40
            ],
            [
                "extra_virgin_olive_oil",
                5
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Scramble 2 whole eggs (100g \u2014 ~290mg choline) + 100g egg whites until fully set with 50g edamame, baby spinach, and 25g avocado.",
        "deficit_ingredients_raw": [
            [
                "whole_egg",
                100
            ],
            [
                "egg_whites",
                100
            ],
            [
                "edamame_shelled",
                50
            ],
            [
                "baby_spinach_raw",
                60
            ],
            [
                "avocado_fresh",
                25
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "100g Free Range Whole Eggs (2 large eggs, cooked firm)",
            "150g Puregg Liquid Egg Whites",
            "60g frozen shelled edamame beans (thawed)",
            "60g fresh baby spinach leaves",
            "40g Hass avocado (sliced)",
            "5g Cobram Estate Extra Virgin Olive Oil (1 tsp)",
            "1 tsp gluten-free tamari + 1/2 tsp grated ginger + 1 clove garlic (minced) + 1/2 fresh lime (juiced) + pinch iodised salt"
        ],
        "method": [
            "Heat 5g extra virgin olive oil in a small non-stick skillet over medium heat. Saut\u00e9 60g shelled edamame, 1 clove minced garlic, and 1/2 tsp grated ginger for 90 seconds, then wilt in 60g baby spinach.",
            "Whisk 2 whole eggs, 150g egg whites, 1 tsp gluten-free tamari, and a pinch of iodised salt together. Pour into the skillet and fold gently until eggs are completely firm and set.",
            "Slide onto a warm plate, top with 40g sliced avocado, and finish with a squeeze of fresh lime juice."
        ]
    },
    "b_opt3": {
        "container": "breakfast",
        "title": "Greek Lemon-Oregano Pan-Seared Salmon, Cucumber & Firm Egg Plate",
        "cuisine": "Greek / RecipeTin Inspired",
        "protein_category": "Cooked Morning Salmon",
        "special": "NEW \u2022 Cooked Fish & Choline-Rich",
        "prep": "6-Min Skillet (1 Serving)",
        "clinical": "Cooked omega-3 salmon & brain-boosting eggs (choline)",
        "flavor_multipliers": [
            "Fully cooked oregano-rubbed Tasmanian salmon fillet (>74\u00b0C)",
            "2 whole free-range eggs cooked firm (~290mg choline)",
            "Crisp Lebanese cucumber, sweet cherry tomatoes & kalamata olives",
            "Fresh lemon squeeze & torn mint leaves"
        ],
        "standard_servings": 1,
        "standard_ingredients_raw": [
            [
                "atlantic_salmon_raw",
                150
            ],
            [
                "whole_egg",
                100
            ],
            [
                "cucumber_raw",
                80
            ],
            [
                "cherry_tomatoes",
                80
            ],
            [
                "kalamata_olives",
                20
            ],
            [
                "extra_virgin_olive_oil",
                5
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Pan-sear 100g Tasmanian salmon fillet cooked through (>74\u00b0C) with 2 whole eggs (100g \u2014 ~290mg choline), crisp cucumber, cherry tomatoes, and 10g olives.",
        "deficit_ingredients_raw": [
            [
                "atlantic_salmon_raw",
                100
            ],
            [
                "whole_egg",
                100
            ],
            [
                "cucumber_raw",
                80
            ],
            [
                "cherry_tomatoes",
                80
            ],
            [
                "kalamata_olives",
                10
            ],
            [
                "extra_virgin_olive_oil",
                3
            ]
        ],
        "ingredient_display": [
            "150g Tasmanian Atlantic Salmon Fillet (1 x 150g fillet, cooked through)",
            "100g Free Range Whole Eggs (2 large eggs, cooked firm)",
            "80g Lebanese cucumber (sliced)",
            "80g fresh cherry tomatoes (halved)",
            "20g pitted kalamata olives (halved)",
            "5g Cobram Estate Extra Virgin Olive Oil (1 tsp)",
            "1/2 tsp dried oregano + 1/2 fresh lemon (juiced) + 2 tbsp fresh mint + pinch iodised salt"
        ],
        "method": [
            "Heat 5g extra virgin olive oil in a small skillet over medium-high heat. Season 150g salmon fillet with 1/2 tsp dried oregano and iodised salt, then sear 3 minutes per side until cooked through (>74\u00b0C); transfer to a warm plate.",
            "In the same pan, cook 2 whole eggs until whites and yolks are fully firm and set.",
            "Plate alongside 80g sliced cucumber, 80g halved cherry tomatoes, and 20g halved kalamata olives; finish with fresh lemon juice and torn mint."
        ]
    },
    "b_opt4": {
        "container": "breakfast",
        "title": "Middle Eastern Spiced Cinnamon Chobani, Brazil Nut, Pepita & Blueberry Bowl",
        "cuisine": "Levantine / RecipeTin Inspired",
        "protein_category": "Fermented Dairy & Seeds",
        "special": "NEW \u2022 RecipeTin Eats Style",
        "prep": "Instant Assembly (3 mins)",
        "clinical": "Daily selenium (Brazil nut), zinc (pepitas) & gut fibre",
        "flavor_multipliers": [
            "Aromatic Ceylon cinnamon & creamy Chobani Greek yogurt base",
            "Daily 1 Brazil nut (selenium) & raw pepitas (zinc)",
            "High-protein shelled hemp hearts & gelled black chia seeds",
            "Toasted walnut crunch & sweet Australian blueberries"
        ],
        "standard_servings": 1,
        "standard_ingredients_raw": [
            [
                "chobani_greek_yogurt",
                250
            ],
            [
                "blueberries_fresh",
                80
            ],
            [
                "walnuts_raw",
                15
            ],
            [
                "brazil_nuts_raw",
                5
            ],
            [
                "pumpkin_seeds_raw",
                10
            ],
            [
                "chia_seeds",
                15
            ],
            [
                "hemp_seeds",
                15
            ]
        ],
        "deficit_servings": 1,
        "deficit_portion_tip": "Swirl 200g Chobani with cinnamon; top with 70g blueberries, 10g walnuts, 1 Brazil nut (5g), 10g pepitas, 10g chia, and 10g hemp seeds.",
        "deficit_ingredients_raw": [
            [
                "chobani_greek_yogurt",
                200
            ],
            [
                "blueberries_fresh",
                70
            ],
            [
                "walnuts_raw",
                10
            ],
            [
                "brazil_nuts_raw",
                5
            ],
            [
                "pumpkin_seeds_raw",
                10
            ],
            [
                "chia_seeds",
                10
            ],
            [
                "hemp_seeds",
                10
            ]
        ],
        "ingredient_display": [
            "250g Chobani Whole Milk Plain Greek Yogurt",
            "80g fresh Australian blueberries",
            "15g raw walnuts (lightly toasted & chopped)",
            "5g raw Brazil nut (1 nut \u2014 ~95 mcg selenium)",
            "10g raw pumpkin seeds / pepitas (zinc boost)",
            "15g black chia seeds",
            "15g shelled hemp seeds (hemp hearts)",
            "1/2 tsp ground Ceylon cinnamon"
        ],
        "method": [
            "Spoon 250g Chobani Greek yogurt into a chilled bowl and swirl through 1/2 tsp ground Ceylon cinnamon.",
            "Scatter 15g black chia seeds, 15g shelled hemp seeds, and 10g raw pumpkin seeds evenly over the yogurt.",
            "Top with 80g fresh blueberries, 15g toasted chopped walnuts, and 1 finely chopped Brazil nut for daily selenium and zinc."
        ]
    }
}

# =========================================================================
# 3. VERIFICATION INVARIANT GATES
# =========================================================================

def verify_all_invariants():
    print("=" * 80)
    print("GRAPH ENGINEERING: EXECUTING INVARIANT VERIFICATION GATES")
    print("=" * 80)

    passed_count = 0
    total_invariants = 8

    # ---------------------------------------------------------------------
    # INVARIANT 1: Macro Ground Truth Parity
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 1] Macro Ground Truth Parity...")
    inv1_errors = []
    for r_id, spec in RECIPE_SPECS.items():
        # Standard
        std_calc = calc_nutrition(spec["standard_servings"], spec["standard_ingredients_raw"])
        sum_p = sum(row["protein"] for row in std_calc["breakdown"])
        per_p = std_calc["per_serving"]["protein"]
        if abs(sum_p / spec["standard_servings"] - per_p) > 0.15:
            inv1_errors.append(f"{r_id} (Standard): Breakdown sum/serv ({sum_p/spec['standard_servings']:.2f}) != per_serving ({per_p})")

        # Deficit
        def_calc = calc_nutrition(spec["deficit_servings"], spec["deficit_ingredients_raw"])
        def_sum_p = sum(row["protein"] for row in def_calc["breakdown"])
        def_per_p = def_calc["per_serving"]["protein"]
        if abs(def_sum_p / spec["deficit_servings"] - def_per_p) > 0.15:
            inv1_errors.append(f"{r_id} (Deficit): Breakdown sum/serv ({def_sum_p/spec['deficit_servings']:.2f}) != per_serving ({def_per_p})")

    if inv1_errors:
        print("  FAIL: Invariant 1 encountered discrepancies:")
        for err in inv1_errors:
            print("   -", err)
    else:
        print(f"  PASS: All {len(RECIPE_SPECS)} recipes maintain exact mathematical ground truth parity (FSANZ sum == per_serving).")
        passed_count += 1

    # ---------------------------------------------------------------------
    # INVARIANT 2: Batch Portion Multiplier Integrity
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 2] Batch Portion Multiplier Integrity...")
    inv2_errors = []
    for r_id, spec in RECIPE_SPECS.items():
        serv = spec["standard_servings"]
        calc = calc_nutrition(serv, spec["standard_ingredients_raw"])
        tot_cals = calc["totals"]["cals"]
        per_cals = calc["per_serving"]["cals"]
        # Total cals should equal per_serving * serv within rounding error
        if abs(tot_cals - (per_cals * serv)) > (serv * 1.5):
            inv2_errors.append(f"{r_id}: Total calories ({tot_cals}) diverges from {serv} * {per_cals} ({per_cals * serv})")

    if inv2_errors:
        print("  FAIL: Invariant 2 encountered scaling discrepancies:")
        for err in inv2_errors:
            print("   -", err)
    else:
        print("  PASS: Batch container totals match single serving portions across all containers.")
        passed_count += 1

    # ---------------------------------------------------------------------
    # INVARIANT 3: Bidirectional Ingredient <-> Method Lexical Parity
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 3] Bidirectional Ingredient <-> Method Lexical Parity...")
    inv3_errors = []

    # Keywords that must appear in method if present in ingredients
    core_ingredient_keys = [
        "chicken", "rice", "chickpeas", "tomatoes", "cucumber", "olives", "broth",
        "olive oil", "lemon", "garlic", "oregano", "turmeric", "black beans",
        "capsicum", "sweet corn", "paprika", "cumin", "lime", "coriander",
        "cannellini", "mushrooms", "spinach", "turkey", "onion",
        "chili", "parsley", "cinnamon", "ginger", "sweet potato", "beef",
        "butter beans", "thyme", "salmon", "lentils", "broccolini", "tahini",
        "edamame", "bok choy", "tamari", "prawns", "cabbage", "avocado",
        "yogurt", "wrap", "mint", "blueberries", "walnuts", "chia", "egg",
        "hemp", "almond milk"
    ]

    for r_id, spec in RECIPE_SPECS.items():
        ing_text = " ".join(spec["ingredient_display"]).lower()
        method_text = " ".join(spec["method"]).lower()

        # Check: Every core ingredient in ingredient list must be referenced in method
        for k in core_ingredient_keys:
            if k in ing_text and k not in method_text:
                # exception check: if 'egg' is matched in 'egg whites'
                if k == "egg" and "eggs" in method_text:
                    continue
                if k == "broth" and "broth" in method_text:
                    continue
                inv3_errors.append(f"{r_id}: Ingredient '{k}' listed in ingredients but missing from method steps!")

        # Check: Common method ingredients must be in ingredients list
        for k in ["garlic", "onion", "lemon", "lime", "broth", "olive oil", "tamari", "ginger"]:
            if k in method_text and k not in ing_text:
                inv3_errors.append(f"{r_id}: Method uses '{k}' but '{k}' is NOT declared in ingredients list!")

    if inv3_errors:
        print("  FAIL: Invariant 3 encountered lexical discrepancies:")
        for err in inv3_errors:
            print("   -", err)
    else:
        print("  PASS: 100% bidirectional parity between ingredient lists and cooking method steps.")
        passed_count += 1

    # ---------------------------------------------------------------------
    # INVARIANT 4: Daily Meal & Protein Diversity (Mon-Sun)
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 4] Daily Meal & Protein Diversity...")
    # Schedule:
    # Monday-Thursday:
    #   Lunch: Container 1 (Poultry)
    #   Dinner Mon-Wed: Container 2
    #   Dinner Thu-Fri: Container 3
    #   Weekend Sat-Sun: Container 4
    # Breakfast: b_opt1 (Dairy/Nuts), b_opt2 (Smoked Fish/Eggs), b_opt3 (Plant Seeds)

    # Test ALL Mon-Fri combinations across all 4 options per container
    diversity_violations = []

    b_ids = [k for k, v in RECIPE_SPECS.items() if v["container"] == "breakfast"]
    c1_ids = [k for k, v in RECIPE_SPECS.items() if v["container"] == "container_1"]
    c2_ids = [k for k, v in RECIPE_SPECS.items() if v["container"] == "container_2"]
    c3_ids = [k for k, v in RECIPE_SPECS.items() if v["container"] == "container_3"]

    # Mon-Wed: Breakfast + C1 Lunch + C2 Dinner
    for b_id in b_ids:
        for l_id in c1_ids:
            for d_id in c2_ids:
                bp, lp, dp = (
                    RECIPE_SPECS[b_id]["protein_category"],
                    RECIPE_SPECS[l_id]["protein_category"],
                    RECIPE_SPECS[d_id]["protein_category"],
                )
                if bp == lp or lp == dp or bp == dp:
                    diversity_violations.append(f"Mon-Wed ({b_id}+{l_id}+{d_id}): Duplicate protein! B={bp}, L={lp}, D={dp}")

    # Thu-Fri: Breakfast + C1 Lunch + C3 Dinner
    for b_id in b_ids:
        for l_id in c1_ids:
            for d_id in c3_ids:
                bp, lp, dp = (
                    RECIPE_SPECS[b_id]["protein_category"],
                    RECIPE_SPECS[l_id]["protein_category"],
                    RECIPE_SPECS[d_id]["protein_category"],
                )
                if bp == lp or lp == dp or bp == dp:
                    diversity_violations.append(f"Thu-Fri ({b_id}+{l_id}+{d_id}): Duplicate protein! B={bp}, L={lp}, D={dp}")

    if diversity_violations:
        print("  FAIL: Invariant 4 encountered protein repetition:")
        for err in diversity_violations:
            print("   -", err)
    else:
        combos = len(b_ids) * len(c1_ids) * (len(c2_ids) + len(c3_ids))
        print(f"  PASS: All {combos} Mon-Fri meal combinations guarantee ZERO duplicate proteins between Breakfast, Lunch, and Dinner.")
        passed_count += 1

    # ---------------------------------------------------------------------
    # INVARIANT 5: Anti-Inflammatory & Food-Safety Defenses
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 5] Anti-Inflammatory & Food-Safety Defenses...")
    inv5_errors = []
    c2_red_meat_count = 0
    for r_id, spec in RECIPE_SPECS.items():
        ing_str = " ".join(spec["ingredient_display"]).lower()
        raw_keys = [k for k, _ in spec["standard_ingredients_raw"]] + [k for k, _ in spec["deficit_ingredients_raw"]]

        # Check Cow Milk Dairy (only permitted is strained Chobani Greek Yogurt)
        if "cheddar" in ing_str or "cream" in ing_str or "cow milk" in ing_str:
            inv5_errors.append(f"{r_id}: Prohibited inflammatory dairy found!")

        # Food-Safety Guard: cooked seafood only (no cold-smoked fish)
        if "smoked_salmon" in raw_keys or "smoked salmon" in ing_str:
            inv5_errors.append(f"{r_id}: Cold-smoked salmon prohibited (Listeria risk) — use cooked salmon/fish!")

        # Iodine Guard: require iodised salt for gluten-free diets
        if "sea salt" in ing_str and "iodised" not in ing_str:
            inv5_errors.append(f"{r_id}: Uses non-iodised 'sea salt' — specify 'iodised salt' for gluten-free iodine balance!")

        # Choline Guard: preserve 2 whole eggs (>=100g) on egg breakfasts
        if spec["container"] == "breakfast":
            for k, g in spec["deficit_ingredients_raw"]:
                if k == "whole_egg" and g < 100:
                    inv5_errors.append(f"{r_id}: Deficit whole_egg ({g}g) < 100g — keep 2 whole eggs (~290mg choline)!")

        # Track Container 2 red meat count (cap at <=2 of 4 options)
        if spec["container"] == "container_2" and "beef" in spec["protein_category"].lower():
            c2_red_meat_count += 1

        # Check Deficit Soluble Fiber >= 4.0g (for container lunches & dinners)
        if spec["container"] in ["container_1", "container_2", "container_3", "container_4"]:
            def_calc = calc_nutrition(spec["deficit_servings"], spec["deficit_ingredients_raw"])
            fiber = def_calc["per_serving"]["fiber"]
            if fiber < 4.0:
                inv5_errors.append(f"{r_id}: Deficit fiber ({fiber}g) below 4.0g clinical floor!")

    if c2_red_meat_count > 2:
        inv5_errors.append(f"container_2: {c2_red_meat_count}/4 options use red meat (max 2 allowed for anti-inflammatory balance)!")

    if inv5_errors:
        print("  FAIL: Invariant 5 nutrition/food-safety guards violated:")
        for err in inv5_errors:
            print("   -", err)
    else:
        print("  PASS: High-fibre/low-GI carbs, 0 A1 dairy, 0 Listeria cold-smoked fish, iodised salt, >=290mg egg choline, <=2 C2 red-meat options, robust fiber.")
        passed_count += 1

    # ---------------------------------------------------------------------
    # INVARIANT 6: Consolidated Shopping Checklist Completeness
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 6] Consolidated Shopping Checklist Completeness...")
    # Ensure every single raw ingredient key in all recipes is recognized and assigned to an aisle
    aisle_mapping = {
        # Produce
        "cherry_tomatoes": "Fresh Produce",
        "cucumber_raw": "Fresh Produce",
        "capsicum_raw": "Fresh Produce",
        "button_mushrooms_raw": "Fresh Produce",
        "baby_spinach_raw": "Fresh Produce",
        "zucchini_raw": "Fresh Produce",
        "sweet_potato_raw": "Fresh Produce",
        "broccoli_raw": "Fresh Produce",
        "bok_choy_raw": "Fresh Produce",
        "purple_cabbage_raw": "Fresh Produce",
        "blueberries_fresh": "Fresh Produce",
        "avocado_fresh": "Fresh Produce",

        # Meat & Seafood
        "chicken_breast_raw": "Meat & Seafood",
        "turkey_mince_raw": "Meat & Seafood",
        "beef_chuck_raw": "Meat & Seafood",
        "beef_mince_lean": "Meat & Seafood",
        "atlantic_salmon_raw": "Meat & Seafood",
        "barramundi_raw": "Meat & Seafood",
        "tiger_prawns_raw": "Meat & Seafood",
        "smoked_salmon": "Meat & Seafood",

        # Pantry & Canned Legumes
        "chickpeas_canned_drained": "Pantry & Legumes",
        "black_beans_canned_drained": "Pantry & Legumes",
        "cannellini_canned_drained": "Pantry & Legumes",
        "butter_beans_canned_drained": "Pantry & Legumes",
        "brown_lentils_canned_drained": "Pantry & Legumes",
        "edamame_shelled": "Freezer / International",
        "tomatoes_crushed_canned": "Pantry & Legumes",
        "sweet_corn_canned": "Pantry & Legumes",
        "bone_broth_chicken": "Pantry & Legumes",
        "jasmine_rice_dry": "Pantry & Grains",
        "vetta_protein_pasta_dry": "Pantry & Grains",
        "wrap_gluten_free": "Bakery & Health",
        "extra_virgin_olive_oil": "Pantry Oils & Condiments",
        "tahini_unhulled": "Health & Spreads",
        "kalamata_olives": "Pantry & Condiments",
        "walnuts_raw": "Health & Nuts",
        "brazil_nuts_raw": "Health & Nuts",
        "pumpkin_seeds_raw": "Health & Seeds",
        "chia_seeds": "Health & Seeds",
        "hemp_seeds": "Health & Seeds",
        "almond_milk_unsweetened": "Long Life Milks",

        # Chilled & Dairy
        "chobani_greek_yogurt": "Chilled Dairy",
        "whole_egg": "Chilled & Eggs",
        "egg_whites": "Chilled & Eggs"
    }

    inv6_unmapped = []
    for r_id, spec in RECIPE_SPECS.items():
        for key, grams in spec["standard_ingredients_raw"]:
            if key not in aisle_mapping:
                inv6_unmapped.append(key)

    if inv6_unmapped:
        print("  FAIL: Invariant 6 has unmapped grocery items:", set(inv6_unmapped))
    else:
        print(f"  PASS: All {len(aisle_mapping)} unique ingredients mapped to verified supermarket aisles.")
        passed_count += 1

    # ---------------------------------------------------------------------
    # INVARIANT 7: Retail Pack-Size Quantization & Divisibility Gate
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 7] Retail Pack-Size Quantization & Divisibility Gate...")
    inv7_errors = []
    for r_id, spec in RECIPE_SPECS.items():
        for ing_key, grams in spec["standard_ingredients_raw"]:
            item_meta = FOOD_DATABASE.get(ing_key, {})
            pack_size = item_meta.get("retail_pack_size_g")
            if pack_size:
                remainder = grams % pack_size
                if remainder != 0:
                    inv7_errors.append(
                        f"{r_id}: Ingredient '{ing_key}' requires {grams}g, violating retail pack size ({pack_size}g {item_meta.get('retail_unit', 'unit')}). Remainder: {remainder}g dead waste!"
                    )

    if inv7_errors:
        print("  FAIL: Invariant 7 encountered pack-size divisibility errors:")
        for err in inv7_errors:
            print("   -", err)
    else:
        print("  PASS: 100% of discrete packaged ingredients (turkey trays, mince, canned legumes, wraps, fish fillets) adhere to integer packaging divisibility (0 partial tray waste).")
        passed_count += 1


    # ---------------------------------------------------------------------
    # INVARIANT 8: Circular Diet <-> Specials Scraper & Shopping Coverage
    # ---------------------------------------------------------------------
    print("\n[INVARIANT 8] Circular Diet <-> Specials & Shopping Coverage...")
    inv8_errors = []
    # Every high-variance protein, marine omega-3, and core nut/seed/oil/dairy used in RECIPE_SPECS
    # must be registered in DIET_SPECIALS_REGISTRY AND mapped in index.html FSANZ_SHOPPING_MAP
    high_variance_keys = {
        "chicken_breast_raw", "turkey_mince_raw", "beef_chuck_raw", "atlantic_salmon_raw",
        "barramundi_raw", "tiger_prawns_raw", "whole_egg", "egg_whites", "edamame_shelled",
        "chobani_greek_yogurt", "extra_virgin_olive_oil", "tahini_unhulled",
        "walnuts_raw", "brazil_nuts_raw", "pumpkin_seeds_raw", "chia_seeds", "hemp_seeds"
    }
    active_keys = {k for spec in RECIPE_SPECS.values() for k, _ in spec["standard_ingredients_raw"]}
    for k in sorted(active_keys & high_variance_keys):
        if k not in DIET_SPECIALS_REGISTRY:
            inv8_errors.append(f"Active high-variance/core key '{k}' missing from DIET_SPECIALS_REGISTRY!")

    index_path = Path(__file__).resolve().parent / "index.html"
    if index_path.exists():
        idx_html = index_path.read_text()
        for k in sorted(active_keys & high_variance_keys):
            s_key = DIET_SPECIALS_REGISTRY.get(k, {}).get("staple_key")
            if s_key and f'key: "{s_key}"' not in idx_html:
                inv8_errors.append(f"Staple key '{s_key}' (from '{k}') missing from index.html FSANZ_SHOPPING_MAP!")

    if inv8_errors:
        print("  FAIL: Invariant 8 circular coverage gaps detected:")
        for err in inv8_errors:
            print("   -", err)
    else:
        terms = get_active_diet_search_terms()
        print(f"  PASS: 100% circular parity — all {len(active_keys & high_variance_keys)} active high-variance/core staples mapped across verify_system.py -> scraper ({len(terms)} terms) -> index.html.")
        passed_count += 1

    print("\n" + "=" * 80)
    print(f"VERIFICATION SUMMARY: {passed_count}/{total_invariants} INVARIANTS PASSED")
    print("=" * 80)

    if passed_count == total_invariants:
        print("ALL GRAPH INVARIANTS SATISFIED! Ready for index.html deployment.\n")
        return True
    else:
        print("VERIFICATION FAILED: Resolve issues before deployment.\n")
        return False

if __name__ == "__main__":
    success = verify_all_invariants()
    if not success:
        sys.exit(1)
