"""Plant — a cozy, weather-aware garden game built with modern Flet."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import math
import os
import random
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import flet as ft

from ai_scanner import (
    InvalidImageError,
    MissingAPIKeyError,
    PlantScanError,
    ScannerUnavailableError,
    load_gemini_api_key,
    prepare_image,
    scan_image,
)

load_gemini_api_key()


APP_NAME = "Greeny Lab"
GREEN = "#2E7D32"
DEEP_GREEN = "#1B5E20"
LEAF = "#E8F5E9"
PALE_GREEN = "#F1F8F2"
CREAM = "#F7F8EF"
INK = "#263B2B"
MUTED = "#55665A"
WHITE = "#FFFFFF"
ORANGE = "#FBC02D"
AMBER_TEXT = "#8A5A00"
BLUE = "#42A5F5"
RED = "#DE5B53"
DEMO_MODE = os.getenv("DEMO_MODE", "0").strip() == "1"

QUESTS = [
    {"id": "garden_visit", "title": "Visit your garden", "detail": "Say hello to your plants", "xp": 10, "icon": "🌱", "action": "Visit"},
    {"id": "soil_check", "title": "Check the soil", "detail": "Check one plant's soil moisture", "xp": 15, "icon": "🪴", "action": "Check soil"},
    {"id": "leaf_dust", "title": "Inspect a leaf", "detail": "Give a leaf a gentle dust check", "xp": 15, "icon": "🍃", "action": "Inspect"},
]

BADGE_INFO = {
    "first_sprout": ("First Sprout", "Your garden has its very first plant.", "🌱"),
    "hydration_hero": ("Hydration Hero", "You gave a plant a drink.", "💧"),
    "sunshine_seeker": ("Sun Friend", "Your garden synced with a live sunlight forecast.", "☀️"),
    "plant_detective": ("First Scan", "You scanned your first leaf.", "🔎"),
    "seven_day_star": ("7-Day Streak Star", "Seven days of thoughtful plant care!", "⭐"),
    "quest_champion": ("Quest Champion", "You finished all of today's mini-quests.", "🏆"),
    "five_plants_collected": ("5 Plants Collected", "You discovered five different plants with the scanner.", "📚"),
    "aloe_master": ("Aloe Master", "You completed all five Aloe Vera growth stages.", "🌟"),
    "tomato_master": ("Tomato Master", "You completed all five Tomato growth stages.", "🍅"),
    "rose_master": ("Rose Master", "You completed all five Rose growth stages.", "🌹"),
}

GARDEN_DECOR = [
    {"id": "colorful_pots", "name": "Colorful pots", "detail": "A cheerful pot color for every plant.", "icon": "🪴", "cost": 40},
    {"id": "leaf_tags", "name": "Leaf tags", "detail": "Tiny name tags for your garden friends.", "icon": "🏷️", "cost": 55},
    {"id": "butterflies", "name": "Butterflies", "detail": "A few fluttery visitors for the yard.", "icon": "🦋", "cost": 80},
    {"id": "lanterns", "name": "Garden lanterns", "detail": "Little warm lights along the grass.", "icon": "🏮", "cost": 100},
]

SAMPLES = {
    "aloe_vera": {
        "species": "Aloe vera", "species_id": "aloe_vera", "category": "potted",
        "fact": "Aloe stores water in its thick leaves, so its soil needs time to dry between drinks.",
        "diagnosis": "No clear problem is visible from this sample.",
        "mission": "Feel the soil first. If it is still damp, wait before watering.",
        "difficulty": "Gentle · ★",
    },
    "tomato": {
        "species": "Tomato", "species_id": "tomato", "category": "herb",
        "fact": "A tomato is a fruit botanically: it grows from a flower and contains seeds.",
        "diagnosis": "No clear problem is visible from this sample.",
        "mission": "Keep the soil evenly moist and give the plant a bright, sunny place.",
        "difficulty": "Growing · ★★",
    },
    "rose": {
        "species": "Rose", "species_id": "rose", "category": "flower",
        "fact": "Rose hips are the fruit that can form after a flower is pollinated.",
        "diagnosis": "No clear problem is visible from this sample.",
        "mission": "Check the leaves gently and water the soil near the roots when it is dry.",
        "difficulty": "Growing · ★★",
    },
}

CATEGORY_LABELS = {
    "potted": "Potted plant",
    "flower": "Flower",
    "herb": "Herb",
    "tree": "Tree",
}

CARE_PATH_RANGES = {"herb": (3, 5), "flower": (4, 6), "potted": (5, 7), "tree": (6, 8)}


ALOE_VERA_STAGES = [
    {
        "stage_id": "root_establishment", "title": "Root Establishment & Setup", "duration_label": "Weeks 1–4",
        "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Pot & soil check", "do": "Use a draining pot 1–2 inches wider than the root ball with cactus or succulent mix.", "why": "Open soil and a drain hole help roots stay healthy.", "tip": "Terracotta and a little perlite work well."},
            {"title": "Find a sunny spot", "do": "Place Aloe by a bright south or east window for 4–6 hours of indirect light.", "why": "Bright light helps its leaves grow firm and upright.", "tip": "Avoid sudden, harsh midday sun."},
            {"title": "Let new roots rest", "do": "After planting or repotting, wait 3–5 days before the first watering.", "why": "Tiny root breaks need time to heal.", "tip": "A dry rest is safer than extra water."},
            {"title": "Check dry soil", "do": "Touch the top 2–3 cm of soil. Water deeply only when it is completely dry, then let excess drain.", "why": "Aloe stores water in its leaves and dislikes soggy roots.", "tip": "Never pour water into the center rosette."},
        ],
        "care_rules": [
            {"id": "watering", "title": "Check Aloe soil before watering", "warm_days": 14, "cool_days": 30, "instruction": "Check that the top 2–3 cm of soil is bone dry before watering."},
            {"id": "rotation", "title": "Rotate the pot 90°", "days": 14, "instruction": "Turn the pot a quarter turn for even sunlight."},
            {"id": "leaf_care", "title": "Gently dust the leaves", "days": 30, "instruction": "Wipe with a dry, soft cloth. Do not mist Aloe leaves."},
        ],
        "warnings": ["Never mist leaves or pour water into the center rosette.", "Protect Aloe from cold drafts and frost below 10°C.", "Keep away from pets; Aloe can be toxic to cats and dogs if eaten."],
        "scan_checkpoint": {"id": "adaptation_scan", "title": "Adaptation Scan", "when": "After the setup steps, about 2–4 weeks after planting.", "criteria": "Look for firm, upright green leaves, no mushy or yellow base, and a healthy light color."},
    },
    {
        "stage_id": "steady_growth", "title": "Young Sprout & Steady Growth", "duration_label": "Months 2–6",
        "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Water deeply, then wait", "do": "Water the soil only after it dries: about every two weeks in warm months and monthly in winter.", "why": "Aloe likes a full drink followed by a dry spell.", "tip": "Always check the soil first."},
            {"title": "Turn the pot", "do": "Rotate your pot 90° every two weeks.", "why": "Each side gets a fair share of window light.", "tip": "Add a rotation reminder if that helps."},
            {"title": "Brush away dust", "do": "Gently wipe leaf surfaces with a dry, soft cloth.", "why": "Clean leaves can catch the light more easily.", "tip": "Do not mist the leaves."},
            {"title": "Check the temperature", "do": "Keep Aloe around 13–27°C and away from cold window drafts.", "why": "Aloe grows best in a cozy, frost-free spot.", "tip": "Move it away from a chilly window at night."},
        ],
        "care_rules": [
            {"id": "watering", "title": "Check Aloe soil before watering", "warm_days": 14, "cool_days": 30, "instruction": "Check that the top 2–3 cm of soil is bone dry before watering."},
            {"id": "rotation", "title": "Rotate the pot 90°", "days": 14, "instruction": "Turn the pot a quarter turn for even sunlight."},
            {"id": "leaf_care", "title": "Gently dust the leaves", "days": 30, "instruction": "Wipe with a dry, soft cloth. Do not mist Aloe leaves."},
        ],
        "warnings": ["Soft or yellow leaves can mean too much water.", "Thin or wrinkled leaves may need a soil check, not an automatic drink."],
        "scan_checkpoint": {"id": "leaf_health_scan", "title": "Leaf Health & Light Scan", "when": "After the steady-growth care steps, around 6–8 leaves.", "criteria": "Thin or wrinkled means thirsty; soft or yellow can mean too much water; pale or stretched means more light; brown tips can mean harsh direct sun."},
    },
    {
        "stage_id": "strong_rosette", "title": "Strong Rosette & Seasonal Care", "duration_label": "Months 6–12",
        "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Try the gentle squeeze test", "do": "Feel an outer leaf gently. Plump and firm is hydrated; thin and soft is a cue to check soil.", "why": "Leaves can show how the plant is doing.", "tip": "Do not squeeze hard or pull the leaf."},
            {"title": "Inspect leaf bases", "do": "Look for white cottony pests or brown scale bumps. Remove only fully dry outer leaves cleanly at the base.", "why": "Early checks make small problems easier to spot.", "tip": "Ask an adult before trimming."},
            {"title": "Optional spring plant food", "do": "With an adult, use one lightly diluted succulent fertilizer feed in spring or summer.", "why": "A small seasonal feed can support active growth.", "tip": "Skip feeding in fall and winter."},
            {"title": "Notice the season", "do": "Reduce watering in autumn and winter when growth slows.", "why": "Aloe uses less water while it rests.", "tip": "The soil still needs to dry between drinks."},
        ],
        "care_rules": [
            {"id": "watering", "title": "Check Aloe soil before watering", "warm_days": 14, "cool_days": 30, "instruction": "Check that the top 2–3 cm of soil is bone dry before watering."},
            {"id": "rotation", "title": "Rotate the pot 90°", "days": 14, "instruction": "Turn the pot a quarter turn for even sunlight."},
            {"id": "leaf_care", "title": "Gently dust the leaves", "days": 30, "instruction": "Wipe with a dry, soft cloth. Do not mist Aloe leaves."},
        ],
        "warnings": ["Never use fertilizer at full strength.", "Trim only completely dry leaves, and ask an adult first."],
        "scan_checkpoint": {"id": "vitality_scan", "title": "1-Year Vitality & Pot Size Scan", "when": "At the strong-rosette milestone, around 10–12 leaves.", "criteria": "Check for a strong, pest-free rosette and see whether roots are crowded and need a larger pot."},
    },
    {
        "stage_id": "pups_and_repotting", "title": "Repotting & Baby Pups", "duration_label": "Years 1–2",
        "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Look for baby pups", "do": "Check around the soil line for small Aloe offshoots.", "why": "Pups are new plants growing beside the parent.", "tip": "Leave them attached if they are still tiny."},
            {"title": "Repot only when crowded", "do": "In spring, use fresh cactus mix and a draining pot only 2.5–4 cm wider if roots are crowded.", "why": "A snug pot helps avoid extra wet soil.", "tip": "Ask an adult to help with repotting."},
            {"title": "Separate rooted pups (optional)", "do": "An adult can gently separate a rooted pup into its own small pot with drainage.", "why": "A rooted pup can grow into a new Aloe.", "tip": "Do not pull a pup that is not ready."},
            {"title": "Give repotted roots a rest", "do": "Wait 3–5 days after repotting before watering.", "why": "Roots need a little time to settle and heal.", "tip": "Keep the pot in bright indirect light."},
        ],
        "care_rules": [
            {"id": "watering", "title": "Check Aloe soil before watering", "warm_days": 14, "cool_days": 30, "instruction": "Check that the top 2–3 cm of soil is bone dry before watering."},
            {"id": "rotation", "title": "Rotate the pot 90°", "days": 14, "instruction": "Turn the pot a quarter turn for even sunlight."},
            {"id": "leaf_care", "title": "Gently dust the leaves", "days": 30, "instruction": "Wipe with a dry, soft cloth. Do not mist Aloe leaves."},
        ],
        "warnings": ["Repotting and separating pups are jobs to do with an adult.", "Never use a pot without a drainage hole."],
        "scan_checkpoint": {"id": "pup_recovery_scan", "title": "Post-Repot & Pup Scan", "when": "After repotting or completing the pup-care steps.", "criteria": "Check that the plant has recovered, leaves remain firm, and any baby pups are growing well."},
    },
    {
        "stage_id": "mature_aloe", "title": "Mature Aloe Vera & Safe Harvest", "duration_label": "Year 3+",
        "min_steps": 3, "max_steps": 3,
        "instructions": [
            {"title": "Keep a steady care rhythm", "do": "Keep bright indirect light, dry-soil watering, and a slower winter routine.", "why": "A calm, steady routine suits a mature Aloe.", "tip": "Check soil before every drink."},
            {"title": "Learn safe leaf harvesting", "do": "Only with an adult, harvest a thick outer leaf over 20 cm cleanly at its base. Rinse away yellow sap before using clear inner gel.", "why": "Yellow sap (latex/aloin) is not the clear inner gel.", "tip": "Never eat Aloe or use it on skin without an adult."},
            {"title": "Watch for a flower stalk", "do": "Look for a tall flower stalk when the plant gets plenty of year-round light.", "why": "A mature Aloe can surprise you with blooms.", "tip": "Enjoy the flower; do not force it."},
        ],
        "care_rules": [
            {"id": "watering", "title": "Check Aloe soil before watering", "warm_days": 14, "cool_days": 30, "instruction": "Check that the top 2–3 cm of soil is bone dry before watering."},
            {"id": "rotation", "title": "Rotate the pot 90°", "days": 14, "instruction": "Turn the pot a quarter turn for even sunlight."},
            {"id": "leaf_care", "title": "Gently dust the leaves", "days": 30, "instruction": "Wipe with a dry, soft cloth. Do not mist Aloe leaves."},
        ],
        "warnings": ["Leaf harvesting must be done with an adult.", "Keep Aloe away from pets and do not eat it."],
        "scan_checkpoint": {"id": "aloe_mastery_scan", "title": "Aloe Mastery Scan", "when": "At the final milestone.", "criteria": "Check the mature plant's overall health and look for a sturdy rosette or flower stalk."},
    },
]

TOMATO_CARE_RULES = [
    {"id": "watering", "title": "Keep tomato soil evenly moist", "days": 2, "instruction": "Check the soil often, especially in warm weather. Water at the soil line when it begins to dry; do not leave roots sitting in water."},
    {"id": "sunlight_rotation", "title": "Give the tomato a sunny spot", "days": 1, "instruction": "Aim for about 6–8 hours of direct sun. Turn a container a little when one side keeps leaning toward the light."},
    {"id": "stem_sucker_check", "title": "Check the stem and side shoots", "days": 3, "instruction": "Look where each leaf joins the main stem. Ask an adult whether this variety needs support or side-shoot pruning; bush tomatoes usually keep their side shoots."},
]

TOMATO_STAGES = [
    {
        "stage_id": "seedling_sunny_setup", "title": "Seedling & Sunny Setup", "duration_label": "Weeks 1–6", "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Start in a warm, bright place", "do": "Sow seeds in clean seed compost and keep the pot warm and bright, following the seed packet depth.", "why": "Warmth and light help a tiny seedling get started.", "tip": "A sunny windowsill is a good indoor nursery."},
            {"title": "Give seedlings their own space", "do": "When seedlings have their first true leaves, move each one gently into its own small pot.", "why": "Separate roots have room to grow without fighting for water.", "tip": "Ask an adult to help protect the delicate roots."},
            {"title": "Keep the soil lightly moist", "do": "Check the compost with a finger and water gently when it starts to dry.", "why": "A seedling needs steady moisture, but soggy compost has too little air for roots.", "tip": "Water the compost, not the leaves."},
            {"title": "Harden off before moving outside", "do": "After frost danger has passed, help the plant get used to outdoor air a little at a time over several days.", "why": "A gradual move prevents a sudden change from stressing tender leaves.", "tip": "An adult should check local weather and do the move."},
        ],
        "care_rules": TOMATO_CARE_RULES, "warnings": ["Tomatoes are tender and can be damaged by frost.", "Do not eat tomato leaves or stems; only eat ripe fruit from a known food plant, with an adult's help."],
        "scan_checkpoint": {"id": "tomato_seedling_scan", "title": "Seedling Setup Scan", "when": "After the seedling has settled into its own pot.", "criteria": "Look for a sturdy green seedling, new true leaves, and compost that is moist but not waterlogged."},
    },
    {
        "stage_id": "strong_stem_deep_pot", "title": "Strong Stem & Deep Pot", "duration_label": "Weeks 6–10", "min_steps": 3, "max_steps": 4,
        "instructions": [
            {"title": "Choose a roomy final pot", "do": "For a container tomato, use a large pot with drainage holes and fresh, fertile potting mix; check the variety label for its mature size.", "why": "A bigger root zone holds moisture more evenly and supports a larger plant.", "tip": "Many full-size tomatoes need a pot around 30–45 cm wide."},
            {"title": "Plant the stem a little deeper", "do": "With adult help, plant deeply enough that the lowest leaves stay above the soil; remove only leaves that would be buried.", "why": "Tomato stems can make extra roots along the buried section.", "tip": "Handle the stem gently and keep leaves out of the soil."},
            {"title": "Check sun and water", "do": "Give the plant a sunny, sheltered position and check its soil regularly so it stays evenly moist.", "why": "Warmth, light, and steady moisture support strong new growth.", "tip": "Containers can dry faster on hot, windy days."},
        ],
        "care_rules": TOMATO_CARE_RULES, "warnings": ["Use a pot with drainage holes; never keep the root ball sitting in a saucer of water.", "Moving large pots and planting deeply are adult-help jobs."],
        "scan_checkpoint": {"id": "tomato_root_scan", "title": "Root & Stem Check", "when": "A week or two after the final potting.", "criteria": "Look for a steady upright stem, fresh growth, and no standing water or collapsed leaves."},
    },
    {
        "stage_id": "staking_pruning_steady_water", "title": "Support, Pruning & Steady Water", "duration_label": "Leafy growth", "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Identify the tomato type", "do": "Read the plant label to see whether it is a tall cordon/indeterminate type or a compact bush/determinate type.", "why": "The two types need different support and pruning.", "tip": "If the label is missing, ask an adult before removing shoots."},
            {"title": "Add support safely", "do": "An adult can place a sturdy cane or cage before the plant gets large and tie the main stem loosely as it grows.", "why": "Support helps keep a tall stem upright under leaves and fruit.", "tip": "Keep sharp cane ends covered and away from eyes."},
            {"title": "Look for side shoots", "do": "Inspect the joints between leaves and the main stem. For a cordon type, an adult may pinch out small suckers; leave bush-type shoots in place.", "why": "Cordon pruning keeps one main stem, while bush tomatoes naturally branch.", "tip": "Do not prune until the variety is known."},
            {"title": "Keep watering consistent", "do": "Check the soil often and water at its base when it begins to dry, giving enough to moisten the root zone.", "why": "Big wet-dry swings can stress the plant and developing fruit.", "tip": "Morning watering helps leaves dry sooner if they get splashed."},
        ],
        "care_rules": TOMATO_CARE_RULES, "warnings": ["Ask an adult before pruning or tying stems; use clean tools only with adult supervision.", "Avoid soaking foliage and avoid sudden floods after the soil has dried."],
        "scan_checkpoint": {"id": "tomato_stem_scan", "title": "Stem & Support Scan", "when": "When the plant is growing steadily and its first flower trusses appear.", "criteria": "Check that the stem is supported, leaves have airflow, and watering is steady."},
    },
    {
        "stage_id": "flowering_pollination", "title": "Flowering & Pollination", "duration_label": "First flowers", "min_steps": 3, "max_steps": 4,
        "instructions": [
            {"title": "Notice the yellow flowers", "do": "Look for open yellow flowers and observe whether bees or other pollinators visit outdoor plants.", "why": "A pollinated flower can begin forming a tomato fruit.", "tip": "Enjoy watching; do not pick the flowers."},
            {"title": "Help a sheltered flower gently", "do": "If flowers are indoors or in a still greenhouse, an adult can lightly tap the support or flower truss when flowers are open.", "why": "A tiny vibration can help pollen move inside tomato flowers.", "tip": "Never shake hard enough to damage the stem."},
            {"title": "Keep light and water steady", "do": "Keep the plant sunny and the compost evenly moist while flowers and tiny fruits form.", "why": "Stress from very dry or waterlogged soil can cause flowers to drop.", "tip": "Check the soil rather than watering by the clock."},
        ],
        "care_rules": TOMATO_CARE_RULES, "warnings": ["Do not use pesticides around flowers without an adult and expert guidance.", "Do not confuse a naturally fading flower with a plant emergency."],
        "scan_checkpoint": {"id": "tomato_flower_scan", "title": "Flower & Pollination Scan", "when": "When several flowers have opened or tiny fruits begin to form.", "criteria": "Look for flowers, good leaf color, and a plant that is still supported and evenly watered."},
    },
    {
        "stage_id": "fruiting_harvest", "title": "Fruiting & Harvest", "duration_label": "Ripening season", "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Watch tiny fruits grow", "do": "Look for green tomatoes forming where flowers were and keep the soil moisture even.", "why": "Steady root moisture supports fruit development.", "tip": "A dark patch at the fruit's blossom end can be a moisture-uptake problem."},
            {"title": "Feed only as directed", "do": "Once fruits begin to swell, an adult can use a tomato feed exactly as its label says.", "why": "Fruiting plants use nutrients, but extra fertilizer is not automatically better.", "tip": "Never mix or pour plant food on your own."},
            {"title": "Check fruit and leaves", "do": "Notice whether fruit is growing, splitting, or showing a dark sunken end; ask an adult to inspect unusual changes.", "why": "Early clues help an adult adjust watering or seek reliable advice.", "tip": "A blossom-end spot is often linked to uneven water uptake, not simply soil with no calcium."},
            {"title": "Harvest ripe tomatoes with an adult", "do": "Pick only fully colored, ripe fruit from a plant you know is a food tomato, following an adult's instructions.", "why": "Ripe fruit is ready to enjoy while leaves and stems are not food.", "tip": "Wash fruit before eating and leave unfamiliar plants alone."},
        ],
        "care_rules": TOMATO_CARE_RULES, "warnings": ["Only ripe fruit from a positively identified food tomato is for eating; never eat leaves, stems, or unknown fruit.", "Ask an adult to handle feeding, pruning, and harvest."],
        "scan_checkpoint": {"id": "tomato_harvest_scan", "title": "Fruit & Harvest Scan", "when": "When the first fruit begins to color or ripen.", "criteria": "Check fruit development, leaf health, stem support, and consistent soil moisture."},
    },
]

ROSE_CARE_RULES = [
    {"id": "deep_root_watering", "title": "Water the rose roots deeply", "days": 5, "instruction": "Check the soil; in dry weather water slowly at the base so moisture reaches the roots, then let the surface begin to dry."},
    {"id": "airflow_leaf_check", "title": "Check leaves and airflow", "days": 3, "instruction": "Look on both sides of leaves for spots, powder, or insects and keep crowded growth airy. For a potted rose, turn the pot for even light."},
    {"id": "deadheading", "title": "Look for finished blooms", "days": 4, "instruction": "With an adult, remove faded flowers with clean suitable tools if more blooms are wanted; leave hips if you want fruit for wildlife."},
]

ROSE_STAGES = [
    {
        "stage_id": "planting_root_settle", "title": "Planting & Root Settle", "duration_label": "First weeks", "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Choose a bright, airy place", "do": "Pick a spot with about six or more hours of sun and room for air to move around the plant.", "why": "Sun supports flowering and airflow helps leaves dry.", "tip": "Check the rose label for its final size."},
            {"title": "Prepare rich, draining soil", "do": "Use fertile soil that holds some moisture but does not stay waterlogged; a pot needs drainage holes.", "why": "Roots need both water and oxygen.", "tip": "Ask an adult before changing garden soil or lifting a heavy pot."},
            {"title": "Settle the roots gently", "do": "Plant at the depth recommended for that rose and firm soil gently around its roots.", "why": "Good soil contact helps roots settle into their new home.", "tip": "Different rose types and climates can have different planting details."},
            {"title": "Give a careful first drink", "do": "Water slowly at the soil around the base so the root zone is moist, then check that extra water can drain away.", "why": "A deep first drink helps new roots connect with the surrounding soil.", "tip": "Avoid splashing the leaves late in the day."},
        ],
        "care_rules": ROSE_CARE_RULES, "warnings": ["Rose stems may have thorns; children should not handle stems or tools without an adult.", "Do not plant in a puddly spot or leave a pot standing in water."],
        "scan_checkpoint": {"id": "rose_root_scan", "title": "Root Settle Scan", "when": "A few weeks after planting, once the rose is beginning to settle.", "criteria": "Look for firm stems, fresh leaves, moist but draining soil, and no severe wilting."},
    },
    {
        "stage_id": "leaf_growth_airflow", "title": "Leaf Growth & Airflow", "duration_label": "New growth", "min_steps": 3, "max_steps": 4,
        "instructions": [
            {"title": "Look over both sides of leaves", "do": "Check a few leaves for dark spots, pale patches, powder, or tiny insects without squeezing or tearing them.", "why": "Leaf changes can be early clues about pests, disease, or growing conditions.", "tip": "Take a photo and ask an adult if you are unsure."},
            {"title": "Make room for moving air", "do": "Notice whether stems and leaves are crowded together; ask an adult about removing only clearly dead or damaged material.", "why": "Air moving around leaves helps them dry and reduces damp, crowded conditions.", "tip": "Do not prune healthy stems by yourself."},
            {"title": "Water near the roots", "do": "When the soil is dry, water slowly at the base rather than spraying the leaves.", "why": "Deep watering reaches roots and keeps foliage drier.", "tip": "Established outdoor roses often need extra water mainly during dry spells."},
        ],
        "care_rules": ROSE_CARE_RULES, "warnings": ["Avoid wetting rose leaves at night; wet foliage can favor some leaf diseases.", "Ask an adult to handle thorny stems and pruning tools."],
        "scan_checkpoint": {"id": "rose_leaf_scan", "title": "Leaf & Airflow Scan", "when": "After a flush of new leaves has appeared.", "criteria": "Look for healthy new leaves, space between stems, and no spreading black spots or powder."},
    },
    {
        "stage_id": "bud_formation_feeding", "title": "Bud Formation & Feeding", "duration_label": "Before bloom", "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Spot the first flower buds", "do": "Look for small rounded buds at the ends of healthy new shoots.", "why": "Buds are the next step in the flower's growth.", "tip": "Use your eyes, not a pinch, to check a bud."},
            {"title": "Keep root moisture steady", "do": "Check the soil during dry or hot weather and water slowly at ground level when needed.", "why": "A steady supply of moisture supports shoots and buds.", "tip": "Do not waterlogged soil; wait if it is already damp."},
            {"title": "Feed only with adult help", "do": "If the rose needs feeding, an adult can choose a rose fertilizer and follow the product label.", "why": "The right amount can support growth; too much can harm roots and waterways.", "tip": "Never guess the dose or handle fertilizer alone."},
            {"title": "Watch for aphids", "do": "Look gently at tender shoot tips for clusters of small insects and tell an adult if you spot them.", "why": "Aphids can gather on soft new growth and flower buds.", "tip": "Do not spray anything yourself."},
        ],
        "care_rules": ROSE_CARE_RULES, "warnings": ["Fertilizer must be used by an adult exactly as labeled.", "Thorns can scratch; inspect from a safe distance and ask for help."],
        "scan_checkpoint": {"id": "rose_bud_scan", "title": "Bud & Growth Scan", "when": "When several buds are visible but before they fully open.", "criteria": "Check that buds are firm, new growth is supported, and leaves are not heavily spotted or crowded."},
    },
    {
        "stage_id": "full_bloom_deadheading", "title": "Full Bloom & Deadheading", "duration_label": "Flowering", "min_steps": 3, "max_steps": 4,
        "instructions": [
            {"title": "Enjoy the open flowers", "do": "Notice flower color, scent, and whether pollinators visit; leave healthy blooms in place while they are fresh.", "why": "Flowers feed pollinators and are the rose's main show.", "tip": "Observe bees from a respectful distance."},
            {"title": "Find faded flowers", "do": "When a bloom is finished, ask an adult whether to deadhead it with clean tools or leave it to form a hip.", "why": "Removing spent flowers can encourage repeat blooms on some roses; leaving them allows hips to develop.", "tip": "Never use pruning shears on your own."},
            {"title": "Keep leaves dry and roots watered", "do": "Water the soil when needed, preferably early enough that any accidental leaf splash can dry.", "why": "Dry foliage and steady root moisture make a helpful care combination.", "tip": "Check the weather before watering an outdoor rose."},
        ],
        "care_rules": ROSE_CARE_RULES, "warnings": ["Use adult help for deadheading because roses may have thorns and sharp tools.", "Do not remove every flower if you want rose hips for wildlife."],
        "scan_checkpoint": {"id": "rose_bloom_scan", "title": "Bloom & Pollinator Scan", "when": "During the first strong flush of open flowers.", "criteria": "Look for healthy blooms, leaves with good airflow, and no large clusters of pests."},
    },
    {
        "stage_id": "seasonal_rest_pruning", "title": "Seasonal Rest & Pruning", "duration_label": "After flowering / dormant season", "min_steps": 4, "max_steps": 4,
        "instructions": [
            {"title": "Notice the season and rose type", "do": "Check the plant label and local climate before deciding when to prune; many shrub roses are pruned in late winter, but timing varies.", "why": "Different roses flower and rest in different ways.", "tip": "Ask an adult or local horticulture expert before pruning."},
            {"title": "Leave useful hips if you like", "do": "If the rose has colorful hips and wildlife uses them, leave some faded flowers instead of deadheading every bloom.", "why": "Hips are rose fruits and can provide food for birds.", "tip": "Look, but do not eat unknown garden berries."},
            {"title": "Check for dead or damaged growth", "do": "Point out dead, diseased, crossing, or damaged stems to an adult who can decide what to remove.", "why": "A careful seasonal check helps keep the plant tidy and healthy.", "tip": "Thorny pruning is always an adult job."},
            {"title": "Prepare for a new growing cycle", "do": "Keep the root area clear of fallen diseased leaves and add mulch only with adult help, without piling it against stems.", "why": "Tidying and protecting the root zone supports the next season.", "tip": "Do not compost leaves that an adult suspects are diseased."},
        ],
        "care_rules": ROSE_CARE_RULES, "warnings": ["Pruning timing depends on rose type and local climate.", "Thorn handling, cleanup of diseased leaves, and pruning tools require an adult."],
        "scan_checkpoint": {"id": "rose_season_scan", "title": "Seasonal Rose Scan", "when": "At the end of a bloom cycle or before the next growing season.", "criteria": "Review the plant's leaves, stems, soil drainage, and any hips or new buds before planning care."},
    },
]

BOTANICAL_DATABASE: dict[str, dict[str, Any]] = {
    "aloe_vera": {
        "species_id": "aloe_vera", "species": "Aloe vera", "scientific_name": "Aloe vera (L.) Burm.f.", "category": "potted",
        "sunlight": "Bright light is best. Indoors, give roughly 4–6 hours of bright light, often bright indirect light by an east or south window; acclimate it gradually to stronger direct sun.",
        "watering": "Let the potting mix dry fully, then water thoroughly and let it drain. Water less often in cool, low-light months; never keep the roots soggy.",
        "soil_and_pot": "Use cactus/succulent mix or a gritty, fast-draining mix in a pot with drainage holes. A clay or terracotta pot can help the mix dry.",
        "temperature": "Keep it warm and frost-free, around 13–27°C; protect it from cold drafts and freezing temperatures.",
        "humidity": "Average, relatively dry indoor air is fine. Aloe does not need misting; wet leaf centers and damp air can encourage rot.",
        "fertilizer": "Feed lightly and infrequently during active spring/summer growth with a diluted succulent fertilizer; skip feeding in winter and follow the label with an adult.",
        "pruning_and_support": "No regular pruning is needed. Remove only fully dry outer leaves; repot or separate rooted pups with adult help when crowded.",
        "safety_note": "Do not eat Aloe or use its sap on skin. Keep it away from pets; parts of the plant can be harmful if swallowed. Ask an adult before handling or trimming it.",
        "symptom_guide": [
            {"clue": "Soft, yellow, or mushy leaves/base", "cause": "Often too much water or poorly draining soil; rot is possible.", "action": "Pause watering, check drainage, and ask an adult to inspect the roots if the base is soft.", "keywords": ["mushy", "soft", "yellow", "wet"]},
            {"clue": "Thin, wrinkled leaves", "cause": "The plant may be using stored water; dry soil can be one cause, but roots or temperature can matter too.", "action": "Check the soil first. If it is fully dry, water deeply once and let excess drain.", "keywords": ["wrinkled", "thin", "droop", "dry"]},
            {"clue": "Brown or reddish leaf tips", "cause": "Strong sudden sun, cold, or other stress can mark leaf tips.", "action": "Move it to bright light gradually and keep it away from cold drafts.", "keywords": ["brown", "red", "tip", "sunburn"]},
            {"clue": "White cotton-like dots", "cause": "Mealybugs may be hiding in leaf joints.", "action": "Tell an adult and isolate the plant; do not use a spray by yourself.", "keywords": ["white", "cotton", "bug", "pest"]},
            {"clue": "Long, pale leaves leaning toward a window", "cause": "The plant may not be getting enough light.", "action": "Move it nearer a bright window gradually and rotate the pot sometimes.", "keywords": ["pale", "long", "lean", "light"]},
        ],
        "fun_facts": [
            "Aloe stores water inside its thick, fleshy leaves, which is why it can wait longer between drinks than many leafy plants.",
            "Aloe leaves grow in a rosette: new leaves appear near the center and older leaves sit farther out.",
            "Aloe vera belongs to the Asphodelaceae family, not the cactus family, even though both are adapted to dry places.",
            "A mature Aloe can send up a tall flower stalk with clusters of tubular flowers.",
            "Small baby plants called offsets or pups can grow beside the parent and may be separated once rooted.",
        ],
        "quiz_questions": [
            {"question": "When is Aloe Vera usually ready for a drink?", "options": ["When its mix has dried", "Every hour", "Whenever one leaf looks shiny"], "correct_index": 0, "explanation": "Aloe stores water in its leaves. Let the mix dry, then water well and let the pot drain."},
            {"question": "What kind of pot helps Aloe roots stay safer?", "options": ["A pot with drainage holes", "A sealed jar with no hole", "A dish kept full of water"], "correct_index": 0, "explanation": "Drainage lets extra water escape, which helps prevent soggy roots."},
            {"question": "What should you do before moving Aloe into stronger direct sun?", "options": ["Acclimate it gradually", "Move it into noon sun all at once", "Cover it with wet soil"], "correct_index": 0, "explanation": "A gradual light change helps reduce leaf scorch."},
            {"question": "What is a little Aloe baby plant beside the parent often called?", "options": ["A pup or offset", "A sucker flower", "A root berry"], "correct_index": 0, "explanation": "Aloe can make offsets, also called pups, around its base."},
            {"question": "Should kids taste Aloe leaves or sap?", "options": ["No; ask an adult and do not eat it", "Yes, any leaf is a snack", "Only after watering"], "correct_index": 0, "explanation": "Aloe is not a snack in this app. Keep plant parts away from mouths and ask an adult."},
        ],
        "growth_stages": ALOE_VERA_STAGES,
    },
    "tomato": {
        "species_id": "tomato", "species": "Tomato", "scientific_name": "Solanum lycopersicum L.", "category": "herb",
        "sunlight": "Choose a warm, sunny, sheltered spot with about 6–8 hours of direct sun. Turn a container gradually if it leans toward the light.",
        "watering": "Keep the root-zone compost evenly moist, checking often in hot weather. Water at the soil line and avoid repeated very dry-to-flooded swings.",
        "soil_and_pot": "Use fertile, well-drained soil or potting mix. A full-size container tomato often needs a large pot around 30–45 cm wide with drainage holes.",
        "temperature": "Tomatoes are warm-season plants. Protect them from frost and cold nights; move outdoors only when local frost danger has passed.",
        "humidity": "Normal outdoor air with good airflow is suitable. Avoid cramped, still, persistently damp foliage; do not mist leaves as a routine.",
        "fertilizer": "Start with fertile mix. When fruit begins to swell, an adult may use a tomato feed at the exact label rate; extra feed is not always better.",
        "pruning_and_support": "Tall cordon types need a sturdy cane or cage and regular side-shoot checks. Compact bush types usually keep their side shoots. Identify the variety and ask an adult before pruning.",
        "safety_note": "Do not eat tomato leaves or stems. Only eat ripe fruit from a positively identified food tomato, washed with an adult's help; never taste an unknown plant.",
        "symptom_guide": [
            {"clue": "Dark, sunken patch on the bottom of a tomato", "cause": "Blossom-end rot is linked to uneven water uptake and stress; it does not automatically mean the soil has no calcium.", "action": "Remove affected fruit with adult help and keep soil moisture steadier; do not add calcium blindly.", "keywords": ["blossom", "bottom", "rot", "black fruit"]},
            {"clue": "Leaves droop on a hot afternoon", "cause": "Heat and water stress are possible, but midday droop alone does not prove the plant is dry.", "action": "Check the soil and plant again when it cools. Water at the base only if the root zone is drying.", "keywords": ["droop", "wilt", "hot", "heat"]},
            {"clue": "Lower leaves turn yellow", "cause": "Older leaves naturally age, while soggy roots, uneven watering, or nutrient issues can also cause yellowing.", "action": "Check drainage and soil moisture; ask an adult to look for a pattern before changing fertilizer.", "keywords": ["yellow", "lower", "pale"]},
            {"clue": "Fruit cracks after a dry spell", "cause": "A sudden change in water uptake can make fruit expand unevenly.", "action": "Keep watering more even and use mulch only with adult help; pick split fruit for an adult to inspect.", "keywords": ["crack", "split", "fruit"]},
            {"clue": "Leaves curl or roll", "cause": "Hot, dry weather, fast growth, or pruning stress can cause leaf roll; it is not always a disease.", "action": "Check the plant's water, heat, and recent care. Ask an adult if new spots or spreading damage appear.", "keywords": ["curl", "roll", "rolled"]},
        ],
        "fun_facts": [
            "A tomato is botanically a fruit because it develops from a flower and contains seeds.",
            "Tomato flowers often pollinate themselves, and a gentle vibration can help pollen move when the air is still.",
            "Tomatoes and potatoes are relatives in the nightshade family, Solanaceae.",
            "A tomato stem can grow extra roots where a buried section touches moist soil.",
            "Some tomatoes grow tall as cordons, while bush varieties stay more compact and are pruned differently.",
        ],
        "quiz_questions": [
            {"question": "What helps many tomato plants make strong growth and fruit?", "options": ["A warm, sunny spot", "A dark cupboard", "Roots kept underwater"], "correct_index": 0, "explanation": "Tomatoes are warm-season plants that grow best in a bright, sunny place."},
            {"question": "How should tomato soil usually feel during active growth?", "options": ["Evenly moist, not flooded", "Bone dry for weeks", "Like a pond all day"], "correct_index": 0, "explanation": "Steady moisture supports roots and fruit; soggy soil and big dry-wet swings can cause trouble."},
            {"question": "Which tomato type often needs side-shoots removed?", "options": ["Tall cordon type", "Every bush type", "All tomatoes, no matter what"], "correct_index": 0, "explanation": "Cordon tomatoes are commonly trained to one stem; bush types usually keep their side-shoots."},
            {"question": "A dark sunken mark appears on a fruit's bottom. What is a helpful first idea?", "options": ["Check for uneven watering and ask an adult", "Add lots of fertilizer right away", "Stop all watering forever"], "correct_index": 0, "explanation": "Blossom-end rot is often connected to uneven moisture uptake, not simply a lack of soil calcium."},
            {"question": "What part of a tomato plant should never be used as a snack?", "options": ["Its leaves and stems", "A washed ripe fruit with an adult", "A seed packet"], "correct_index": 0, "explanation": "Tomato leaves and stems are not food. Only eat ripe fruit from a known food plant with adult guidance."},
        ],
        "growth_stages": TOMATO_STAGES,
    },
    "rose": {
        "species_id": "rose", "species": "Rose", "scientific_name": "Rosa spp.", "category": "flower",
        "sunlight": "Most roses flower best in a sunny position with about six or more hours of light and space for air to move around the leaves.",
        "watering": "Water the root area deeply during dry weather, especially while a new rose is settling in. Let excess drain and avoid frequent shallow splashes.",
        "soil_and_pot": "Choose fertile, moisture-retentive but well-drained soil. Container roses need a stable pot with drainage holes and room for roots.",
        "temperature": "Rose hardiness varies by type and local climate. Follow the plant label; protect container roots during severe cold and heat stress.",
        "humidity": "Outdoor ambient humidity is usually fine when leaves have airflow. Avoid crowded, still, damp foliage, especially overnight.",
        "fertilizer": "Mulch and feed according to the rose type and product label. An adult should choose and apply fertilizer; too much can harm plants.",
        "pruning_and_support": "Deadhead some repeat-flowering roses if more blooms are wanted, or leave flowers to form rose hips. Pruning season depends on rose type and climate; thorny pruning is an adult job.",
        "safety_note": "Rose stems can have sharp thorns. Children should observe from a safe distance and ask an adult to handle pruning, fertilizer, or thorny stems.",
        "symptom_guide": [
            {"clue": "Round dark or purple spots, often with yellowing leaves", "cause": "Rose black spot is a fungal disease that can make leaves fall early.", "action": "Tell an adult, avoid splashing leaves, and have them remove fallen affected leaves safely.", "keywords": ["black spot", "dark spot", "purple spot", "yellow"]},
            {"clue": "White powder on leaves or buds", "cause": "Powdery mildew is one possible cause, especially where growth is crowded.", "action": "Ask an adult to check it and improve airflow; do not spray treatments yourself.", "keywords": ["powder", "white", "mildew"]},
            {"clue": "Tiny insects clustered on new tips; leaves feel sticky", "cause": "Aphids often gather on tender rose growth and can leave sticky honeydew.", "action": "Show an adult and avoid touching or spraying the insects yourself.", "keywords": ["aphid", "bug", "sticky", "insect"]},
            {"clue": "Flower buds droop or fail to open", "cause": "Dry roots, heat, pests, or other stress may be involved; a photo alone cannot confirm the cause.", "action": "Check soil moisture and leaf undersides with an adult before taking action.", "keywords": ["bud", "droop", "flower", "open"]},
            {"clue": "Leaves look pale or the plant grows weakly", "cause": "Shade, dry or waterlogged soil, or nutrition can all affect growth.", "action": "Review light and drainage first; ask an adult before feeding or moving a large plant.", "keywords": ["pale", "weak", "yellow", "light"]},
        ],
        "fun_facts": [
            "Rose hips are fruits that can form after flowers are pollinated; birds may use them as food.",
            "Roses belong to the large Rosaceae family, which also includes apples, pears, strawberries, and peaches.",
            "Rose flowers come in many shapes, and some roses bloom once while others repeat-flower through the season.",
            "A rose's thorns are actually prickles: they grow from the outer stem surface rather than from inside the wood.",
            "Removing faded flowers can encourage more blooms on some repeat-flowering roses, while leaving them can allow hips to form.",
        ],
        "quiz_questions": [
            {"question": "Where is the best place to aim water for a rose?", "options": ["At the soil around its roots", "Over all its leaves at night", "Into the flower center"], "correct_index": 0, "explanation": "Watering the soil reaches roots and helps keep foliage drier."},
            {"question": "What might round black spots with yellowing leaves be?", "options": ["Rose black spot", "A new flower color", "A sign to flood the pot"], "correct_index": 0, "explanation": "Black spot is a fungal rose disease; show an adult and avoid splashing leaves."},
            {"question": "What is deadheading?", "options": ["Removing faded blooms with adult help", "Pulling up the whole rose", "Wetting every leaf each night"], "correct_index": 0, "explanation": "Deadheading removes spent flowers on some roses and may encourage another flush of blooms."},
            {"question": "What can form after a rose flower is pollinated?", "options": ["A rose hip", "A tomato", "A new thorn immediately"], "correct_index": 0, "explanation": "A rose hip is the fruit that can develop after a flower."},
            {"question": "What should a child do before pruning a rose?", "options": ["Ask an adult because stems may have thorns", "Use sharp shears alone", "Pull every stem by hand"], "correct_index": 0, "explanation": "Rose thorns and pruning tools need adult supervision."},
        ],
        "growth_stages": ROSE_STAGES,
    },
}


def species_identifier(species: str) -> str:
    folded = (str(species or "").casefold()).translate(str.maketrans({chr(305): "i", chr(601): "e", chr(351): "s", chr(231): "c", chr(287): "g", chr(246): "o", chr(252): "u"}))
    normalized = re.sub(r"[^a-z0-9]+", "_", folded).strip("_")
    words = set(normalized.split("_"))
    if words.intersection({"aloe", "aloye"}):
        return "aloe_vera"
    if words.intersection({"tomato", "tomatoes", "pomidor", "solanum", "lycopersicum"}):
        return "tomato"
    if words.intersection({"rose", "roses", "rosa", "qizilgul"}) or "qizil_gul" in normalized:
        return "rose"
    return normalized or "green_plant"


CORE_SPECIES_NAMES = {"aloe_vera": "Aloe Vera", "tomato": "Tomato", "rose": "Rose"}


def canonical_core_species_name(value: str) -> str | None:
    return CORE_SPECIES_NAMES.get(species_identifier(value))


def english_saved_copy(value: Any, fallback: str, limit: int = 280) -> str:
    """Keep app-generated text from older localized saves in the English UI."""
    result = " ".join(str(value or fallback).split())[:limit]
    if any(character.isalpha() and ord(character) > 127 for character in result):
        return fallback
    return result or fallback


def generic_growth_stages(plant: dict[str, Any]) -> list[dict[str, Any]]:
    titles = ("Settle In", "Steady Growth", "Strong & Healthy")
    steps = (
        [
            ("Choose a good spot", "Give your plant a bright place that suits its light needs.", "A steady spot helps it adjust.", "Check the sunlight bar."),
            ("Check the soil", "Feel the soil before watering and follow this plant's needs.", "Roots need the right balance of air and water.", "Do not water on a timer alone."),
            ("Look closely", "Check leaves and stems for new growth or changes.", "Small changes are useful clues.", "Ask an adult if you notice pests."),
        ],
        [
            ("Keep a care rhythm", "Check water and light regularly for this plant.", "Small, steady care supports growth.", "Use the plant's own care bars."),
            ("Turn or check the leaves", "Inspect the whole plant and turn its pot if it leans toward light.", "Even light can help balanced growth.", "Move heavy pots with an adult."),
            ("Notice new growth", "Look for a new leaf, shoot, or flower.", "Growth is a sign your care is helping.", "Save a growth snapshot if you like."),
        ],
        [
            ("Review its growing spot", "Check whether the plant still has enough room, light, and drainage.", "Needs can change as plants grow.", "Ask an adult before repotting."),
            ("Check for leaf changes", "Inspect the plant gently for healthy new growth and any unusual spots.", "A quick look can catch changes early.", "Do not use treatments without an adult."),
            ("Celebrate a milestone", "Take a close look and record what has changed since it joined your garden.", "A scan helps compare its growth story.", "Keep the photo with its growth notes."),
        ],
    )
    result = []
    for stage_index, stage_title in enumerate(titles):
        count = max(3, min(8, care_path_interval(plant, stage_index)))
        instructions = []
        for index in range(count):
            title, action, why, tip = steps[stage_index][index % len(steps[stage_index])]
            instructions.append({"title": title, "do": action, "why": why, "tip": tip})
        result.append({
            "stage_id": f"generic_{stage_index + 1}", "title": stage_title,
            "duration_label": ("Getting started", "Growing", "Established")[stage_index],
            "min_steps": count, "max_steps": min(8, count + 2), "instructions": instructions,
            "care_rules": [
                {"id": "watering", "title": "Check soil moisture", "days": max(2, int(plant.get("watering_frequency_days", 7))), "instruction": "Check the soil and follow the needs of this plant before watering."},
                {"id": "rotation", "title": "Inspect sunlight and turn the pot", "days": 14, "instruction": "Check that light reaches the plant evenly."},
                {"id": "leaf_care", "title": "Inspect the leaves", "days": 30, "instruction": "Look gently for dust, pests, or new growth."},
            ],
            "warnings": ["Follow the care needs for this plant type; do not overwater."],
            "scan_checkpoint": {"id": f"generic_scan_{stage_index + 1}", "title": f"{stage_title} Scan", "when": "When this stage's care steps are complete.", "criteria": "Look for healthy leaves and signs of steady growth."},
        })
    return result


def growth_stages_for(plant: dict[str, Any], database: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    species_id = str(plant.get("species_id") or species_identifier(str(plant.get("species", ""))))
    profile = (database or BOTANICAL_DATABASE).get(species_id)
    if isinstance(profile, dict) and isinstance(profile.get("growth_stages"), list) and profile["growth_stages"]:
        stages = profile["growth_stages"]
        def valid_stage(stage: Any) -> bool:
            if not isinstance(stage, dict) or not isinstance(stage.get("instructions"), list):
                return False
            if not all(isinstance(step, dict) for step in stage["instructions"]):
                return False
            try:
                minimum = int(stage.get("min_steps", len(stage["instructions"])))
            except (TypeError, ValueError):
                return False
            return (
                len(stage["instructions"]) >= max(1, min(8, minimum))
                and isinstance(stage.get("care_rules", []), list)
                and isinstance(stage.get("scan_checkpoint", {}), dict)
            )

        if all(valid_stage(stage) for stage in stages):
            return stages
    return generic_growth_stages(plant)


def ensure_species_profile(database: dict[str, Any], plant: dict[str, Any]) -> dict[str, Any]:
    species = str(plant.get("species", "Green plant"))
    species_id = str(plant.get("species_id") or species_identifier(species))
    plant["species_id"] = species_id
    current = database.get(species_id)
    if not isinstance(current, dict) or not isinstance(current.get("growth_stages"), list):
        database[species_id] = {
            "species_id": species_id,
            "species": species,
            "category": plant.get("category", "potted"),
            "growth_stages": generic_growth_stages(plant),
        }
    return database[species_id]


def care_path_interval(plant: dict[str, Any], stage: int = 0) -> int:
    """Choose a stable, plant-specific number of care steps for this growth interval."""
    species = str(plant.get("species", "")).casefold()
    category = str(plant.get("category", "potted"))
    low, high = (3, 5) if "tomato" in species else CARE_PATH_RANGES.get(category, CARE_PATH_RANGES["potted"])
    identity = f"{plant.get('id', '')}:{species}"
    seed = sum((index + 1) * ord(char) for index, char in enumerate(identity))
    return low + ((seed + max(0, int(stage)) * 2) % (high - low + 1))


def initialize_care_path(plant: dict[str, Any], database: dict[str, Any] | None = None) -> None:
    """Restore the independent path state stored with each plant."""
    try:
        actions = max(0, int(plant.get("care_actions", 0)))
    except (TypeError, ValueError):
        actions = 0
    stages = growth_stages_for(plant, database)
    if any(key not in plant for key in ("care_path_stage", "care_path_steps", "care_path_progress")):
        stage = actions // max(1, care_path_interval(plant))
        stage = min(stage, len(stages) - 1)
        interval = int(stages[stage].get("min_steps", care_path_interval(plant, stage)))
        plant.setdefault("care_path_stage", stage)
        plant.setdefault("care_path_steps", interval)
        plant.setdefault("care_path_progress", actions % interval)
    try:
        plant["care_path_stage"] = max(0, min(len(stages) - 1, int(plant.get("care_path_stage", 0))))
        stage = stages[plant["care_path_stage"]]
        stage_min_steps = int(stage.get("min_steps", care_path_interval(plant, plant["care_path_stage"])))
        plant["care_path_steps"] = max(1, min(8, stage_min_steps))
        plant["care_path_progress"] = max(0, min(plant["care_path_steps"], int(plant.get("care_path_progress", 0))))
        plant.setdefault("care_path_complete", False)
        if not isinstance(plant.get("auto_reminder_state"), dict):
            plant["auto_reminder_state"] = {}
        if not isinstance(plant.get("auto_reminder_enabled"), dict):
            plant["auto_reminder_enabled"] = {}
    except (TypeError, ValueError):
        plant["care_path_stage"] = 0
        plant["care_path_steps"] = int(stages[0].get("min_steps", care_path_interval(plant)))
        plant["care_path_progress"] = 0
        plant["care_path_complete"] = False
        plant["auto_reminder_state"] = {}
        plant["auto_reminder_enabled"] = {}

REFERENCE_PLANTS = [
    {"id": "starter-aloe", "species": "Aloe vera", "name": "Aloe Vera", "category": "potted", "species_id": "aloe_vera"},
    {"id": "starter-tomato", "species": "Tomato", "name": "Tomato", "category": "herb", "species_id": "tomato"},
    {"id": "starter-rose", "species": "Rose", "name": "Rose", "category": "flower", "species_id": "rose"},
]

AZERBAIJAN_CITIES: dict[str, dict[str, Any]] = {
    "baku": {"name": "Baku", "latitude": 40.4093, "longitude": 49.8671, "aliases": ["baku"]},
    "ganja": {"name": "Ganja", "latitude": 40.6828, "longitude": 46.3606, "aliases": ["ganja"]},
    "sumqayit": {"name": "Sumqayit", "latitude": 40.5855, "longitude": 49.6317, "aliases": ["sumqayit", "sumgait"]},
    "mingachevir": {"name": "Mingachevir", "latitude": 40.7703, "longitude": 47.0496, "aliases": ["mingachevir"]},
    "lankaran": {"name": "Lankaran", "latitude": 38.7543, "longitude": 48.8506, "aliases": ["lankaran"]},
    "sheki": {"name": "Sheki", "latitude": 41.1919, "longitude": 47.1706, "aliases": ["sheki"]},
    "gabala": {"name": "Gabala", "latitude": 40.9814, "longitude": 47.8458, "aliases": ["gabala"]},
    "quba": {"name": "Quba", "latitude": 41.3611, "longitude": 48.5134, "aliases": ["quba", "guba"]},
    "shamakhi": {"name": "Shamakhi", "latitude": 40.6314, "longitude": 48.6414, "aliases": ["shamakhi"]},
    "nakhchivan": {"name": "Nakhchivan", "latitude": 39.2089, "longitude": 45.4122, "aliases": ["nakhchivan"]},
    "shusha": {"name": "Shusha", "latitude": 39.7601, "longitude": 46.7501, "aliases": ["shusha"]},
    "khankendi": {"name": "Khankendi", "latitude": 39.8177, "longitude": 46.7528, "aliases": ["khankendi"]},
    "khachmaz": {"name": "Khachmaz", "latitude": 41.4635, "longitude": 48.8060, "aliases": ["khachmaz"]},
    "zaqatala": {"name": "Zaqatala", "latitude": 41.6316, "longitude": 46.6448, "aliases": ["zaqatala"]},
    "shirvan": {"name": "Shirvan", "latitude": 39.9378, "longitude": 48.9290, "aliases": ["shirvan"]},
    "yevlakh": {"name": "Yevlakh", "latitude": 40.6183, "longitude": 47.1501, "aliases": ["yevlakh"]},
    "masalli": {"name": "Masalli", "latitude": 39.0353, "longitude": 48.6654, "aliases": ["masalli"]},
    "qusar": {"name": "Gusar", "latitude": 41.4275, "longitude": 48.4302, "aliases": ["gusar"]},
}
DEFAULT_LOCATION = {"city_id": "baku", "name": "Baku", "latitude": 40.4093, "longitude": 49.8671, "timezone": "Asia/Baku"}
DEFAULT_WEATHER: dict[str, Any] = {
    "temperature": None,
    "wind_speed": None,
    "is_day": None,
    "sunrise": None,
    "sunset": None,
    "timezone": None,
    "utc_offset_seconds": None,
    "humidity": None,
    "weather_code": None,
    "condition": "Waiting for live weather",
    "cloud_cover": None,
    "precipitation": 0.0,
    "sunshine_hours": None,
    "daylight_hours": None,
    "forecast_weather_code": None,
    "forecast_temperature_max": None,
    "observed_at": "",
    "is_live": False,
}


def city_search_key(value: str) -> str:
    folded = ((value or "").casefold()).translate(str.maketrans({chr(305): "i", chr(601): "e", chr(351): "s", chr(231): "c", chr(287): "g", chr(246): "o", chr(252): "u"}))
    return " ".join(folded.split())


def city_location(city_id: str) -> dict[str, Any]:
    city = AZERBAIJAN_CITIES.get(city_id, AZERBAIJAN_CITIES["baku"])
    return {
        "city_id": city_id if city_id in AZERBAIJAN_CITIES else "baku",
        "name": city["name"],
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "timezone": "Asia/Baku",
    }


def resolve_saved_city(saved: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(saved, dict):
        return city_location("baku")
    city_id = str(saved.get("city_id") or "").casefold()
    if city_id in AZERBAIJAN_CITIES:
        return city_location(city_id)
    saved_name = city_search_key(str(saved.get("name") or ""))
    for candidate_id, city in AZERBAIJAN_CITIES.items():
        labels = [city_search_key(city["name"]), *city["aliases"]]
        if any(label == saved_name or (label and label in saved_name) for label in labels):
            return city_location(candidate_id)
    return city_location("baku")


def local_now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None, microsecond=0)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def category_for_species(species: str) -> str:
    name = species.lower()
    core_species = species_identifier(species)
    if core_species == "tomato":
        return "herb"
    if core_species == "rose":
        return "flower"
    if core_species == "aloe_vera":
        return "potted"
    if any(word in name for word in ("tree", "apple", "citrus", "lemon", "olive", "oak", "maple", "fig", "mango", "orange tree")):
        return "tree"
    if any(word in name for word in ("rose", "daisy", "marigold", "sunflower", "orchid", "hibiscus", "tulip", "flower")):
        return "flower"
    if any(word in name for word in ("basil", "mint", "rosemary", "parsley", "thyme", "oregano", "cilantro", "herb")):
        return "herb"
    return "potted"


def default_watering_frequency_days(category: str) -> int:
    return {"tree": 12, "flower": 5, "herb": 3, "potted": 7}.get(category, 7)


def plant_sprite_name(plant: dict[str, Any]) -> str:
    category = plant.get("category", "potted")
    species = str(plant.get("species", "")).lower()
    species_id = str(plant.get("species_id") or species_identifier(f"{species} {plant.get('name', '')}"))
    if species_id == "rose":
        return "rose"
    if species_id == "aloe_vera":
        return "aloe"
    if species_id == "tomato":
        tomato_asset = Path(__file__).resolve().parent / "assets" / "plants" / "tomato.png"
        return "tomato" if tomato_asset.is_file() else "herb"
    if category == "tree":
        return "tree"
    if category == "flower":
        return "flower"
    if category == "herb":
        return "herb"
    if "cactus" in species:
        return "aloe"
    return "leafy"


def sunlight_need_for(plant: dict[str, Any]) -> float:
    if plant.get("sunlight_need_hours"):
        return float(plant["sunlight_need_hours"])
    species_id = str(plant.get("species_id") or species_identifier(f"{plant.get('species', '')} {plant.get('name', '')}"))
    if species_id == "aloe_vera":
        return 5.0
    if species_id == "tomato":
        return 7.0
    if species_id == "rose":
        return 6.0
    return {"tree": 6.0, "flower": 6.0, "herb": 5.5, "potted": 5.0}.get(plant.get("category", "potted"), 5.0)


def daily_forecast_sunlight_hours(weather: dict[str, Any]) -> float | None:
    """Estimate usable light from the live daily forecast and current air conditions."""
    if not weather.get("is_live"):
        return None

    daylight = weather.get("daylight_hours")
    sunshine = weather.get("sunshine_hours")
    if sunshine is None:
        if daylight is None:
            return None
        cloud = clamp(float(weather.get("cloud_cover") or 50), 0, 100)
        sunshine = float(daylight) * (1 - cloud / 100)

    daylight = max(0.1, float(daylight if daylight is not None else 12.0))
    code = weather.get("forecast_weather_code", weather.get("weather_code"))
    code_factor = 1.0
    if code is not None:
        code = int(code)
        if code == 0:
            code_factor = 1.0
        elif code == 1:
            code_factor = 0.94
        elif code == 2:
            code_factor = 0.84
        elif code == 3:
            code_factor = 0.72
        elif code in (45, 48):
            code_factor = 0.62
        elif 51 <= code <= 67 or 80 <= code <= 82:
            code_factor = 0.58
        elif 71 <= code <= 86:
            code_factor = 0.5
        elif code >= 95:
            code_factor = 0.42

    cloud = clamp(float(weather.get("cloud_cover") if weather.get("cloud_cover") is not None else 50), 0, 100)
    cloud_factor = 1 - cloud / 100
    sky_factor = clamp(code_factor * 0.78 + cloud_factor * 0.22, 0.4, 1.0)
    current_temp = float(weather.get("temperature") if weather.get("temperature") is not None else 20)
    forecast_high = weather.get("forecast_temperature_max")
    air_temp = 0.65 * current_temp + 0.35 * float(forecast_high if forecast_high is not None else current_temp)
    warmth_factor = clamp(1 + (air_temp - 20) * 0.008, 0.78, 1.12)
    usable_hours = min(daylight, max(0.0, float(sunshine)) * sky_factor * warmth_factor)
    return round(usable_hours, 1)


def reference_plant_record(definition: dict[str, str], now: datetime) -> dict[str, Any]:
    plant = dict(definition)
    needed_hours = sunlight_need_for(plant)
    plant.update({
        "species_id": str(plant.get("species_id") or species_identifier(str(plant.get("species", "Green plant")))),
        "water": 48.0,
        "sun": 50.0,
        "sunlight_hours": round(needed_hours * 0.5, 1),
        "sunlight_need_hours": needed_hours,
        "watering_frequency_days": default_watering_frequency_days(plant.get("category", "potted")),
        "care_actions": 0,
        "care_log": [],
        "last_environment_at": now.isoformat(),
        "planted_at": now.isoformat(),
    })
    if plant["id"] == "starter-aloe":
        plant["water"] = 45.0
        plant["care_actions"] = 2
    initialize_care_path(plant, BOTANICAL_DATABASE)
    return plant


def migrate_core_three(plants: list[dict[str, Any]], now: datetime) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Keep one saved record per core species and map old IDs to stable core IDs."""
    def saved_actions(item: dict[str, Any]) -> int:
        try:
            return max(0, int(item.get("care_actions", 0)))
        except (TypeError, ValueError):
            return 0

    grouped: dict[str, list[dict[str, Any]]] = {key: [] for key in BOTANICAL_DATABASE}
    for original in plants:
        if not isinstance(original, dict):
            continue
        species_id = str(original.get("species_id") or "")
        if species_id not in grouped:
            species_id = species_identifier(f"{original.get('species', '')} {original.get('name', '')}")
        if species_id in grouped:
            grouped[species_id].append(dict(original))

    migrated: list[dict[str, Any]] = []
    id_remap: dict[str, str] = {}
    for definition in REFERENCE_PLANTS:
        species_id = str(definition["species_id"])
        matches = grouped[species_id]
        matches.sort(key=lambda item: (str(item.get("id")) == definition["id"], saved_actions(item)), reverse=True)
        if matches:
            saved = matches[0]
            target_id = str(definition["id"])
            for item in matches:
                old_id = str(item.get("id") or "")
                if old_id:
                    id_remap[old_id] = target_id
            if len(matches) > 1:
                combined_log = [entry for item in matches for entry in (item.get("care_log") if isinstance(item.get("care_log"), list) else []) if isinstance(entry, dict)]
                combined_journal = [entry for item in matches for entry in (item.get("journal") if isinstance(item.get("journal"), list) else []) if isinstance(entry, dict)]
                saved["care_log"] = sorted(combined_log, key=lambda item: str(item.get("time", "")), reverse=True)[:40]
                saved["journal"] = sorted(combined_journal, key=lambda item: str(item.get("time", "")), reverse=True)[:60]
                saved["care_actions"] = max(saved_actions(item) for item in matches)
            saved.update({
                "id": target_id,
                "species": definition["species"],
                "species_id": species_id,
                "name": definition["name"],
                "category": definition["category"],
            })
            needed_hours = sunlight_need_for(definition)
            try:
                old_sun = clamp(float(saved.get("sun", 50)), 0, 100)
            except (TypeError, ValueError):
                old_sun = 50.0
            saved["sunlight_need_hours"] = needed_hours
            saved["sunlight_hours"] = round(needed_hours * old_sun / 100, 1)
            migrated.append(saved)
        else:
            created = reference_plant_record(definition, now)
            migrated.append(created)
            id_remap[str(definition["id"])] = str(definition["id"])
    return migrated, id_remap


def weather_description(code: int | None) -> tuple[str, str]:
    if code is None:
        return "Weather available", "🌤️"
    if code == 0:
        return "Clear sky", "☀️"
    if code == 1:
        return "Mostly clear", "🌤️"
    if code == 2:
        return "Partly cloudy", "⛅"
    if code == 3:
        return "Overcast", "☁️"
    if code in (45, 48):
        return "Foggy", "🌫️"
    if 51 <= code <= 57:
        return "Drizzle", "🌦️"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "Rain", "🌧️"
    if 71 <= code <= 77 or 85 <= code <= 86:
        return "Snow", "❄️"
    if code >= 95:
        return "Thunderstorm", "⛈️"
    return "Clouds and sun", "🌥️"


def weather_icon_for_code(code: int | None) -> Any:
    if code is None:
        return ft.Icons.CLOUD_ROUNDED
    if code == 0:
        return ft.Icons.SUNNY
    if code in (1, 2, 3, 45, 48):
        return ft.Icons.CLOUD_ROUNDED
    if 51 <= code <= 67 or 80 <= code <= 82:
        return ft.Icons.WATER_DROP_ROUNDED
    if 71 <= code <= 77 or 85 <= code <= 86:
        return ft.Icons.AC_UNIT_ROUNDED
    if code >= 95:
        return ft.Icons.THUNDERSTORM_ROUNDED
    return ft.Icons.SUNNY


def fetch_live_weather(latitude: float, longitude: float) -> dict[str, Any]:
    """Fetch current conditions and the full daily sunlight forecast."""
    params = urllib.parse.urlencode({
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,weather_code,cloud_cover,precipitation,wind_speed_10m,is_day",
        "daily": "weather_code,sunshine_duration,daylight_duration,temperature_2m_max,sunrise,sunset",
        "wind_speed_unit": "kmh",
        "timezone": "Asia/Baku",
        "forecast_days": 1,
    })
    request = urllib.request.Request(
        f"https://api.open-meteo.com/v1/forecast?{params}",
        headers={"User-Agent": "PlantGarden/1.0 (Flet app)"},
    )
    with urllib.request.urlopen(request, timeout=9) as response:
        payload = json.loads(response.read().decode("utf-8"))
    current = payload["current"]
    daily = payload.get("daily", {})
    code_value = current.get("weather_code")
    code = int(code_value) if code_value is not None else None
    condition, _ = weather_description(code)
    forecast_code_values = daily.get("weather_code") or []
    forecast_code = int(forecast_code_values[0]) if forecast_code_values and forecast_code_values[0] is not None else code

    def daily_hours(field: str) -> float | None:
        values = daily.get(field) or []
        return round(float(values[0]) / 3600, 1) if values and values[0] is not None else None

    def daily_value(field: str) -> float | None:
        values = daily.get(field) or []
        return float(values[0]) if values and values[0] is not None else None

    def daily_time(field: str) -> str | None:
        values = daily.get(field) or []
        return str(values[0]) if values and values[0] is not None else None

    return {
        "temperature": float(current["temperature_2m"]),
        "wind_speed": float(current.get("wind_speed_10m", 0)),
        "is_day": bool(int(current["is_day"])) if current.get("is_day") is not None else None,
        "sunrise": daily_time("sunrise"),
        "sunset": daily_time("sunset"),
        "timezone": payload.get("timezone"),
        "utc_offset_seconds": int(payload.get("utc_offset_seconds", 0)),
        "humidity": float(current.get("relative_humidity_2m", 50)),
        "weather_code": code,
        "condition": condition,
        "cloud_cover": float(current.get("cloud_cover", 50)),
        "precipitation": float(current.get("precipitation", 0)),
        "sunshine_hours": daily_hours("sunshine_duration"),
        "daylight_hours": daily_hours("daylight_duration"),
        "forecast_weather_code": forecast_code,
        "forecast_temperature_max": daily_value("temperature_2m_max"),
        "observed_at": str(current.get("time", "")),
        "is_live": True,
    }


def create_default_data(now: datetime) -> dict[str, Any]:
    today = now.date().isoformat()
    species_database = json.loads(json.dumps(BOTANICAL_DATABASE))
    return {
        "version": 10,
        "core_three_v1": True,
        "reference_garden_v1": True,
        "narmin_empty_account_v1": True,
        "xp": 0,
        "streak": 0,
        "last_care_date": "",
        "dew_drops": 0,
        "clock_offset_hours": 0,
        "last_quest_date": today,
        "last_chest_date": "",
        "unlocked_badges": [],
        "plants": [],
        "species_database": species_database,
        "selected_plant_id": None,
        "reminder_filter_id": "all",
        "daily_quests": {quest["id"]: False for quest in QUESTS},
        "discovered_plants": [],
        "plant_cards": [],
        "garden_decor": [],
        "reminders": [],
        "last_scan": None,
        "scan_history": [],
        "weather_location": dict(DEFAULT_LOCATION),
        "weather": dict(DEFAULT_WEATHER),
    }


class UserStore:
    """JSON credential store containing only the seeded Narmin account."""

    USERNAME = "Narmin"
    EMAIL = "narmin@gmail.com"
    HASH_ROUNDS = 310_000
    SEED_SALT = "d71d3e3c95be6b168468b216951979b0"
    SEED_PASSWORD_HASH = "8f2466351639eb39c55073e231f331f9bb050a379097bcfe4ee24bf22fce26f5"

    def __init__(self) -> None:
        data_dir = Path(os.environ.get("FLET_APP_STORAGE_DATA", Path(__file__).resolve().parent))
        self.path = data_dir / "users.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = self.load()

    @classmethod
    def hash_password(cls, password: str, salt: bytes) -> str:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, cls.HASH_ROUNDS).hex()

    @classmethod
    def seed_user(cls) -> dict[str, Any]:
        return {
            "username": cls.USERNAME,
            "email": cls.EMAIL,
            "salt": cls.SEED_SALT,
            "password_hash": cls.SEED_PASSWORD_HASH,
        }

    def save(self) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.path)

    def load(self) -> dict[str, Any]:
        loaded: dict[str, Any] = {}
        try:
            if self.path.exists():
                candidate = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(candidate, dict):
                    loaded = candidate
        except (OSError, json.JSONDecodeError):
            loaded = {}

        users = loaded.get("users") if isinstance(loaded.get("users"), list) else []
        narmin = next((
            user for user in users
            if isinstance(user, dict)
            and str(user.get("username", "")).strip().casefold() == self.USERNAME.casefold()
            and str(user.get("email", "")).strip().casefold() == self.EMAIL.casefold()
            and user.get("seed_version") == 1
        ), None)
        if narmin is None:
            narmin = self.seed_user()
        else:
            narmin = {
                "username": self.USERNAME,
                "email": self.EMAIL,
                "salt": str(narmin.get("salt", "")),
                "password_hash": str(narmin.get("password_hash", "")),
            }
            try:
                if len(bytes.fromhex(narmin["salt"])) < 16 or len(bytes.fromhex(narmin["password_hash"])) != 32:
                    narmin = self.seed_user()
            except ValueError:
                narmin = self.seed_user()
        narmin["seed_version"] = 1
        normalized = {"version": 1, "users": [narmin]}
        if loaded != normalized:
            self.data = normalized
            self.save()
        return normalized

    def verify(self, username_or_email: str, password: str) -> bool:
        login = username_or_email.strip().casefold()
        if login not in {self.USERNAME.casefold(), self.EMAIL.casefold()}:
            return False
        user = self.data["users"][0]
        try:
            salt = bytes.fromhex(str(user["salt"]))
            expected = bytes.fromhex(str(user["password_hash"]))
        except (KeyError, ValueError):
            return False
        actual = bytes.fromhex(self.hash_password(password, salt))
        return hmac.compare_digest(actual, expected)


class GardenStore:
    """Atomic JSON persistence with forward-only garden migrations."""

    def __init__(self) -> None:
        data_dir = Path(os.environ.get("FLET_APP_STORAGE_DATA", Path(__file__).resolve().parent))
        self.path = data_dir / "garden_data.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = self.load()

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            self.data = create_default_data(local_now())
            self.save()
            return self.data
        try:
            with self.path.open("r", encoding="utf-8") as file:
                loaded = json.load(file)
            if not isinstance(loaded, dict):
                raise ValueError("Garden save must be a JSON object")
            now = local_now()
            # A save from before the Narmin account seed belongs to the old demo garden.
            # Start that account with a clean, empty state exactly once.
            if not loaded.get("narmin_empty_account_v1"):
                self.data = create_default_data(now)
                self.save()
                return self.data
            base = create_default_data(now)
            base.update(loaded)
            base["version"] = 10
            base["narmin_empty_account_v1"] = True
            species_database = json.loads(json.dumps(BOTANICAL_DATABASE))
            base["species_database"] = species_database
            if not isinstance(base.get("plants"), list):
                base["plants"] = []
            core_migration = not bool(loaded.get("core_three_v1"))
            id_remap: dict[str, str] = {}
            source_plants = list(base["plants"])
            if core_migration:
                source_plants, id_remap = migrate_core_three(source_plants, now)
            legacy_stamp = str(loaded.get("last_simulated_at") or loaded.get("last_environment_at") or now.isoformat())
            normalized_plants: list[dict[str, Any]] = []
            for index, original in enumerate(source_plants):
                if not isinstance(original, dict):
                    continue
                plant = dict(original)
                plant.setdefault("id", f"plant-{index + 1}")
                plant.setdefault("species", "Green plant")
                plant.setdefault("name", plant["species"])
                plant["category"] = plant.get("category") if plant.get("category") in CATEGORY_LABELS else category_for_species(plant["species"])
                plant.setdefault("species_id", species_identifier(plant["species"]))
                try:
                    frequency_days = int(plant.get("watering_frequency_days", default_watering_frequency_days(plant["category"])))
                except (TypeError, ValueError):
                    frequency_days = default_watering_frequency_days(plant["category"])
                plant["watering_frequency_days"] = max(1, min(30, frequency_days))
                plant["water"] = clamp(float(plant.get("water", 45)), 0, 100)
                plant["sun"] = clamp(float(plant.get("sun", 50)), 0, 100)
                plant.setdefault("sunlight_hours", round(sunlight_need_for(plant) * plant["sun"] / 100, 1))
                plant.setdefault("sunlight_need_hours", sunlight_need_for(plant))
                plant.pop("sunlight_day", None)
                plant.setdefault("care_actions", 0)
                ensure_species_profile(base["species_database"], plant)
                initialize_care_path(plant, base["species_database"])
                if not isinstance(plant.get("care_log"), list):
                    plant["care_log"] = []
                if not isinstance(plant.get("journal"), list):
                    plant["journal"] = []
                plant.setdefault("quiz_date", "")
                plant.setdefault("quiz_answered", False)
                plant.setdefault("last_environment_at", legacy_stamp)
                if not plant.get("planted_at"):
                    history_stamps = [
                        str(entry.get("time"))
                        for entry in [*plant.get("care_log", []), *plant.get("journal", [])]
                        if isinstance(entry, dict) and entry.get("time")
                    ]
                    plant["planted_at"] = min(history_stamps) if history_stamps else str(plant.get("last_environment_at") or legacy_stamp)
                normalized_plants.append(plant)
            for plant in normalized_plants:
                plant["species_id"] = species_identifier(str(plant.get("species_id") or plant.get("species", "Green plant")))
                canonical_name = CORE_SPECIES_NAMES.get(plant["species_id"])
                if canonical_name:
                    plant["species"] = canonical_name
                    if species_identifier(str(plant.get("name", ""))) == plant["species_id"]:
                        plant["name"] = canonical_name
                ensure_species_profile(base["species_database"], plant)
                initialize_care_path(plant, base["species_database"])
            base["reference_garden_v1"] = True
            base["core_three_v1"] = True
            base["plants"] = normalized_plants
            valid_ids = {plant["id"] for plant in normalized_plants}
            saved_selected = loaded.get("selected_plant_id") or loaded.get("active_plant_id")
            if saved_selected is not None:
                saved_selected = id_remap.get(str(saved_selected), str(saved_selected))
            base["selected_plant_id"] = saved_selected
            if base["selected_plant_id"] not in valid_ids:
                base["selected_plant_id"] = next((plant["id"] for plant in normalized_plants if plant.get("species_id") == "aloe_vera"), normalized_plants[0]["id"] if normalized_plants else None)
            saved_filter = str(loaded.get("reminder_filter_id") or base["selected_plant_id"] or "all")
            if saved_filter != "all":
                saved_filter = id_remap.get(saved_filter, saved_filter)
                if saved_filter not in valid_ids:
                    saved_filter = str(base["selected_plant_id"] or "all")
            base["reminder_filter_id"] = saved_filter
            if not isinstance(base.get("reminders"), list):
                base["reminders"] = []
            normalized_reminders = []
            valid_plant_ids = {str(plant["id"]) for plant in normalized_plants}
            for index, original_reminder in enumerate(base["reminders"]):
                if not isinstance(original_reminder, dict):
                    continue
                reminder = dict(original_reminder)
                reminder.setdefault("id", f"reminder-{index + 1}")
                reminder.setdefault("title", "Plant care")
                reminder.setdefault("time", "09:00")
                reminder.setdefault("repeat", "daily")
                reminder.setdefault("target", "selected")
                reminder.setdefault("enabled", True)
                reminder.setdefault("created", now.date().isoformat())
                reminder.setdefault("last_done", "")
                if reminder.get("plant_id") is not None:
                    reminder["plant_id"] = id_remap.get(str(reminder["plant_id"]), str(reminder["plant_id"]))
                    if reminder["plant_id"] not in valid_plant_ids:
                        reminder.pop("plant_id", None)
                reminder["id"] = str(reminder["id"])
                reminder["title"] = str(reminder["title"])[:80]
                reminder["time"] = str(reminder.get("time") or "09:00")
                reminder["repeat"] = str(reminder.get("repeat") or "daily")
                reminder["enabled"] = bool(reminder.get("enabled", True))
                normalized_reminders.append(reminder)
            base["reminders"] = normalized_reminders
            loaded_quests = base.get("daily_quests")
            loaded_quests = loaded_quests if isinstance(loaded_quests, dict) else {}
            base["daily_quests"] = {quest["id"]: bool(loaded_quests.get(quest["id"], False)) for quest in QUESTS}
            discovered = loaded.get("discovered_plants", [])
            discovered_names = [canonical_core_species_name(str(item)) or str(item) for item in discovered if item] if isinstance(discovered, list) else []
            base["discovered_plants"] = list(dict.fromkeys(discovered_names))[:20]
            saved_cards = loaded.get("plant_cards", [])
            base["plant_cards"] = [
                {"species": canonical_core_species_name(str(item.get("species", "Mystery plant"))) or str(item.get("species", "Mystery plant")), "difficulty": english_saved_copy(item.get("difficulty"), "Growing - two stars", 48), "fact": english_saved_copy(item.get("fact"), "Every plant has its own way of growing.")}
                for item in saved_cards if isinstance(item, dict)
            ][:20] if isinstance(saved_cards, list) else []
            history = loaded.get("scan_history", [])
            normalized_history: list[dict[str, Any]] = []
            if isinstance(history, list):
                for item in history:
                    if not isinstance(item, dict) or not str(item.get("species", "")).strip():
                        continue
                    species = str(item.get("species", "Mystery plant"))[:100]
                    canonical_name = canonical_core_species_name(species)
                    if canonical_name:
                        species = canonical_name
                    history_name = str(item.get("name") or species.split()[0])[:48]
                    if canonical_name and canonical_core_species_name(history_name) == canonical_name:
                        history_name = canonical_name
                    category = item.get("category") if item.get("category") in CATEGORY_LABELS else category_for_species(species)
                    normalized_history.append({
                        "id": str(item.get("id") or uuid.uuid4().hex[:12]),
                        "scan_id": str(item.get("scan_id") or item.get("id") or uuid.uuid4().hex[:12]),
                        "name": history_name,
                        "species": species,
                        "species_id": species_identifier(str(item.get("species_id") or species)),
                        "category": category,
                        "scanned_at": str(item.get("scanned_at") or "")[:40],
                        "source": str(item.get("source") or ("Gemini Vision" if isinstance(item.get("confidence"), int) else "Offline plant guide")),
                        "pet_id": str(item.get("pet_id") or ""),
                        "pet_name": str(item.get("pet_name") or "")[:48],
                        "image_data": str(item.get("image_data") or "")[:2_000_000],
                        "fact": english_saved_copy(item.get("fact"), "A new plant discovered in the garden."),
                        "diagnosis": english_saved_copy(item.get("diagnosis"), "Plant clues collected."),
                        "mission": english_saved_copy(item.get("mission"), "Keep observing its leaves."),
                        "difficulty": english_saved_copy(item.get("difficulty"), "Growing - two stars", 48),
                        "health_note": english_saved_copy(item.get("health_note") or item.get("diagnosis"), "Plant clues collected."),
                        "care_tip": english_saved_copy(item.get("care_tip") or item.get("mission"), "Keep observing its leaves."),
                        **({"confidence": max(0, min(100, item["confidence"]))} if isinstance(item.get("confidence"), int) and not isinstance(item.get("confidence"), bool) else {}),
                    })
            if not normalized_history:
                legacy_results = loaded.get("plant_cards", []) if isinstance(loaded.get("plant_cards"), list) else []
                last_scan = loaded.get("last_scan")
                if isinstance(last_scan, dict):
                    legacy_results = [last_scan, *legacy_results]
                seen_species: set[str] = set()
                for item in legacy_results:
                    if not isinstance(item, dict) or not str(item.get("species", "")).strip():
                        continue
                    species = str(item["species"]).strip()
                    species = canonical_core_species_name(species) or species
                    if species.casefold() in seen_species:
                        continue
                    seen_species.add(species.casefold())
                    legacy_scan_id = str(item.get("scan_id") or item.get("id") or uuid.uuid4().hex[:12])
                    normalized_history.append({
                        "id": legacy_scan_id,
                        "scan_id": legacy_scan_id,
                        "name": str(item.get("pet_name") or species.split()[0]),
                        "pet_name": str(item.get("pet_name") or ""),
                        "pet_id": str(item.get("pet_id") or ""),
                        "species": species,
                        "species_id": species_identifier(str(item.get("species_id") or species)),
                        "category": category_for_species(species),
                        "scanned_at": str(item.get("scanned_at") or ""),
                        "source": str(item.get("source") or "Offline plant guide"),
                        "image_data": str(item.get("image_data") or "")[:2_000_000],
                        "fact": english_saved_copy(item.get("fact"), "A plant previously discovered in your garden."),
                        "diagnosis": english_saved_copy(item.get("diagnosis"), "Plant clues collected."),
                        "mission": english_saved_copy(item.get("mission"), "Keep observing its leaves."),
                        "difficulty": english_saved_copy(item.get("difficulty"), "Growing - two stars", 48),
                    })
            base["scan_history"] = normalized_history[:100]
            saved_scan = loaded.get("last_scan")
            if isinstance(saved_scan, dict):
                saved_scan = dict(saved_scan)
                saved_scan["image_data"] = str(saved_scan.get("image_data") or "")[:2_000_000]
                canonical_name = canonical_core_species_name(str(saved_scan.get("species", "")))
                if canonical_name:
                    saved_scan["species"] = canonical_name
                    saved_scan["species_id"] = species_identifier(canonical_name)
                    if canonical_core_species_name(str(saved_scan.get("name", ""))) == canonical_name:
                        saved_scan["name"] = canonical_name
                for field, fallback, limit in (
                    ("fact", "A plant has its own clues in the leaves.", 280),
                    ("diagnosis", "Plant clues collected.", 280),
                    ("health_note", "Plant clues collected.", 280),
                    ("mission", "Keep observing its leaves.", 280),
                    ("care_tip", "Check the soil before watering.", 280),
                    ("difficulty", "Growing - two stars", 48),
                    ("health_status", "The photo does not show enough detail to assess the plant.", 240),
                    ("tip", "Take a bright, close photo of the leaves and stem.", 240),
                ):
                    if field in saved_scan:
                        saved_scan[field] = english_saved_copy(saved_scan.get(field), fallback, limit)
                base["last_scan"] = saved_scan
            else:
                base["last_scan"] = None
            decor = loaded.get("garden_decor", [])
            valid_decor = {item["id"] for item in GARDEN_DECOR}
            base["garden_decor"] = list(dict.fromkeys(item for item in decor if item in valid_decor)) if isinstance(decor, list) else []
            saved_badges = base.get("unlocked_badges")
            base["unlocked_badges"] = [key for key in saved_badges if key in BADGE_INFO] if isinstance(saved_badges, list) else []
            location = loaded.get("weather_location")
            if not isinstance(location, dict) or "latitude" not in location or "longitude" not in location:
                base["weather_location"] = dict(DEFAULT_LOCATION)
            else:
                base["weather_location"] = resolve_saved_city(location)
            weather = loaded.get("weather")
            if not isinstance(weather, dict):
                base["weather"] = dict(DEFAULT_WEATHER)
            else:
                merged_weather = dict(DEFAULT_WEATHER)
                merged_weather.update(weather)
                for retired_field in ("solar_radiation", "forecast_temperature_min"):
                    merged_weather.pop(retired_field, None)
                base["weather"] = merged_weather
            # Drop fields retired by the plant-profile migration.
            for key in ("unlocked_pets", "active_pet", "pet_bond", "last_feed_date", "active_plant_id", "last_simulated_at"):
                base.pop(key, None)
            base.pop("last_environment_at", None)
            base.pop("seed_chests", None)
            base["version"] = 9
            self.data = base
            if core_migration or int(loaded.get("version", 0) or 0) < 9:
                self.save()
            return base
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            try:
                damaged = self.path.with_suffix(".json.broken")
                if not damaged.exists():
                    self.path.replace(damaged)
            except OSError:
                pass
            self.data = create_default_data(local_now())
            self.save()
            return self.data

    def save(self) -> None:
        temp = self.path.with_suffix(".json.tmp")
        try:
            with temp.open("w", encoding="utf-8") as file:
                json.dump(self.data, file, ensure_ascii=False, indent=2)
            temp.replace(self.path)
        except OSError:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def app_button(
    label: str,
    on_click: Any,
    *,
    icon: Any = None,
    bgcolor: str = GREEN,
    color: str = WHITE,
    expand: bool = False,
    disabled: bool = False,
) -> ft.Button:
    button_bgcolor = "#DCE6DA" if disabled else bgcolor
    button_color = "#8A9B8D" if disabled else color

    def hover(e: Any) -> None:
        e.control.scale = 1.035 if e.data == "true" and not disabled else 1.0
        e.control.update()

    return ft.Button(
        content=label,
        icon=icon,
        on_click=on_click,
        on_hover=hover,
        bgcolor=button_bgcolor,
        color=button_color,
        height=48,
        expand=expand,
        disabled=disabled,
        elevation=0 if disabled else 1 if bgcolor == GREEN else 0,
        animate_scale=ft.Animation(180, ft.AnimationCurve.EASE_OUT_BACK),
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=16),
            padding=ft.Padding.symmetric(horizontal=15, vertical=11),
            overlay_color="#183B7A45",
        ),
    )


def text(value: str, size: int = 16, color: str = INK, bold: bool = False, **kwargs: Any) -> ft.Text:
    size = max(12, size)
    if isinstance(color, str) and color.casefold() == ORANGE.casefold():
        color = AMBER_TEXT
    return ft.Text(
        value,
        size=size,
        color=color,
        font_family="Nunito",
        font_family_fallback=["Roboto", "Arial"],
        weight=ft.FontWeight.W_700 if bold else ft.FontWeight.W_400,
        **kwargs,
    )


def panel(content: ft.Control, *, bgcolor: str = WHITE, padding: int = 16, margin: Any = None) -> ft.Container:
    def hover(e: Any) -> None:
        e.control.scale = 1.012 if e.data == "true" else 1.0
        e.control.update()

    return ft.Container(
        content=content,
        bgcolor=bgcolor,
        padding=padding,
        margin=margin,
        border=ft.Border.all(1, "#E5EEE4"),
        border_radius=24,
        animate_scale=ft.Animation(190, ft.AnimationCurve.EASE_OUT),
        on_hover=hover,
        shadow=ft.BoxShadow(blur_radius=20, color="#183C2913", offset=(0, 6)),
    )


def progress_bar(value: float, color: str, bgcolor: str = "#E9EEE6", *, width: float | None = None) -> ft.Control:
    fraction = clamp(value / 100, 0, 1)
    filled = max(1, round(fraction * 100))
    remainder = max(1, 100 - filled)
    return ft.Row(
        expand=width is None,
        width=width,
        height=11,
        spacing=3,
        controls=[
            ft.Container(expand=filled, height=11, bgcolor=color, border_radius=9, animate_size=ft.Animation(520, ft.AnimationCurve.EASE_OUT)),
            ft.Container(expand=remainder, height=11, bgcolor=bgcolor, border_radius=9, animate_size=ft.Animation(520, ft.AnimationCurve.EASE_OUT)),
        ],
    )


def meter_color(value: float, *, water: bool) -> str:
    if value < 25:
        return RED
    if water:
        return ORANGE if value > 90 else BLUE
    return ORANGE


def plant_sprite(plant: dict[str, Any], width: int, height: int) -> ft.Image:
    sprite = plant_sprite_name(plant)
    return ft.Image(
        src=f"plants/{sprite}.png",
        width=width,
        height=height,
        fit=ft.BoxFit.CONTAIN,
        filter_quality=ft.FilterQuality.HIGH,
        cache_width=width * 2,
        cache_height=height * 2,
        gapless_playback=True,
        fade_in_animation=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
        semantics_label=f"Illustration of {plant.get('species', 'a green plant')}",
        error_content=ft.Container(
            width=width,
            height=height,
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.SPA_OUTLINED, size=min(width, height) * 0.56, color=GREEN),
        ),
    )


def mascot_sprite(pose: str, width: int, height: int) -> ft.Image:
    return ft.Image(
        src=f"mascot/{pose}.png",
        width=width,
        height=height,
        fit=ft.BoxFit.CONTAIN,
        filter_quality=ft.FilterQuality.HIGH,
        gapless_playback=True,
        semantics_label=f"Greeny Lab cactus mascot, {pose} pose",
        error_content=ft.Icon(ft.Icons.SPA_OUTLINED, color=GREEN, size=min(width, height) * 0.55),
    )


def _build_app(page: ft.Page) -> None:
    page.title = "Greeny Lab — My Cozy Garden"
    page.padding = 0
    page.bgcolor = CREAM
    page.fonts = {"Nunito": "fonts/Nunito-Variable.ttf"}
    page.theme = ft.Theme(
        color_scheme_seed=GREEN,
        font_family="Nunito",
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
        scaffold_bgcolor=CREAM,
        navigation_bar_theme=ft.NavigationBarTheme(
            bgcolor=WHITE,
            indicator_color="#DDEED9",
            label_text_style={
                ft.ControlState.DEFAULT: ft.TextStyle(size=13, color=MUTED, weight=ft.FontWeight.W_500),
                ft.ControlState.SELECTED: ft.TextStyle(size=13, color=DEEP_GREEN, weight=ft.FontWeight.W_700),
            },
        ),
    )
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.spacing = 0
    try:
        page.window.width = 430
        page.window.height = 840
        page.window.min_width = 360
        page.window.min_height = 680
    except (AttributeError, TypeError):
        pass

    store = GardenStore()
    data = store.data
    data["weather_location"] = resolve_saved_city(data.get("weather_location"))
    current_tab = 0
    active_plant_id: str | None = None
    reminder_filter_id = str(data.get("reminder_filter_id") or data.get("selected_plant_id") or "all")
    selected_sample: str | None = None
    selected_image: bytes | None = None
    selected_image_name = ""
    scan_result: dict[str, Any] | None = data.get("last_scan")
    selected_scan: dict[str, Any] | None = None
    garden_preview_mode = "auto"
    scan_busy = False
    scan_error: str | None = None
    scan_error_kind = ""
    weather_busy = False
    weather_refresh_pending = False
    weather_refresh_pending_silent = True
    scan_source = str((scan_result or {}).get("source") or ("Offline plant guide" if scan_result else "Offline plant clues"))
    plant_reactions: dict[str, str] = {}
    plant_motion_nodes: dict[str, ft.Container] = {}
    reaction_bubbles: dict[str, ft.Container] = {}
    reaction_labels: dict[str, ft.Text] = {}
    reaction_sparkles: dict[str, ft.Container] = {}
    watering_splashes: dict[str, ft.Container] = {}
    watering_sessions: dict[str, dict[str, Any]] = {}
    watering_finishing: set[str] = set()
    hydration_fill_nodes: dict[str, ft.Container] = {}
    hydration_percent_nodes: dict[str, ft.Text] = {}
    watering_feedback_nodes: dict[str, ft.Text] = {}
    watering_targets: dict[str, ft.Container] = {}
    watering_can_nodes: dict[str, ft.Container] = {}
    watering_drops_nodes: dict[str, ft.Container] = {}
    path_view_nodes: dict[str, ft.Container] = {}
    path_reveal_pending: set[str] = set()
    yard_motion_nodes: dict[str, ft.Container] = {}
    weather_scene_nodes: dict[str, Any] = {}
    journal_target_id: str | None = None
    journal_pending_photo: tuple[str, bytes] | None = None

    def clock_now() -> datetime:
        return local_now() + timedelta(hours=float(data.get("clock_offset_hours", 0)))

    def get_plant(plant_id: str | None = None) -> dict[str, Any]:
        wanted = plant_id or data.get("selected_plant_id")
        found = next((plant for plant in data["plants"] if plant.get("id") == wanted), None)
        if found:
            return found
        if not data["plants"]:
            return {
                "id": "__empty_garden__",
                "name": "your first plant",
                "species": "Plant",
                "category": "potted",
                "water": 0,
                "sun": 0,
                "sunlight_hours": 0,
                "sunlight_need_hours": 5,
                "care_actions": 0,
            }
        data["selected_plant_id"] = data["plants"][0]["id"]
        return data["plants"][0]

    def get_weather() -> dict[str, Any]:
        return data.get("weather") or dict(DEFAULT_WEATHER)

    def location_now() -> datetime:
        weather = get_weather()
        location = data.get("weather_location", DEFAULT_LOCATION)
        timezone_name = weather.get("timezone") or location.get("timezone")
        if not timezone_name and abs(float(location.get("latitude", 0)) - DEFAULT_LOCATION["latitude"]) < 0.02 and abs(float(location.get("longitude", 0)) - DEFAULT_LOCATION["longitude"]) < 0.02:
            timezone_name = DEFAULT_LOCATION.get("timezone")
        if timezone_name:
            try:
                return datetime.now(ZoneInfo(str(timezone_name))).replace(tzinfo=None)
            except (ZoneInfoNotFoundError, ValueError):
                pass
        try:
            offset = int(weather.get("utc_offset_seconds") or 0)
        except (TypeError, ValueError):
            offset = 0
        return (datetime.now(timezone.utc) + timedelta(seconds=offset)).replace(tzinfo=None)

    def weather_kind(weather: dict[str, Any] | None = None) -> str:
        weather = weather or get_weather()
        try:
            code = int(weather.get("weather_code")) if weather.get("weather_code") is not None else None
        except (TypeError, ValueError):
            code = None
        if code is not None and code >= 95:
            return "thunderstorm"
        if code is not None and (71 <= code <= 77 or 85 <= code <= 86):
            return "snow"
        if code is not None and (51 <= code <= 67 or 80 <= code <= 82):
            return "rain"
        if code in (2, 3, 45, 48):
            return "cloudy"
        try:
            if float(weather.get("precipitation") or 0) > 0.05:
                return "rain"
        except (TypeError, ValueError):
            pass
        return "clear"

    def garden_scene_state() -> tuple[str, str]:
        weather = get_weather()
        kind = weather_kind(weather)
        preview = garden_preview_mode
        if preview == "dawn":
            return "dawn", kind
        if preview in {"golden", "evening"}:
            return "golden", kind
        if preview == "night":
            return "night", kind
        if preview == "day":
            return "day", kind
        if preview == "rain":
            return "day", "rain"
        if preview == "snow":
            return "day", "snow"
        if preview == "thunder":
            return "day", "thunderstorm"
        if preview == "cloudy":
            return "day", "cloudy"
        if preview == "clear":
            return "day", "clear"

        now = location_now()
        try:
            sunrise = datetime.fromisoformat(str(weather.get("sunrise"))).replace(tzinfo=None)
            sunset = datetime.fromisoformat(str(weather.get("sunset"))).replace(tzinfo=None)
            rise_minutes = sunrise.hour * 60 + sunrise.minute
            set_minutes = sunset.hour * 60 + sunset.minute
            now_minutes = now.hour * 60 + now.minute
            if rise_minutes - 45 <= now_minutes <= rise_minutes + 75:
                phase = "dawn"
            elif set_minutes - 65 <= now_minutes <= set_minutes + 80:
                phase = "golden"
            elif rise_minutes + 75 < now_minutes < set_minutes - 65:
                phase = "day"
            else:
                phase = "night"
        except (TypeError, ValueError):
            is_day = weather.get("is_day")
            if is_day is not None:
                phase = "day" if bool(is_day) else "night"
            else:
                phase = "day" if 6 <= now.hour < 19 else "night"
        return phase, kind

    def daylight_progress() -> float:
        weather = get_weather()
        try:
            sunrise = datetime.fromisoformat(str(weather.get("sunrise"))).replace(tzinfo=None)
            sunset = datetime.fromisoformat(str(weather.get("sunset"))).replace(tzinfo=None)
            start = sunrise.hour * 60 + sunrise.minute
            end = sunset.hour * 60 + sunset.minute
            current = location_now()
            minute = current.hour * 60 + current.minute
            return clamp((minute - start) / max(1, end - start), 0, 1)
        except (TypeError, ValueError):
            return clamp((location_now().hour - 6) / 13, 0, 1)

    def scene_palette(phase: str, condition: str) -> tuple[list[str], list[str], str, str, str]:
        if phase == "dawn":
            return ["#F2A89A", "#FFE0C1"], ["#B5D97F", "#83BD6B", "#639D59"], ["#A7D873", "#9ACD6B", "#B9DD83"], "#82BA66", "#A94E3E"
        if phase == "golden":
            return ["#ECA57D", "#B78CA9"], ["#AFCF79", "#7EAD66", "#618F58"], ["#A9CD76", "#98C06D", "#B3D27E"], "#79AA61", "#80524F"
        if phase == "night":
            return ["#111B3A", "#4B5577"], ["#466846", "#345B43", "#254A3A"], ["#52744C", "#486A48", "#5A7950"], "#315540", "#50645B"
        if condition in {"rain", "thunderstorm", "snow", "cloudy"}:
            return ["#91A8B6", "#C3D0CC"], ["#A6C986", "#7BAE73", "#5E9163"], ["#A8CF7E", "#9BC677", "#AED285"], "#78AD69", "#536C71"
        return ["#73CFF1", "#DFF6FF"], ["#C5F184", "#86CF66", "#67B85C"], ["#A9E66D", "#97DC63", "#B3EC70"], "#88D45E", "#456A71"

    def temperature_c() -> float:
        current = get_weather().get("temperature")
        return float(current) if current is not None else 20.0

    def forecast_sunlight_hours(weather: dict[str, Any] | None = None) -> float | None:
        return daily_forecast_sunlight_hours(weather or get_weather())

    def weather_sunlight_factor() -> float:
        weather = get_weather()
        estimated = forecast_sunlight_hours(weather)
        if estimated is None:
            return 0.25
        daylight = max(0.1, float(weather.get("daylight_hours") or 12))
        return clamp(estimated / daylight, 0.25, 1.2)

    def sync_environment() -> None:
        """Apply elapsed-time water loss and forecast-derived sunlight per plant."""
        now = clock_now()
        weather = get_weather()
        temperature = temperature_c()
        humidity = float(weather.get("humidity") if weather.get("humidity") is not None else 50)
        sun_factor = weather_sunlight_factor()
        forecast_hours = forecast_sunlight_hours(weather)
        rain_factor = 0.86 if float(weather.get("precipitation") or 0) > 0.1 else 1.0
        category_factor = {"tree": 0.72, "herb": 1.12, "flower": 1.0, "potted": 1.0}
        temp_evaporation = clamp(1 + (temperature - 20) * 0.035, 0.55, 1.9)
        humidity_evaporation = clamp(1 + (50 - humidity) * 0.006, 0.65, 1.4)
        solar_evaporation = 0.72 + sun_factor * 0.58
        today = now.date().isoformat()

        for plant in data["plants"]:
            try:
                previous = datetime.fromisoformat(str(plant.get("last_environment_at") or now.isoformat()))
            except ValueError:
                previous = now
            elapsed = clamp((now - previous).total_seconds() / 3600, 0, 168)
            water_loss = min(88.0, elapsed * 1.45 * temp_evaporation * humidity_evaporation * solar_evaporation * rain_factor * category_factor.get(plant.get("category", "potted"), 1.0))
            plant["water"] = round(clamp(float(plant.get("water", 45)) - water_loss, 0, 100), 1)
            required_hours = max(1.0, sunlight_need_for(plant))
            plant["sunlight_need_hours"] = required_hours
            if forecast_hours is not None:
                plant["sunlight_hours"] = forecast_hours
                plant["sun"] = round(clamp(forecast_hours / required_hours * 100, 0, 100), 1)
            plant["last_environment_at"] = now.isoformat()

        if data["plants"] and forecast_hours is not None and "sunshine_seeker" not in data["unlocked_badges"]:
            data["unlocked_badges"].append("sunshine_seeker")

        if data.get("last_quest_date") != today:
            data["last_quest_date"] = today
            data["daily_quests"] = {quest["id"]: False for quest in QUESTS}
        store.save()

    def award_xp(amount: int) -> int:
        awarded = max(0, int(amount))
        data["xp"] = int(data.get("xp", 0)) + awarded
        return awarded

    def unlock_badges() -> list[str]:
        newly_unlocked: list[str] = []

        def add_badge(key: str, condition: bool) -> None:
            if condition and key not in data["unlocked_badges"]:
                data["unlocked_badges"].append(key)
                newly_unlocked.append(BADGE_INFO[key][0])

        add_badge("first_sprout", bool(data.get("plants")))
        add_badge("seven_day_star", int(data.get("streak", 0)) >= 7)
        add_badge("quest_champion", all(data["daily_quests"].get(quest["id"]) for quest in QUESTS))
        add_badge("five_plants_collected", len(data.get("discovered_plants", [])) >= 5)
        add_badge("aloe_master", any(plant.get("species_id") == "aloe_vera" and plant.get("care_path_complete") for plant in data.get("plants", [])))
        add_badge("tomato_master", any(plant.get("species_id") == "tomato" and plant.get("care_path_complete") for plant in data.get("plants", [])))
        add_badge("rose_master", any(plant.get("species_id") == "rose" and plant.get("care_path_complete") for plant in data.get("plants", [])))
        return newly_unlocked

    def record_care_day() -> tuple[bool, str]:
        today = clock_now().date()
        today_text = today.isoformat()
        previous_text = data.get("last_care_date")
        if previous_text == today_text:
            return False, ""
        try:
            previous = datetime.fromisoformat(previous_text).date() if previous_text else None
        except (TypeError, ValueError):
            previous = None
        if previous is None:
            data["streak"] = max(1, int(data.get("streak", 0)))
            message = ""
        else:
            gap = (today - previous).days
            if gap == 1:
                data["streak"] = int(data.get("streak", 0)) + 1
                message = ""
            elif gap == 2 and int(data.get("dew_drops", 0)) > 0:
                data["dew_drops"] = int(data["dew_drops"]) - 1
                data["streak"] = int(data.get("streak", 0)) + 1
                message = "A Dew Drop protected your streak! 💧"
            else:
                data["streak"] = 1
                message = "A fresh new streak starts today. 🌱"
        data["last_care_date"] = today_text
        return True, message

    def mark_quest(quest_id: str) -> tuple[int, str]:
        if data["daily_quests"].get(quest_id):
            return 0, ""
        quest = next((item for item in QUESTS if item["id"] == quest_id), None)
        if not quest:
            return 0, ""
        data["daily_quests"][quest_id] = True
        awarded = award_xp(quest["xp"])
        extra = ""
        if all(data["daily_quests"].get(item["id"]) for item in QUESTS):
            today = clock_now().date().isoformat()
            if data.get("last_chest_date") != today:
                data["last_chest_date"] = today
                data["dew_drops"] = int(data.get("dew_drops", 0)) + 1
                extra = " Mystery Seed Chest opened — you found a Dew Drop! 💧"
        return awarded, extra

    def complete_micro_quest(quest_id: str) -> None:
        quest = next((item for item in QUESTS if item["id"] == quest_id), None)
        if not quest or data["daily_quests"].get(quest_id):
            return
        if not data["plants"]:
            show_snack("Add your first plant before starting care quests.", color="#496A80")
            return
        plant = get_plant()
        action_names = {"garden_visit": "Garden", "soil_check": "Soil check", "leaf_dust": "Leaf check"}
        detail_lines = {
            "garden_visit": f"Visited the yard and checked in with {plant.get('name', 'a plant')}.",
            "soil_check": f"Soil moisture is {float(plant.get('water', 0)):.0f}% for {plant.get('name', 'this plant')}.",
            "leaf_dust": f"Looked over {plant.get('name', 'this plant')}'s leaves for dust.",
        }
        append_care_log(plant, action_names[quest_id], detail_lines[quest_id])
        plant["care_actions"] = int(plant.get("care_actions", 0)) + 1
        plant["last_care_at"] = clock_now().isoformat()
        path_result = advance_plant_path(plant, action_names[quest_id])
        new_day, streak_message = record_care_day()
        quest_award, chest_message = mark_quest(quest_id)
        if new_day:
            award_xp(25)
            streak_message = (streak_message + " " if streak_message else "") + "Daily care streak bonus +25 XP! 🔥"
        unlocked = unlock_badges()
        store.save()
        refresh()
        message = f"{quest['title']} complete! +{quest_award} XP."
        if path_result == "checkpoint_reached":
            message += " The AI Scan checkpoint is ready!"
        if chest_message:
            message += chest_message
        if streak_message:
            message += " " + streak_message
        show_snack("Badge unlocked: " + ", ".join(unlocked) + " 🎉" if unlocked else message)

    def append_care_log(plant: dict[str, Any], action: str, details: str) -> None:
        weather = get_weather()
        entry = {
            "time": clock_now().isoformat(),
            "action": action,
            "details": details,
            "temperature": weather.get("temperature"),
            "condition": weather.get("condition", "Weather unavailable"),
        }
        history = plant.setdefault("care_log", [])
        history.insert(0, entry)
        del history[40:]

    def advance_plant_path(plant: dict[str, Any], action: str) -> str:
        initialize_care_path(plant, data.get("species_database"))
        progress = int(plant["care_path_progress"])
        steps = int(plant["care_path_steps"])
        if action.casefold() == "scan" and progress >= steps:
            stages = growth_stages_for(plant, data.get("species_database"))
            if int(plant["care_path_stage"]) >= len(stages) - 1:
                plant["care_path_complete"] = True
                plant["care_path_last_verified_at"] = clock_now().isoformat()
                return "mastery_unlocked"
            stage = int(plant["care_path_stage"]) + 1
            plant["care_path_stage"] = stage
            plant["care_path_progress"] = 0
            plant["care_path_steps"] = int(stages[stage].get("min_steps", care_path_interval(plant, stage)))
            plant["care_path_complete"] = False
            plant["care_path_last_verified_at"] = clock_now().isoformat()
            return "checkpoint_cleared"
        if action.casefold() == "scan":
            return "scan_not_ready"
        if progress >= steps:
            return "checkpoint_waiting"
        plant["care_path_progress"] = progress + 1
        return "checkpoint_reached" if progress + 1 >= steps else "step_completed"

    def complete_growth_step(plant_id: str, step_index: int) -> None:
        plant = get_plant(plant_id)
        initialize_care_path(plant, data.get("species_database"))
        progress = int(plant["care_path_progress"])
        if step_index != progress or progress >= int(plant["care_path_steps"]):
            show_snack("Finish the highlighted step to keep your path moving.", color="#496A80")
            return
        stages = growth_stages_for(plant, data.get("species_database"))
        stage = stages[int(plant["care_path_stage"])]
        instruction = stage.get("instructions", [])[step_index]
        append_care_log(plant, "Growth step", str(instruction.get("title", "Care step")))
        plant["care_actions"] = int(plant.get("care_actions", 0)) + 1
        plant["last_care_at"] = clock_now().isoformat()
        result = advance_plant_path(plant, "Growth step")
        new_day, streak_message = record_care_day()
        award_xp(10)
        if new_day:
            award_xp(25)
        store.save()
        refresh()
        message = "Step complete! +10 Care Points."
        if result == "checkpoint_reached":
            message += " Your cloud scan checkpoint is ready."
        if streak_message:
            message += " " + streak_message
        show_snack(message)

    def formatted_amount(amount: float, unit: str) -> str:
        value = f"{amount:g}"
        if unit == "glass":
            return f"{value} {'glass' if amount == 1 else 'glasses'}"
        return f"{value} {'bucket' if amount == 1 else 'buckets'}"

    def plant_status(plant: dict[str, Any]) -> tuple[str, str, str]:
        water = float(plant.get("water", 0))
        sun = float(plant.get("sun", 0))
        if water < 25:
            return "Thirsty", "The soil is dry; this plant may need a drink.", RED
        if water > 90:
            return "Too wet", "The soil still looks damp; wait before watering again.", ORANGE
        weather = get_weather()
        if weather.get("temperature") is not None and float(weather["temperature"]) >= 33 and sun >= 60:
            return "Hot weather", "Check the soil on warm, sunny days.", ORANGE
        if sun < 25:
            return "Low sunlight", "Today's forecast shows limited sunlight.", ORANGE
        if water >= 40 and sun >= 40:
            return "Doing well", "Water and sunlight are both in a healthy range.", GREEN
        if sun >= 65:
            return "Sunny", "The forecast brings plenty of sunlight today.", ORANGE
        return "Growing", "Your plant is growing one small step at a time.", GREEN


    def plant_mood(plant: dict[str, Any]) -> tuple[str, str, str]:
        water = float(plant.get("water", 0))
        sun = float(plant.get("sun", 0))
        age = 0
        try:
            last_care = datetime.fromisoformat(str(plant.get("last_care_at") or "")).date()
            age = (clock_now().date() - last_care).days
        except (TypeError, ValueError):
            pass
        if water < 25:
            return "Thirsty", "💧", "A little droopy — one gentle drink will help."
        if sun < 20:
            return "Sleepy", "💤", "Sleepy today — the forecast is low on sunshine."
        if age >= 4:
            return "Sleepy", "💤", "A little sleepy, but ready to perk up with care."
        if water >= 40 and sun >= 40:
            return "Thriving", "✨", "Feeling bright and leafy!"
        if float(get_weather().get("temperature") or 20) >= 33:
            return "Warm", "☀️", "It's hot today; I may get thirsty by evening."
        return "Growing", "🌿", "Growing one little leaf at a time."

    def weather_tip(plant: dict[str, Any]) -> str:
        water, sun = float(plant.get("water", 0)), float(plant.get("sun", 0))
        if water < 25:
            return "My soil is dry — could you give me a drink?"
        if sun < 25:
            return "Could you move me closer to a bright window?"
        if temperature_c() >= 29 and water < 60:
            return "It's warm today; I might get thirsty by evening."
        if get_weather().get("is_live"):
            return "My sunlight is synced with today's local forecast."
        return "I'll use the local forecast as soon as weather is available."

    def water_plan(plant: dict[str, Any]) -> tuple[float, str, float]:
        hydration = float(plant.get("water", 0))
        if hydration >= 95:
            return 0.0, "bucket" if plant.get("category") == "tree" else "glass", 0.0
        category = plant.get("category", "potted")
        heat = clamp(1 + (temperature_c() - 20) * 0.025, 0.65, 1.65)
        category_need = {"tree": 1.28, "flower": 1.08, "herb": 0.88, "potted": 1.0}.get(category, 1.0)
        amount = math.ceil(max(0.5, (100 - hydration) / 45 * category_need * heat) * 2) / 2
        amount = min(3.0 if category == "tree" else 2.5, amount)
        unit = "bucket" if category == "tree" else "glass"
        per_unit = 22.0 if category == "tree" else 23.0
        hydration_gain = min(100 - hydration, amount * per_unit)
        return amount, unit, round(hydration_gain, 1)

    def show_snack(message: str, *, color: str = DEEP_GREEN) -> None:
        page.show_dialog(ft.SnackBar(content=text(message, 14, WHITE, True), bgcolor=color))

    def show_badges() -> None:
        unlocked = set(data.get("unlocked_badges", []))
        rows = []
        for key, (name, description, emoji) in BADGE_INFO.items():
            earned = key in unlocked
            rows.append(ft.Container(
                content=ft.Row([
                    text(emoji if earned else "🔒", 24),
                    ft.Column([
                        text(name, 13, DEEP_GREEN if earned else MUTED, True),
                        text(description if earned else "Keep caring and exploring to unlock this badge.", 11, MUTED),
                    ], spacing=2, expand=True),
                    text("EARNED" if earned else "LOCKED", 9, GREEN if earned else MUTED, True),
                ], spacing=9),
                padding=9,
                border_radius=12,
                bgcolor="#F0F7E9" if earned else "#F4F5F1",
            ))
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text(f"Garden badges · {len(unlocked)} / {len(BADGE_INFO)}", 19, DEEP_GREEN, True),
            content=ft.Column(rows, tight=True, spacing=7, scroll=ft.ScrollMode.AUTO, height=380),
            actions=[app_button("Close", lambda e: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def header() -> ft.Control:
        xp = int(data.get("xp", 0))
        streak_days = max(0, int(data.get("streak", 0) or 0))
        streak_pose = (
            "streak_waving" if streak_days == 0 else
            "streak_sprout" if streak_days <= 2 else
            "streak_thumbs_up" if streak_days < 7 else
            "streak_cheering"
        )
        return ft.Container(
            padding=ft.Padding.only(left=16, right=16, top=8, bottom=8),
            bgcolor=CREAM,
            content=ft.Row([
                ft.Row([
                    ft.Container(
                        width=40, height=40, shape=ft.BoxShape.CIRCLE, bgcolor="#E1F2DF",
                        alignment=ft.Alignment.CENTER, ink=True,
                        border=ft.Border.all(2, WHITE),
                        shadow=ft.BoxShadow(blur_radius=10, color="#2E7D3220", offset=(0, 3)),
                        content=ft.Icon(ft.Icons.PERSON_ROUNDED, color=GREEN, size=22),
                        on_click=lambda e: show_profile(),
                        tooltip="Your Greeny Lab profile",
                    ),
                    ft.Column([
                        text(APP_NAME, 20, DEEP_GREEN, True),
                        text("GROW · DISCOVER · REPEAT", 12, MUTED, True),
                    ], spacing=0),
                ], spacing=10),
                ft.Row([
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.Icons.STAR_ROUNDED, color=AMBER_TEXT, size=16),
                            ft.Column([
                                text(f"{xp} XP", 12, DEEP_GREEN, True),
                                text("CARE POINTS", 12, MUTED, True),
                            ], spacing=0, tight=True),
                        ], spacing=5),
                        bgcolor="#FFF7D9", border=ft.Border.all(1, "#F4E9B9"), border_radius=16,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                    ),
                    ft.Container(
                        content=ft.Row([
                            mascot_sprite(streak_pose, 38, 34),
                            text(f"{streak_days}d", 14, "#8C4D24", True),
                        ], spacing=2, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        bgcolor="#FFF0E2", border=ft.Border.all(1, "#F7E2CD"), border_radius=16,
                        padding=ft.Padding.symmetric(horizontal=7, vertical=4),
                        height=44,
                    ),
                ], spacing=6),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        )

    def screen_heading(eyebrow: str, title: str, subtitle: str) -> ft.Control:
        return ft.Column([
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.Icons.SPA_ROUNDED, color=GREEN, size=14),
                    text(eyebrow.upper(), 9, GREEN, True),
                ], spacing=5),
                bgcolor="#E8F4E5", border_radius=18,
                padding=ft.Padding.symmetric(horizontal=9, vertical=5),
            ),
            text(title, 27, DEEP_GREEN, True),
            text(subtitle, 13, MUTED, max_lines=2),
        ], spacing=5)

    def weather_card() -> ft.Control:
        weather = get_weather()
        location = data.get("weather_location", DEFAULT_LOCATION)
        weather_icon = weather_icon_for_code(weather.get("weather_code"))
        temp = f"{float(weather['temperature']):.0f}\u00b0C" if weather.get("temperature") is not None else "--\u00b0C"
        status = "Live now" if weather.get("is_live") else "Waiting for a connection"
        sunshine = weather.get("sunshine_hours")
        sun_line = f"About {sunshine:g} sunny hours today" if sunshine is not None else "Today's sunshine estimate unavailable"
        last_update = str(weather.get("observed_at") or "")
        if len(last_update) > 16:
            last_update = last_update[11:16]
        details = f"{float(weather['humidity']):.0f}% humidity" if weather.get("humidity") is not None else "Humidity unavailable"
        if last_update:
            details += f" \u00b7 updated {last_update}"
        live_color = GREEN if weather.get("is_live") else "#98A398"
        current_time = location_now().strftime("%H:%M")
        time_label = text(current_time, 11, DEEP_GREEN, True)
        weather_scene_nodes["time_label"] = time_label
        location_button = ft.Container(
            content=ft.Row([
                ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, size=18, color=GREEN),
                ft.Column([
                    ft.Row([
                        text("TODAY OUTSIDE", 9, "#61816B", True),
                        ft.Container(width=6, height=6, border_radius=5, bgcolor=live_color),
                        text(status, 9, live_color, True),
                    ], spacing=5),
                    text(location.get("name", "Your garden"), 17, DEEP_GREEN, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    text(str(weather.get("condition", "Waiting for live weather")), 11, MUTED, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ], spacing=2, expand=True),
            ], spacing=7, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            border_radius=14,
            padding=ft.Padding.symmetric(horizontal=6, vertical=5),
            tooltip="Choose a city or garden location",
            expand=True,
        )
        return ft.Container(
            content=ft.Column([
                ft.Container(
                    content=ft.Row([
                        location_button,
                        ft.Container(
                            width=48, height=48, border_radius=17, bgcolor="#FFFFFFC7",
                            alignment=ft.Alignment.CENTER,
                            shadow=ft.BoxShadow(blur_radius=12, color="#577D3420", offset=(0, 3)),
                            content=ft.Icon(weather_icon, color=AMBER_TEXT if weather_icon == ft.Icons.SUNNY else GREEN, size=26),
                        ),
                        ft.Column([
                            text(temp, 22, DEEP_GREEN, True),
                            ft.Row([ft.Icon(ft.Icons.ACCESS_TIME_ROUNDED, size=12, color=MUTED), time_label], spacing=3),
                        ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END),
                    ], spacing=7, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    on_click=lambda e: change_location_dialog(), ink=True, border_radius=14,
                    tooltip="Choose a city or garden location",
                ),
                ft.Container(height=1, bgcolor="#DCEBE0"),
                ft.Row([
                    ft.Row([
                        ft.Icon(ft.Icons.SUNNY, color=AMBER_TEXT, size=18),
                        ft.Column([
                            text(sun_line.replace("About ", ""), 10, DEEP_GREEN, True),
                            text(details, 9, MUTED, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ], spacing=1),
                    ], spacing=6, expand=True),
                    ft.ProgressRing(width=16, height=16, stroke_width=2, color=GREEN, visible=weather_busy),
                    app_button("Syncing" if weather_busy else "Refresh", lambda e: refresh_weather(), icon=ft.Icons.REFRESH, bgcolor=WHITE, color=DEEP_GREEN, disabled=weather_busy),
                ], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                text("Weather by Open-Meteo" + (f" \u00b7 updated {last_update}" if last_update else ""), 8, "#718A78"),
            ], spacing=9),
            padding=13,
            border_radius=24,
            border=ft.Border.all(1, "#DCEBE0"),
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_LEFT,
                end=ft.Alignment.BOTTOM_RIGHT,
                colors=["#F4FBFF", "#F0F8EC", "#FFFFFF"],
            ),
            shadow=ft.BoxShadow(blur_radius=20, color="#2443662612", offset=(0, 6)),
        )

    def garden_plant_tile(plant: dict[str, Any], tile_width: int = 116, tile_height: int = 152) -> ft.Control:
        mood, _, _ = plant_mood(plant)
        actions = int(plant.get("care_actions", 0))
        stage = "Sprout" if actions < 3 else "Growing" if actions < 10 else "Blooming"
        mood_stage_label = mood if mood.casefold() == stage.casefold() else f"{mood} · {stage}"
        mood_color = RED if mood == "Thirsty" else AMBER_TEXT if mood in {"Sleepy", "Warm"} else GREEN
        mood_icon = {
            "Thirsty": ft.Icons.WATER_DROP_ROUNDED,
            "Sleepy": ft.Icons.BEDTIME_ROUNDED,
            "Warm": ft.Icons.SUNNY,
            "Thriving": ft.Icons.FAVORITE_ROUNDED,
        }.get(mood, ft.Icons.SPA_ROUNDED)
        stage_icon = ft.Icons.LOCAL_FLORIST_ROUNDED if stage == "Blooming" else ft.Icons.SPA_ROUNDED
        sprite_size = max(62, min(96, round(tile_width * 0.78)))
        visual_height = max(76, tile_height - 48)

        def visit(e: Any) -> None:
            open_plant(plant["id"])

        def hover(e: Any) -> None:
            hovering = e.data == "true"
            e.control.scale = 1.055 if hovering else 1.0
            e.control.update()

        plant_motion = ft.Container(
            left=4, right=4, top=2, bottom=0,
            alignment=ft.Alignment.CENTER,
            rotate=-0.035 if mood in ("Sleepy", "Thirsty") else 0,
            animate_rotation=ft.Animation(1500, ft.AnimationCurve.EASE_IN_OUT),
            animate_offset=ft.Animation(1500, ft.AnimationCurve.EASE_IN_OUT),
            content=plant_sprite(plant, sprite_size, sprite_size),
        )
        yard_motion_nodes[plant["id"]] = plant_motion

        return ft.Container(
            data=plant["id"],
            on_click=visit,
            on_hover=hover,
            ink=True,
            width=tile_width,
            height=tile_height,
            animate_scale=ft.Animation(190, ft.AnimationCurve.EASE_OUT),
            tooltip=f"{plant.get('name', 'Plant')} · {mood} · {stage}",
            content=ft.Column([
                ft.Container(
                    height=visual_height,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Stack(controls=[
                        ft.Container(left=14, right=14, bottom=3, height=14, bgcolor="#315C3B40", border_radius=50,
                                     shadow=ft.BoxShadow(blur_radius=10, color="#315C3B30", offset=(0, 3))),
                        *([ft.Container(left=28, right=28, bottom=7, height=14, bgcolor="#D7B780", border_radius=9, shadow=ft.BoxShadow(blur_radius=5, color="#2A654332", offset=(0, 2)))] if "colorful_pots" in data.get("garden_decor", []) else []),
                        plant_motion,
                        ft.Container(right=3, top=3, width=25, height=25, bgcolor="#F7FFFFFF", border_radius=13, alignment=ft.Alignment.CENTER,
                                     content=ft.Icon(mood_icon, size=16, color=mood_color)),
                        ft.Container(left=3, top=3, width=25, height=25, bgcolor="#F7FFFFFF", border_radius=13, alignment=ft.Alignment.CENTER,
                                     content=ft.Icon(stage_icon, size=15, color=GREEN)),
                    ]),
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=6, vertical=3),
                    border_radius=12,
                    bgcolor="#F7FFFFFF",
                    border=ft.Border.all(1, "#FFFFFFCC"),
                    content=ft.Column([
                        ft.Row([
                            *([ft.Icon(ft.Icons.TAG_ROUNDED, size=12, color=GREEN)] if "leaf_tags" in data.get("garden_decor", []) else []),
                            text(plant.get("name", plant.get("species", "Plant")), 12, DEEP_GREEN, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, text_align=ft.TextAlign.CENTER),
                        ], spacing=2, alignment=ft.MainAxisAlignment.CENTER, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        text(mood_stage_label, 12, mood_color, True, max_lines=2, text_align=ft.TextAlign.CENTER),
                    ], tight=True, spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                ),
            ], tight=True, spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        )

    def reminder_date(value: Any, fallback: Any = None) -> datetime.date:
        for candidate in (value, fallback):
            try:
                if candidate:
                    return datetime.fromisoformat(str(candidate)[:10]).date()
            except (TypeError, ValueError):
                continue
        return clock_now().date()

    def recommended_reminders(plant: dict[str, Any]) -> list[dict[str, Any]]:
        stages = growth_stages_for(plant, data.get("species_database"))
        initialize_care_path(plant, data.get("species_database"))
        stage_data = stages[int(plant["care_path_stage"])]
        rules = stage_data.get("care_rules", [])
        care_log = plant.get("care_log", []) if isinstance(plant.get("care_log"), list) else []
        saved_states = plant.setdefault("auto_reminder_state", {})
        enabled_states = plant.setdefault("auto_reminder_enabled", {})
        result: list[dict[str, Any]] = []
        current_date = clock_now().date()
        for rule in rules:
            rule_id = str(rule.get("id", "care"))
            if rule_id == "watering":
                interval = int(rule.get("warm_days", 14) if 3 <= current_date.month <= 10 else rule.get("cool_days", rule.get("days", 30)))
            else:
                interval = max(1, int(rule.get("days", 14)))
            keywords = {
                "watering": ("water",),
                "rotation": ("rotat", "turn the pot"),
                "leaf_care": ("dust", "leaf", "clean"),
            }.get(rule_id, (rule_id,))
            latest = None
            for entry in care_log:
                if not isinstance(entry, dict):
                    continue
                haystack = f"{entry.get('action', '')} {entry.get('details', '')}".casefold()
                if any(word in haystack for word in keywords):
                    latest = entry.get("time")
                    break
            saved_state = saved_states.get(rule_id)
            saved_done = saved_state.get("last_done") if isinstance(saved_state, dict) else saved_state
            saved_next = saved_state.get("next_due_date") if isinstance(saved_state, dict) else None
            anchor = saved_done or latest or plant.get("planted_at") or plant.get("last_care_at")
            due_date = reminder_date(saved_next) if saved_next else reminder_date(anchor) + timedelta(days=interval)
            result.append({
                "id": f"auto:{plant['id']}:{rule_id}", "title": str(rule.get("title", "Plant care")),
                "time": "09:00", "repeat": f"every{interval}", "plant_id": str(plant["id"]),
                "target": "selected", "enabled": bool(enabled_states.get(rule_id, True)), "auto": True, "rule_id": rule_id,
                "instruction": str(rule.get("instruction", "Check your plant gently.")),
                "due_date": due_date.isoformat(), "next_due_date": due_date.isoformat(),
                "due": current_date >= due_date,
            })
        step_count = int(plant.get("care_path_steps", 0))
        progress = int(plant.get("care_path_progress", 0))
        if not plant.get("care_path_complete") and step_count > 0 and progress >= step_count - 1:
            checkpoint = stage_data.get("scan_checkpoint", {})
            result.insert(0, {
                "id": f"auto:{plant['id']}:scan_checkpoint", "title": str(checkpoint.get("title", "AI Scan checkpoint")),
                "time": "Now", "repeat": "checkpoint", "plant_id": str(plant["id"]),
                "target": "selected", "enabled": bool(enabled_states.get("scan_checkpoint", True)), "auto": True, "kind": "scan_checkpoint", "rule_id": "scan_checkpoint",
                "instruction": str(checkpoint.get("criteria", "Scan the plant for healthy new growth.")),
                "due_date": current_date.isoformat(), "next_due_date": current_date.isoformat(), "due": progress >= step_count,
            })
        return result

    def custom_reminder_is_due(reminder: dict[str, Any]) -> bool:
        now = clock_now()
        if not reminder.get("enabled", True):
            return False
        try:
            hour, minute = (int(part) for part in str(reminder.get("time", "09:00")).split(":"))
            time_reached = now.time() >= now.replace(hour=hour, minute=minute, second=0, microsecond=0).time()
        except (TypeError, ValueError):
            time_reached = True
        if not time_reached:
            return False
        today = now.date()
        repeat = str(reminder.get("repeat", "daily"))
        if reminder.get("last_done") == today.isoformat():
            return False
        if repeat == "once":
            return reminder_date(reminder.get("due_date"), reminder.get("created")) <= today
        if repeat == "daily":
            return reminder_date(reminder.get("due_date"), reminder.get("created")) <= today
        if repeat == "weekends" and today.weekday() < 5:
            return False
        if repeat == "weekends":
            return reminder_date(reminder.get("due_date"), reminder.get("created")) <= today
        interval = {"every2": 2, "every14": 14, "every30": 30}.get(repeat)
        if interval is None:
            return False
        if reminder.get("last_done"):
            return today >= reminder_date(reminder.get("last_done")) + timedelta(days=interval)
        return today >= reminder_date(reminder.get("due_date"), reminder.get("created"))

    def reminders_for_filter(filter_id: str | None = None) -> list[dict[str, Any]]:
        target_id = filter_id or reminder_filter_id
        custom: list[dict[str, Any]] = []
        for reminder in data.get("reminders", []):
            linked = reminder.get("plant_id")
            target = str(reminder.get("target", "selected"))
            if target_id != "all" and linked and str(linked) != target_id:
                continue
            if target_id != "all" and not linked and target != "all" and target_id != str(data.get("selected_plant_id")):
                continue
            custom.append(reminder)
        auto = []
        plants = data.get("plants", []) if target_id == "all" else ([get_plant(target_id)] if data.get("plants") else [])
        for plant in plants:
            auto.extend(recommended_reminders(plant))
        return [*custom, *auto]

    def due_reminders(filter_id: str | None = None) -> list[dict[str, Any]]:
        due = []
        for reminder in reminders_for_filter(filter_id or reminder_filter_id):
            if reminder.get("auto"):
                if reminder.get("enabled", True) and reminder.get("due"):
                    due.append(reminder)
            elif custom_reminder_is_due(reminder):
                due.append(reminder)
        return due

    def due_banner(reminder: dict[str, Any]) -> ft.Control:
        is_scan = reminder.get("kind") == "scan_checkpoint"
        card = panel(ft.Row([
            ft.Column([
                text("☁️  AI Scan ready" if is_scan else "🔔  Due now", 15, DEEP_GREEN, True),
                text(f"{reminder['time']} · {reminder['title']}", 12, MUTED),
            ], spacing=3, expand=True),
            app_button("Open AI Scan" if is_scan else "Done · +10 XP", lambda e, rid=reminder["id"]: complete_reminder(rid), bgcolor=GREEN if is_scan else "#E9F3E3", color=WHITE if is_scan else GREEN),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER), bgcolor="#F0F7E9", padding=12)
        return card

    def sway_flower(e: Any) -> None:
        e.control.rotate = 0.13 if e.data == "true" else -0.08
        e.control.update()

    def home_screen() -> ft.Control:
        sync_environment()
        yard_motion_nodes.clear()
        weather_scene_nodes.clear()
        controls: list[ft.Control] = [
            weather_card(),
            screen_heading("A Little Patch of Green", "My Garden", "Tap a plant to open its profile."),
        ]
        garden_due = due_reminders(str(data.get("selected_plant_id", "")))
        if garden_due:
            # Keep the yard visible on launch; full reminder management lives on its own tab.
            priority_due = next((item for item in garden_due if item.get("kind") == "scan_checkpoint"), garden_due[0])
            controls.append(due_banner(priority_due))
        scene_width = max(144.0, min(float(page.width or 430) - 32, 1084.0))
        columns = max(1, min(len(data["plants"]) or 1, int(scene_width // (80 if scene_width < 480 else 144))))
        cell_width = scene_width / columns
        tile_width = min(90, max(72, round(cell_width - 6))) if scene_width < 480 else min(140, max(112, round(cell_width - 10)))
        tile_height = 122 if scene_width < 480 else min(170, max(152, round(tile_width * 1.08 + 20)))
        plants = [garden_plant_tile(plant, tile_width, tile_height) for plant in data["plants"]]
        plant_rows = max(1, math.ceil(len(plants) / columns))
        row_gap = tile_height + 8
        first_plant_top = 82 if scene_width < 480 else 128
        yard_height = max(310, first_plant_top + (plant_rows - 1) * row_gap + tile_height + 24)
        vertical_offsets = (-3, 2, 0, -2, 3, -1, 0)
        positioned_plants: list[ft.Control] = []
        for index, tile in enumerate(plants):
            row, column = divmod(index, columns)
            row_count = min(columns, len(plants) - row * columns)
            row_start = (scene_width - row_count * cell_width) / 2
            horizontal_offset = cell_width * (0.025 if (row + column) % 2 else -0.025)
            center_x = row_start + cell_width * (column + 0.5) + horizontal_offset
            left = clamp(center_x - tile_width / 2, 8, scene_width - tile_width - 8)
            top = first_plant_top + row * row_gap + vertical_offsets[index % len(vertical_offsets)]
            positioned_plants.append(ft.Container(left=left, top=top, content=tile))
        if positioned_plants:
            yard_height = max(yard_height, max(float(item.top or 0) + tile_height + 24 for item in positioned_plants))
        weather = get_weather()
        forecast_label = str(weather.get("condition") or "Forecast garden")
        current_code = weather.get("weather_code")
        try:
            current_code = int(current_code) if current_code is not None else None
        except (TypeError, ValueError):
            current_code = None
        weather_icon = weather_icon_for_code(current_code)
        decor = set(data.get("garden_decor", []))
        phase, condition = garden_scene_state()
        scene_night = phase == "night"
        rainy = condition in {"rain", "thunderstorm"}
        snowing = condition == "snow"
        cloudy = condition in {"cloudy", "rain", "thunderstorm", "snow"}
        current_temp = float(weather.get("temperature") if weather.get("temperature") is not None else 20)
        warm_sun = not scene_night and condition == "clear"
        sky_colors, grass_colors, hill_colors, ground_color, scene_text_color = scene_palette(phase, condition)
        sky_top, sky_bottom = sky_colors

        sun_progress = daylight_progress()
        sun_left = 18 + sun_progress * max(24, scene_width - 86)
        sun_top = 16 + 42 * abs(2 * sun_progress - 1)
        grass_node = ft.Container(
            left=0, top=0, right=0, bottom=0,
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=grass_colors),
            border_radius=24,
        )
        sky_node = ft.Container(
            left=0, top=0, right=0, height=164,
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=[sky_top, sky_bottom]),
        )
        hill_nodes = [
            ft.Container(left=-34, top=86, width=390, height=126, bgcolor=hill_colors[0], border_radius=150),
            ft.Container(right=-44, top=103, width=365, height=118, bgcolor=hill_colors[1], border_radius=150),
            ft.Container(left=128, top=126, width=370, height=106, bgcolor=hill_colors[2], border_radius=150),
        ]
        ground_node = ft.Container(left=0, top=151, right=0, bottom=0, bgcolor=ground_color)
        sun_glow = ft.Container(
            left=sun_left - 78, top=sun_top - 78, width=204, height=204, border_radius=110,
            gradient=ft.RadialGradient(colors=["#48FFD54F", "#00FFD54F"]),
            opacity=0.27 if warm_sun else 0,
            animate_opacity=ft.Animation(900, ft.AnimationCurve.EASE_IN_OUT),
            animate_position=ft.Animation(1200, ft.AnimationCurve.EASE_IN_OUT),
        )
        night_overlay = ft.Container(
            left=0, top=0, right=0, bottom=0,
            bgcolor="#182344", opacity=0.20 if scene_night else 0,
            animate_opacity=ft.Animation(1000, ft.AnimationCurve.EASE_IN_OUT),
        )
        cool_tint = ft.Container(
            left=0, top=0, right=0, bottom=0,
            bgcolor="#6396B7", opacity=0.13 if rainy else 0.07 if cloudy else 0,
            animate_opacity=ft.Animation(900, ft.AnimationCurve.EASE_IN_OUT),
        )
        sun_disc = ft.Container(left=sun_left, top=sun_top, width=48, height=48, bgcolor="#FFE78E", border_radius=30,
                                opacity=0 if scene_night else 1,
                                shadow=ft.BoxShadow(blur_radius=24, color="#FFF0B966", offset=(0, 0)),
                                animate_opacity=ft.Animation(850, ft.AnimationCurve.EASE_IN_OUT),
                                animate_position=ft.Animation(1200, ft.AnimationCurve.EASE_IN_OUT))
        moon = ft.Container(left=19, top=13, opacity=1 if scene_night else 0,
                            animate_opacity=ft.Animation(850, ft.AnimationCurve.EASE_IN_OUT),
                            content=ft.Icon(ft.Icons.NIGHTLIGHT_ROUNDED, size=36, color="#FFF5CA"))
        night_stars = [
            ft.Container(left=x, top=y, opacity=0.88 if scene_night else 0,
                         animate_opacity=ft.Animation(700, ft.AnimationCurve.EASE_IN_OUT),
                         content=ft.Icon(ft.Icons.STAR_ROUNDED, size=10 if index % 2 == 0 else 14, color="#FFF4BB"))
            for index, (x, y) in enumerate(((100, 20), (165, 54), (242, 18), (300, 73), (55, 88), (210, 95)))
        ]
        fireflies = [
            ft.Container(left=x, top=y, width=7, height=7, border_radius=5, bgcolor="#FFF0A0",
                         opacity=0.62 if scene_night else 0,
                         shadow=ft.BoxShadow(blur_radius=12, color="#FFFFC766", offset=(0, 0)),
                         animate_opacity=ft.Animation(700, ft.AnimationCurve.EASE_IN_OUT))
            for x, y in ((35, 225), (325, 245), (82, 335), (280, 390))
        ]
        cloud_a = ft.Container(left=82, top=20, opacity=0.72 if cloudy and not scene_night else 0.16 if not scene_night else 0,
                               content=ft.Icon(ft.Icons.CLOUD_ROUNDED, size=42, color="#EAF9F8"),
                               animate_offset=ft.Animation(1800, ft.AnimationCurve.EASE_IN_OUT),
                               animate_opacity=ft.Animation(800, ft.AnimationCurve.EASE_IN_OUT))
        cloud_b = ft.Container(right=82, top=38, opacity=0.56 if cloudy and not scene_night else 0.12 if not scene_night else 0,
                               content=ft.Icon(ft.Icons.CLOUD_ROUNDED, size=31, color="#F4FCF7"),
                               animate_offset=ft.Animation(2100, ft.AnimationCurve.EASE_IN_OUT),
                               animate_opacity=ft.Animation(800, ft.AnimationCurve.EASE_IN_OUT))
        rain_rng = random.Random()
        rain_top = 70.0
        rain_bottom = max(rain_top + 120, yard_height - 36.0)
        rain_particles: list[dict[str, Any]] = []
        for _ in range(max(16, min(26, int(scene_width / 17)))):
            depth = rain_rng.uniform(0.0, 1.0)
            streak_height = 12 + depth * 11
            x = rain_rng.uniform(0, max(1, scene_width))
            y = rain_rng.uniform(rain_top, rain_bottom)
            drop = ft.Container(
                left=x, top=y, width=1.4 + depth * 1.25, height=streak_height,
                bgcolor="#BDEAFF" if depth > 0.48 else "#91CBEA",
                border_radius=4, opacity=0,
                rotate=-0.20,
                animate_position=ft.Animation(145, ft.AnimationCurve.EASE_OUT),
                animate_rotation=ft.Animation(160, ft.AnimationCurve.EASE_OUT),
                animate_opacity=ft.Animation(300, ft.AnimationCurve.EASE_IN_OUT),
            )
            rain_particles.append({
                "node": drop, "x": x, "y": y, "depth": depth,
                "speed": 185 + depth * 150, "height": streak_height,
            })
        rain_drops = [particle["node"] for particle in rain_particles]
        snowflakes = [
            ft.Container(left=14 + index * max(18, (scene_width - 34) / 9), top=75 + (index * 61) % max(70, yard_height - 95),
                         opacity=0, animate_opacity=ft.Animation(350, ft.AnimationCurve.EASE_IN_OUT),
                         content=ft.Icon(ft.Icons.AC_UNIT_ROUNDED, size=12 + index % 3 * 2, color="#F7FFFF"))
            for index in range(9)
        ]
        rain_ripples = [
            ft.Container(left=22 + index * max(24, (scene_width - 66) / 4), top=yard_height - 64 - (index % 2) * 16,
                         width=26, height=7, border=ft.Border.all(1, "#8CC3CE"), border_radius=12,
                         opacity=0, animate_opacity=ft.Animation(350, ft.AnimationCurve.EASE_IN_OUT),
                         animate_scale=ft.Animation(450, ft.AnimationCurve.EASE_IN_OUT))
            for index in range(5)
        ]
        lightning_flash = ft.Container(left=0, top=0, right=0, bottom=0, bgcolor="#F1F6FF", opacity=0,
                                       animate_opacity=ft.Animation(130, ft.AnimationCurve.EASE_OUT))
        scene_label = ft.Container(
            padding=ft.Padding.symmetric(horizontal=9, vertical=6),
            bgcolor="#F7FFFFFF",
            border=ft.Border.all(1, "#FFFFFFD9"),
            border_radius=14,
            content=ft.Column([
                text("TODAY IN YOUR GARDEN", 12, DEEP_GREEN, True),
                ft.Row([
                    ft.Icon(weather_icon, size=16, color=GREEN),
                    text(f"{forecast_label} · {current_temp:.0f}\u00b0C", 12, INK, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ], spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ], spacing=2, tight=True),
        )
        weather_scene_nodes.update({
            "phase": phase, "condition": condition, "scene_width": scene_width, "scene_height": yard_height,
            "sky": sky_node, "grass": grass_node, "ground": ground_node, "hills": hill_nodes,
            "sun": sun_glow, "sun_disc": sun_disc, "cool": cool_tint, "night": night_overlay,
            "moon": moon, "stars": night_stars, "fireflies": fireflies,
            "clouds": [cloud_a, cloud_b], "rain_particles": rain_particles,
            "rain_top": rain_top, "rain_bottom": rain_bottom, "snow": snowflakes,
            "ripples": rain_ripples, "lightning": lightning_flash, "scene_label": scene_label,
        })
        yard_extras: list[ft.Control] = []
        if "butterflies" in decor:
            yard_extras.extend([
                ft.Container(left=18, top=91, content=ft.Icon(ft.Icons.FLUTTER_DASH, size=18, color="#7B5CC4"), animate_offset=ft.Animation(1300, ft.AnimationCurve.EASE_IN_OUT), offset=(0.05, -0.06)),
                ft.Container(right=32, top=103, content=ft.Icon(ft.Icons.FLUTTER_DASH, size=16, color="#D76C9B"), animate_offset=ft.Animation(1500, ft.AnimationCurve.EASE_IN_OUT), offset=(-0.04, 0.03)),
            ])
        if "lanterns" in decor:
            yard_extras.extend([
                ft.Container(left=9, bottom=8, content=ft.Icon(ft.Icons.LIGHTBULB_OUTLINE_ROUNDED, size=19, color=AMBER_TEXT)),
                ft.Container(right=12, bottom=8, content=ft.Icon(ft.Icons.LIGHTBULB_OUTLINE_ROUNDED, size=19, color=AMBER_TEXT)),
            ])
        preview_toggle = None
        if DEMO_MODE:
            preview_toggle = ft.Dropdown(
                value=garden_preview_mode,
                options=[
                    ft.DropdownOption(key="auto", text="Auto"),
                    ft.DropdownOption(key="dawn", text="Dawn"),
                    ft.DropdownOption(key="day", text="Day"),
                    ft.DropdownOption(key="golden", text="Golden hour"),
                    ft.DropdownOption(key="night", text="Night"),
                    ft.DropdownOption(key="rain", text="Rain"),
                    ft.DropdownOption(key="snow", text="Snow"),
                    ft.DropdownOption(key="thunder", text="Thunder"),
                    ft.DropdownOption(key="cloudy", text="Cloudy"),
                    ft.DropdownOption(key="clear", text="Sunny"),
                ],
                on_select=change_garden_preview,
                width=100,
                height=36,
                dense=True,
                text_size=12,
                filled=True,
                fill_color="#F7FFFFFF",
                border=ft.OutlineInputBorder(side=ft.BorderSide(color="#FFFFFFD9")),
                menu_height=310,
                menu_width=140,
                content_padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                tooltip="Preview Weather / Time",
            )
        yard = ft.Container(
            height=yard_height,
            border_radius=24,
            border=ft.Border.all(1, "#DDEBD5"),
            shadow=ft.BoxShadow(blur_radius=24, color="#25523124", offset=(0, 9)),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Stack(expand=True, controls=[
                grass_node,
                sky_node,
                *hill_nodes,
                ground_node,
                sun_glow,
                sun_disc,
                cloud_a,
                cloud_b,
                *([
                    ft.Container(left=8, top=258, content=ft.Icon(ft.Icons.LOCAL_FLORIST, size=19, color="#FFF8D8"), rotate=-0.1, animate_rotation=ft.Animation(420, ft.AnimationCurve.EASE_IN_OUT), on_hover=sway_flower),
                    ft.Container(right=12, top=291, content=ft.Icon(ft.Icons.LOCAL_FLORIST, size=16, color="#F6A7A8"), rotate=0.08, animate_rotation=ft.Animation(420, ft.AnimationCurve.EASE_IN_OUT), on_hover=sway_flower),
                    ft.Container(left=34, bottom=72, content=ft.Icon(ft.Icons.GRASS, size=18, color="#4F9A48")),
                    ft.Container(right=44, bottom=82, content=ft.Icon(ft.Icons.GRASS, size=16, color="#519A48")),
                ] if not plants else []),
                cool_tint,
                night_overlay,
                moon,
                *night_stars,
                *fireflies,
                *rain_drops,
                *snowflakes,
                *rain_ripples,
                lightning_flash,
                *yard_extras,
                *([ft.Container(right=8, top=12, width=102, height=36, bgcolor="#F5FFFFFF", border=ft.Border.all(1, "#FFFFFFB8"), border_radius=14, padding=ft.Padding.symmetric(horizontal=2, vertical=1), content=preview_toggle)] if preview_toggle is not None else []),
                *([
                    ft.Container(
                        left=0, right=0, top=76,
                        alignment=ft.Alignment.TOP_CENTER,
                        content=ft.Column([
                            ft.Container(
                                content=mascot_sprite("waving", 70, 78),
                                alignment=ft.Alignment.CENTER,
                            ),
                            ft.Container(
                                width=64,
                                height=64,
                                border_radius=24,
                                bgcolor="#F8FFFFFF",
                                border=ft.Border.all(2, "#B8D9B5"),
                                shadow=ft.BoxShadow(blur_radius=12, color="#2E7D3220", offset=(0, 4)),
                                alignment=ft.Alignment.CENTER,
                                content=ft.Icon(ft.Icons.ADD_ROUNDED, color=GREEN, size=36),
                            ),
                            text("Add a plant", 14, DEEP_GREEN, True),
                        ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                        ink=True,
                        on_click=lambda e: navigate_to(2),
                        tooltip="Open AI Scan to add a plant",
                    )
                ] if not plants else []),
                *positioned_plants,
                ft.Container(left=12, top=12, width=min(220, max(170, scene_width - 126)), content=scene_label),
            ]),
        )
        time_controls: list[ft.Control] = [text(f"{clock_now().strftime('%A, %b %d · %H:%M')}", 12, MUTED)]
        if DEMO_MODE:
            time_controls.append(app_button("Fast-forward +6 hours", lambda e: fast_forward(), bgcolor="#F1F4ED", color=DEEP_GREEN))
        controls.append(ft.Column([
            ft.Row([text("Your garden", 18, DEEP_GREEN, True), app_button("Add plant", lambda e: navigate_to(2), icon=ft.Icons.ADD_CIRCLE_OUTLINE, bgcolor="#FFF0DA", color=AMBER_TEXT)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            yard,
            ft.Row([
                text(f"{len(data['plants'])} plants", 12, GREEN, True),
                text(f"Dew Drops: {data.get('dew_drops', 0)}", 12, BLUE, True),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Row([
                mascot_sprite("waving" if not data["plants"] else "worried" if min(float(data["plants"][0].get("water", 100)), float(data["plants"][0].get("sun", 100))) < 30 else "thinking", 52, 56),
                text(weather_tip(get_plant()) if data["plants"] else "Choose your first plant to start a growing journey.", 16, MUTED, expand=True),
            ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Row(time_controls, alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ], spacing=8))
        return ft.Column(controls, spacing=13, scroll=ft.ScrollMode.AUTO, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def care_log_panel(plant: dict[str, Any]) -> ft.Control:
        entries = plant.get("care_log", [])[:6]
        controls: list[ft.Control] = [text("Recent care notes", 16, DEEP_GREEN, True)]
        if not entries:
            controls.append(text("Your care history will appear here after your first watering or plant scan.", 12, MUTED))
        for entry in entries:
            try:
                when = datetime.fromisoformat(entry.get("time", "")).strftime("%b %d · %H:%M")
            except (ValueError, TypeError):
                when = "Earlier"
            temperature = entry.get("temperature")
            weather_note = f" · {float(temperature):.0f}°C" if temperature is not None else ""
            controls.append(ft.Row([
                text({"Water": "💧", "Sunlight": "☀️", "Scan": "🔍", "Reminder": "🔔", "Garden": "🌱", "Soil check": "🪴", "Leaf check": "🍃", "Plant quiz": "❓", "Journal": "🌿", "Growth note": "🌿"}.get(entry.get("action"), "🌿"), 16),
                ft.Column([
                    text(f"{'Growth note' if entry.get('action') == 'Journal' else entry.get('action', 'Care')} · {when}", 12, DEEP_GREEN, True),
                    text(f"{entry.get('details', '')}{weather_note}", 11, MUTED, max_lines=2),
                ], spacing=2, expand=True),
            ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        return panel(ft.Column(controls, spacing=8), bgcolor=WHITE, padding=13)

    def journal_panel(plant: dict[str, Any]) -> ft.Control:
        entries = plant.get("journal", [])[:4]
        controls: list[ft.Control] = [text("Growth snapshots", 16, DEEP_GREEN, True)]
        if not entries:
            controls.append(text("Save a note or photo here to compare how your plant grows over time.", 12, MUTED))
        for entry in entries:
            try:
                when = datetime.fromisoformat(entry.get("time", "")).strftime("%b %d · %H:%M")
            except (ValueError, TypeError):
                when = "Earlier"
            row: list[ft.Control] = []
            encoded = entry.get("photo_data")
            if encoded:
                mime = entry.get("photo_mime", "image/jpeg")
                row.append(ft.Image(src=f"data:{mime};base64,{encoded}", width=66, height=66, fit=ft.BoxFit.COVER, border_radius=12, error_content=ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED_OUTLINED, color=MUTED)))
            row.append(ft.Column([
                text(when, 10, GREEN, True),
                text(entry.get("note", "Growth snapshot"), 12, INK, max_lines=3),
            ], spacing=3, expand=True))
            controls.append(ft.Row(row, spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        return panel(ft.Column(controls, spacing=8), bgcolor="#FAF8EE", padding=13)

    def journal_dialog(plant_id: str) -> None:
        nonlocal journal_target_id, journal_pending_photo
        plant = get_plant(plant_id)
        journal_target_id = plant_id
        journal_pending_photo = None
        note_field = ft.TextField(label="A little growth note", hint_text="What changed since your last visit?", multiline=True, min_lines=2, max_lines=4, max_length=180)
        photo_button = app_button("Add a photo", lambda e: None, icon=ft.Icons.ADD_PHOTO_ALTERNATE, bgcolor="#EAF3E4", color=DEEP_GREEN)
        photo_button.action = ft.PickFiles(file_picker, allow_multiple=False, with_data=True, file_type=ft.FilePickerFileType.IMAGE)

        def save_entry(e: Any) -> None:
            nonlocal journal_target_id, journal_pending_photo
            note = (note_field.value or "").strip() or "A growth snapshot"
            entry: dict[str, Any] = {"time": clock_now().isoformat(), "note": note}
            if journal_pending_photo:
                filename, photo_bytes = journal_pending_photo
                if len(photo_bytes) > 2_500_000:
                    note_field.error_text = "That photo is very large. Pick one under 2.5 MB."
                    page.update()
                    return
                suffix = Path(filename).suffix.lower()
                mime = "image/png" if suffix == ".png" else "image/webp" if suffix == ".webp" else "image/jpeg"
                entry["photo_name"] = Path(filename).name
                entry["photo_mime"] = mime
                entry["photo_data"] = base64.b64encode(photo_bytes).decode("ascii")
            plant.setdefault("journal", []).insert(0, entry)
            del plant["journal"][30:]
            append_care_log(plant, "Growth note", note)
            plant["care_actions"] = int(plant.get("care_actions", 0)) + 1
            plant["last_care_at"] = clock_now().isoformat()
            path_result = advance_plant_path(plant, "Growth note")
            new_day, streak_message = record_care_day()
            if path_result == "checkpoint_reached":
                streak_message = (streak_message + " " if streak_message else "") + "AI Scan checkpoint ready."
            award_xp(5 + (25 if new_day else 0))
            unlock_badges()
            store.save()
            journal_target_id = None
            journal_pending_photo = None
            page.pop_dialog()
            refresh()
            show_snack("Growth note saved! +5 Care Points. " + ("Daily streak bonus +25 XP! 🔥" if new_day else streak_message))

        def cancel_entry(e: Any) -> None:
            nonlocal journal_target_id, journal_pending_photo
            journal_target_id = None
            journal_pending_photo = None
            page.pop_dialog()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text(f"Growth note · {plant.get('name', 'Plant')}", 20, DEEP_GREEN, True),
            content=ft.Column([note_field, photo_button, text("Photos are stored in this garden save on your device.", 10, MUTED)], tight=True, spacing=9),
            actions=[app_button("Save entry", save_entry), app_button("Cancel", cancel_entry, bgcolor="#E9EFE6", color=DEEP_GREEN)],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def select_path_plant(plant_id: str) -> None:
        if not any(plant.get("id") == plant_id for plant in data["plants"]):
            return
        if data.get("selected_plant_id") != plant_id:
            data["selected_plant_id"] = plant_id
            store.save()
            refresh()

    def plant_quiz_card(plant: dict[str, Any]) -> ft.Control:
        today = clock_now().date().isoformat()
        answered = plant.get("quiz_date") == today and bool(plant.get("quiz_answered"))
        species_id = str(plant.get("species_id") or species_identifier(str(plant.get("species", ""))))
        profile = data.get("species_database", {}).get(species_id, {})
        questions = profile.get("quiz_questions", []) if isinstance(profile, dict) else []
        if not questions:
            questions = BOTANICAL_DATABASE["aloe_vera"]["quiz_questions"]
        question_index = clock_now().date().toordinal() % len(questions)
        question = questions[question_index]

        def answer(option_index: int) -> None:
            if plant.get("quiz_date") == today and plant.get("quiz_answered"):
                return
            correct_index = int(question.get("correct_index", 0))
            is_correct = option_index == correct_index
            explanation = str(question.get("explanation", "Every plant has its own care clues."))
            correct_answer = str(question.get("options", ["The first choice"])[correct_index])
            plant["quiz_date"] = today
            plant["quiz_answered"] = True
            plant["quiz_feedback"] = ("Correct! " if is_correct else f"The answer was: {correct_answer}. ") + explanation
            append_care_log(plant, "Plant quiz", f"Answered today's {plant.get('species', 'plant')} quiz: {'correct' if is_correct else 'learned'}")
            if is_correct:
                new_day, streak_message = record_care_day()
                award_xp(10 + (25 if new_day else 0))
                plant["last_care_at"] = clock_now().isoformat()
                if streak_message:
                    show_snack("Correct! +10 XP. " + streak_message)
                else:
                    show_snack("Correct! +10 Care Points! 🌟")
            else:
                show_snack("Good try! Here's a plant clue to remember. 🌿", color="#496A80")
            store.save()
            refresh()

        content: list[ft.Control] = [
            text(f"Tiny {plant.get('species', 'plant')} quiz · 1 question", 14, DEEP_GREEN, True),
            text(str(question.get("question", "Which care clue is useful for this plant?")), 12, INK),
        ]
        if answered:
            content.append(text(str(plant.get("quiz_feedback", "Today's quiz is complete. Come back tomorrow for another little challenge!")), 11, GREEN, True, max_lines=5))
        else:
            options = question.get("options", [])
            for index, option in enumerate(options):
                content.append(app_button(str(option), lambda e, answer_index=index: answer(answer_index), bgcolor="#E8F1E3" if index == 0 else "#F5F7F2", color=DEEP_GREEN if index == 0 else INK, expand=True))
        return panel(ft.Column(content, spacing=7), bgcolor="#FFF8E8", padding=12)

    def botanical_care_guide(plant: dict[str, Any]) -> ft.Control:
        species_id = str(plant.get("species_id") or species_identifier(str(plant.get("species", ""))))
        profile = data.get("species_database", {}).get(species_id, {})
        if not isinstance(profile, dict) or not profile.get("scientific_name"):
            return panel(ft.Column([
                text("Botanical Care Guide", 15, DEEP_GREEN, True),
                text("This plant is not one of the three detailed Greeny Lab guides yet. Ask an adult to check a trusted plant-care source.", 11, MUTED),
            ], spacing=5), bgcolor=WHITE, padding=12)

        def info_row(label: str, key: str) -> ft.Control:
            return ft.Row([
                text(label, 10, GREEN, True, width=84),
                text(str(profile.get(key, "Ask an adult to check this plant's needs.")), 11, INK, expand=True, max_lines=5),
            ], spacing=7, vertical_alignment=ft.CrossAxisAlignment.START)

        symptoms = profile.get("symptom_guide", [])
        symptom_controls: list[ft.Control] = []
        for item in symptoms:
            symptom_controls.append(ft.Container(
                content=ft.Column([
                    text("🔎 " + str(item.get("clue", "Leaf clue")), 11, DEEP_GREEN, True),
                    text("Possible cause: " + str(item.get("cause", "Several things can cause this clue.")), 10, INK),
                    text("Safe next step: " + str(item.get("action", "Ask an adult to take a closer look.")), 10, MUTED),
                ], spacing=2),
                padding=ft.Padding.symmetric(horizontal=8, vertical=6),
                bgcolor="#F7FAF5", border_radius=12,
            ))
        facts = profile.get("fun_facts", [])
        fact = str(facts[clock_now().date().toordinal() % len(facts)]) if facts else "Plants have fascinating ways to grow."
        daily_care = ft.Column([
            info_row("Sunlight", "sunlight"), info_row("Water", "watering"), info_row("Soil & pot", "soil_and_pot"),
            info_row("Temperature", "temperature"), info_row("Humidity", "humidity"), info_row("Fertilizer", "fertilizer"),
            info_row("Pruning", "pruning_and_support"),
        ], spacing=7)
        symptom_guide = ft.Column(symptom_controls, spacing=5) if symptom_controls else text("No symptom clues have been added yet.", 11, MUTED)
        safety_and_fact = ft.Column([
            text("Safety note", 11, DEEP_GREEN, True), text(str(profile.get("safety_note", "Ask an adult before tasting or treating any plant.")), 11, INK),
            ft.Container(height=1, bgcolor="#E5EEE4"),
            text("🌱 Today's botanical fact", 11, DEEP_GREEN, True), text(fact, 11, INK),
        ], spacing=5)
        return panel(ft.Column([
            ft.Row([ft.Icon(ft.Icons.SPA_OUTLINED, color=GREEN, size=20), text("Botanical Care Guide", 14, DEEP_GREEN, True, expand=True)], spacing=7),
            text(str(profile.get("scientific_name", "Botanical name unavailable")), 11, MUTED, italic=True),
            ft.ExpansionTile(title=text("Care needs", 12, DEEP_GREEN, True), controls=[daily_care], collapsed_bgcolor=WHITE, bgcolor="#F9FBF9", tile_padding=ft.Padding.symmetric(horizontal=8, vertical=0), controls_padding=ft.Padding.all(8), maintain_state=True),
            ft.ExpansionTile(title=text("Leaf & symptom clues", 12, DEEP_GREEN, True), subtitle=text(f"{len(symptom_controls)} clues · ask an adult if unsure", 10, MUTED), controls=[symptom_guide], collapsed_bgcolor=WHITE, bgcolor="#F9FBF9", tile_padding=ft.Padding.symmetric(horizontal=8, vertical=0), controls_padding=ft.Padding.all(8), maintain_state=True),
            ft.ExpansionTile(title=text("Safety & fun fact", 12, DEEP_GREEN, True), controls=[safety_and_fact], collapsed_bgcolor=WHITE, bgcolor="#F9FBF9", tile_padding=ft.Padding.symmetric(horizontal=8, vertical=0), controls_padding=ft.Padding.all(8), maintain_state=True),
        ], spacing=4), bgcolor=WHITE, padding=10)

    def watering_screen(plant: dict[str, Any]) -> ft.Control:
        plant_id = str(plant["id"])
        water = float(plant.get("water", 0))
        bar_height = 190
        fill = ft.Container(
            left=5, right=5, bottom=5,
            height=max(5, (bar_height - 10) * water / 100),
            bgcolor=meter_color(water, water=True),
            border_radius=18,
            animate_size=ft.Animation(130, ft.AnimationCurve.EASE_IN_OUT),
        )
        percent_label = text(f"{water:.0f}%", 14, BLUE, True, text_align=ft.TextAlign.CENTER)
        feedback = text("Hold the watering can, then move it over your plant.", 11, MUTED, text_align=ft.TextAlign.CENTER, max_lines=2)
        hydration_fill_nodes[plant_id] = fill
        hydration_percent_nodes[plant_id] = percent_label
        watering_feedback_nodes[plant_id] = feedback
        unit = "bucket" if plant.get("category") == "tree" else "glass"
        water_warning = water >= 95

        drop_zone = ft.Container(
            left=0, top=0, width=174, height=174,
            alignment=ft.Alignment.CENTER,
            bgcolor="#F4F9F1", border=ft.Border.all(2, "#E4EEE0"), border_radius=23,
            animate_scale=ft.Animation(180, ft.AnimationCurve.EASE_OUT_BACK),
            content=ft.Stack(width=174, height=174, controls=[
                ft.Container(left=0, right=0, bottom=0, height=26, bgcolor="#DCEFD4", border_radius=16),
                ft.Container(left=15, right=15, top=5, bottom=7, alignment=ft.Alignment.CENTER,
                             content=plant_sprite(plant, 142, 158)),
            ]),
        )
        watering_targets[plant_id] = drop_zone
        water_drops = ft.Container(
            left=77, top=82, width=24, height=58,
            opacity=0, offset=(0, -0.12),
            animate_opacity=ft.Animation(130, ft.AnimationCurve.EASE_IN_OUT),
            animate_offset=ft.Animation(140, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Column([
                text("\U0001F4A7", 15),
                text("\U0001F4A7", 12),
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        )
        watering_drops_nodes[plant_id] = water_drops

        water_can = ft.Container(
            left=45, top=184, width=84, height=48,
            rotate=0,
            animate_position=ft.Animation(90, ft.AnimationCurve.EASE_OUT),
            animate_rotation=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
            tooltip="Press and slide this can over the plant",
            content=ft.Stack(width=84, height=48, controls=[
                ft.Container(left=5, top=17, width=23, height=8, bgcolor="#52AEC5", border_radius=5),
                ft.Container(left=0, top=18, width=12, height=6, bgcolor="#52AEC5", border_radius=4),
                ft.Container(left=23, top=15, width=38, height=28, bgcolor="#52AEC5", border_radius=9,
                             shadow=ft.BoxShadow(blur_radius=5, color="#24517A2C", offset=(0, 2))),
                ft.Container(left=48, top=8, width=24, height=23, border=ft.Border.all(4, "#52AEC5"), border_radius=14),
                ft.Container(left=34, top=20, content=ft.Icon(ft.Icons.WATER_DROP_ROUNDED, size=18, color=WHITE)),
            ]),
        )
        watering_can_nodes[plant_id] = water_can
        gesture_area = ft.GestureDetector(
            allowed_devices=[ft.PointerDeviceType.MOUSE, ft.PointerDeviceType.TOUCH, ft.PointerDeviceType.STYLUS, ft.PointerDeviceType.TRACKPAD],
            mouse_cursor=ft.MouseCursor.GRAB,
            drag_interval=16,
            on_pan_start=lambda e, pid=plant_id: start_water_can_drag(pid, e),
            on_pan_update=lambda e, pid=plant_id: update_water_can_drag(pid, e),
            on_pan_end=lambda e, pid=plant_id: stop_water_can_drag(pid),
            on_pan_cancel=lambda e, pid=plant_id: stop_water_can_drag(pid),
            content=ft.Stack(width=174, height=236, controls=[drop_zone, water_drops, water_can]),
        )
        return panel(ft.Column([
            ft.Row([
                text("Water", 15, DEEP_GREEN, True),
                text(f"Usual interval \u00b7 every {plant.get('watering_frequency_days', default_watering_frequency_days(plant.get('category', 'potted')))} days", 10, MUTED),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Row([
                ft.Column([
                    text("\U0001F4A7", 17, BLUE, True, text_align=ft.TextAlign.CENTER),
                    ft.Stack(width=52, height=bar_height, controls=[
                        ft.Container(left=0, top=0, right=0, bottom=0, bgcolor="#E7F4FA", border_radius=22,
                                     border=ft.Border.all(1, "#D6EAF3")),
                        fill,
                    ]),
                    percent_label,
                ], spacing=7, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                gesture_area,
            ], spacing=16, alignment=ft.MainAxisAlignment.CENTER, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            feedback,
            ft.Container(
                padding=ft.Padding.only(bottom=8),
                content=text(
                "I've had enough water today \u2014 too much can hurt my roots!" if water_warning
                else f"Hold and pour over {plant.get('name', 'your plant')} \u00b7 {unit} for this plant.",
                10, RED if water_warning else MUTED, text_align=ft.TextAlign.CENTER, max_lines=2,
                ),
            ),
        ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH), bgcolor=WHITE, padding=13)

    def update_hydration_display(plant: dict[str, Any], feedback_value: str | None = None) -> None:
        plant_id = str(plant["id"])
        value = clamp(float(plant.get("water", 0)), 0, 100)
        fill = hydration_fill_nodes.get(plant_id)
        if fill:
            fill.height = max(5, 180 * value / 100)
            fill.bgcolor = meter_color(value, water=True)
            fill.update()
        percent = hydration_percent_nodes.get(plant_id)
        if percent:
            percent.value = f"{value:.0f}%"
            percent.color = meter_color(value, water=True)
            percent.update()
        feedback = watering_feedback_nodes.get(plant_id)
        if feedback and feedback_value is not None:
            feedback.value = feedback_value
            feedback.update()

    def set_watering_target_state(plant_id: str, pouring: bool) -> None:
        target = watering_targets.get(plant_id)
        can = watering_can_nodes.get(plant_id)
        drops = watering_drops_nodes.get(plant_id)
        if target:
            target.bgcolor = "#E8F7DF" if pouring else "#F4F9F1"
            target.border = ft.Border.all(3 if pouring else 2, "#69B95E" if pouring else "#E4EEE0")
            target.scale = 1.025 if pouring else 1.0
            target.update()
        if can:
            can.rotate = -0.34 if pouring else 0
            can.update()
        if drops:
            drops.opacity = 1 if pouring else 0
            drops.offset = (0, 0.12 if pouring else -0.12)
            drops.update()

    def start_water_can_drag(plant_id: str, e: Any) -> None:
        plant = get_plant(plant_id)
        if float(plant.get("water", 0)) >= 100 or plant_id in watering_sessions or plant_id in watering_finishing:
            return
        position = getattr(e, "local_position", None)
        if position is None or not (38 <= position.x <= 136 and 176 <= position.y <= 236):
            return
        watering_sessions[plant_id] = {
            "active": True,
            "over_plant": False,
            "start_water": float(plant.get("water", 0)),
            "saved_at": 0.0,
            "pour_ticks": 0,
        }
        update_water_can_position(plant_id, position.x, position.y)
        update_hydration_display(plant, "Move the tilted can over the plant to pour.")
        page.run_task(continuous_watering_loop, plant_id)

    def update_water_can_drag(plant_id: str, e: Any) -> None:
        session = watering_sessions.get(plant_id)
        position = getattr(e, "local_position", None)
        if not session or not session.get("active") or position is None:
            return
        update_water_can_position(plant_id, position.x, position.y)
        is_over_plant = 0 <= position.x <= 174 and 0 <= position.y <= 174
        if bool(session.get("over_plant")) != is_over_plant:
            session["over_plant"] = is_over_plant
            set_watering_target_state(plant_id, is_over_plant)
            if is_over_plant:
                update_hydration_display(get_plant(plant_id), "Pouring... let go or move away to stop.")
            else:
                update_hydration_display(get_plant(plant_id), "Not pouring. Slide the can back over your plant.")

    def update_water_can_position(plant_id: str, x: float, y: float) -> None:
        can = watering_can_nodes.get(plant_id)
        if can is None:
            return
        can.left = clamp(x - 42, 0, 90)
        can.top = clamp(y - 24, 0, 188)
        can.update()

    async def continuous_watering_loop(plant_id: str) -> None:
        session = watering_sessions.get(plant_id)
        if session is None:
            return
        while session.get("active") and watering_sessions.get(plant_id) is session:
            await asyncio.sleep(0.12)
            if not session.get("active") or not session.get("over_plant"):
                continue
            plant = get_plant(plant_id)
            current = float(plant.get("water", 0))
            if current >= 100:
                session["over_plant"] = False
                set_watering_target_state(plant_id, False)
                update_hydration_display(plant, "I'm full! Thanks for the drink.")
                continue
            gain = min(100 - current, 8.0 * 0.12)
            plant["water"] = round(current + gain, 1)
            session["pour_ticks"] += 1
            update_hydration_display(plant)
            drops = watering_drops_nodes.get(plant_id)
            if drops:
                drops.offset = (0, 0.12 if session["pour_ticks"] % 2 else -0.12)
                drops.update()
            session["saved_at"] += 0.12
            if session["saved_at"] >= 0.6:
                session["saved_at"] = 0.0
                store.save()
            if float(plant["water"]) >= 100:
                session["over_plant"] = False
                set_watering_target_state(plant_id, False)
                update_hydration_display(plant, "I'm full! Thanks for the drink.")

    def stop_water_can_drag(plant_id: str) -> None:
        session = watering_sessions.pop(plant_id, None)
        if session is None:
            return
        session["active"] = False
        session["over_plant"] = False
        set_watering_target_state(plant_id, False)
        can = watering_can_nodes.get(plant_id)
        if can:
            can.left, can.top, can.rotate = 45, 184, 0
            can.update()
        starting_water = float(session.get("start_water", 0))
        poured = max(0.0, float(get_plant(plant_id).get("water", 0)) - starting_water)
        if poured >= 0.5:
            watering_finishing.add(plant_id)
            page.run_task(finalize_continuous_watering, plant_id, starting_water, poured)
        else:
            update_hydration_display(get_plant(plant_id), "Hold the can over your plant for a little longer to pour.")

    async def finalize_continuous_watering(plant_id: str, starting_water: float, poured: float) -> None:
        try:
            await asyncio.sleep(0.16)
            care_action("water", plant_id, water_gain=poured, starting_water=starting_water)
            await asyncio.sleep(0.04)
            splash = watering_splashes.get(plant_id)
            if splash:
                splash.opacity = 1
                splash.offset = (0, 0.02)
                splash.update()
                await asyncio.sleep(0.12)
                splash.offset = (0, -0.28)
                splash.opacity = 0
                splash.update()
        finally:
            watering_finishing.discard(plant_id)

    def plant_detail_overlay(plant: dict[str, Any]) -> ft.Control:
        water = float(plant.get("water", 0))
        sun = float(plant.get("sun", 0))
        hours = float(plant.get("sunlight_hours", 0))
        need_hours = sunlight_need_for(plant)
        amount, unit, _ = water_plan(plant)
        _, status_message, status_color = plant_status(plant)
        mood, mood_icon, mood_message = plant_mood(plant)
        weather = get_weather()
        condition, _ = weather_description(weather.get("forecast_weather_code", weather.get("weather_code")))
        temperature = weather.get("temperature")
        temperature_label = f"{float(temperature):.0f}°C" if temperature is not None else "--°C"
        if weather.get("is_live"):
            sunshine = weather.get("sunshine_hours")
            sun_detail = f" ({float(sunshine):.1f} sunlight hours)" if sunshine is not None else ""
            sunlight_note = f"Auto-synced with today's forecast: {condition}, {temperature_label}{sun_detail}."
        else:
            sunlight_note = "Sunlight updates automatically from the live weather forecast."
        water_warning = water >= 95
        reaction_label = text(plant_reactions.get(plant["id"], "Happy to see you!"), 11, DEEP_GREEN, True)
        motion_node = ft.Container(
            left=0, top=0, right=0, bottom=0,
            alignment=ft.Alignment.CENTER,
            animate_scale=ft.Animation(190, ft.AnimationCurve.EASE_OUT_BACK),
            animate_rotation=ft.Animation(190, ft.AnimationCurve.EASE_OUT),
            animate_offset=ft.Animation(190, ft.AnimationCurve.EASE_OUT),
            on_click=lambda e, pid=plant["id"]: trigger_plant_tap(pid),
            content=plant_sprite(plant, 190, 198),
        )
        sparkle_node = ft.Container(left=20, top=17, opacity=0, animate_opacity=ft.Animation(260, ft.AnimationCurve.EASE_OUT), content=text("✨  💚  ✨", 19))
        bubble_node = ft.Container(
            left=0, right=0, top=0, alignment=ft.Alignment.TOP_CENTER,
            opacity=0,
            offset=(0, 0.08),
            animate_opacity=ft.Animation(260, ft.AnimationCurve.EASE_OUT),
            animate_offset=ft.Animation(260, ft.AnimationCurve.EASE_OUT),
            content=ft.Container(content=reaction_label, bgcolor="#F7FFF0E8", border_radius=18,
                                 padding=ft.Padding.symmetric(horizontal=10, vertical=6), shadow=ft.BoxShadow(blur_radius=12, color="#244B3526", offset=(0, 3))),
        )
        water_splash = ft.Container(
            left=35, top=28, opacity=0, offset=(0, 0.05),
            animate_opacity=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
            animate_offset=ft.Animation(520, ft.AnimationCurve.EASE_OUT),
            content=text("💧  💦  💧", 22),
        )
        plant_motion_nodes[plant["id"]] = motion_node
        reaction_bubbles[plant["id"]] = bubble_node
        reaction_labels[plant["id"]] = reaction_label
        reaction_sparkles[plant["id"]] = sparkle_node
        watering_splashes[plant["id"]] = water_splash
        sprite_controls: list[ft.Control] = [motion_node, water_splash, sparkle_node, bubble_node]
        profile_header = ft.Row([
            app_button("×", lambda e: close_plant_overlay(), bgcolor="#EAF3E4", color=DEEP_GREEN),
            text("PLANT PROFILE", 10, GREEN, True),
            app_button("Back to garden", lambda e: navigate_to(0), icon=ft.Icons.ARROW_BACK_ROUNDED, bgcolor="#FFF0DA", color="#89521D"),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        controls: list[ft.Control] = [
            ft.Container(
                alignment=ft.Alignment.CENTER,
                height=205,
                bgcolor="#E5F4D9",
                border_radius=34,
                content=ft.Stack(controls=sprite_controls),
            ),
            ft.Column([
                text(plant.get("name", "Plant"), 25, DEEP_GREEN, True, text_align=ft.TextAlign.CENTER),
                text(f"{mood_icon} {mood}  ·  {status_message}", 12, status_color, True, text_align=ft.TextAlign.CENTER),
                text(f"{plant.get('species', 'Plant')}  ·  {CATEGORY_LABELS.get(plant.get('category', 'potted'), 'Plant')}", 11, MUTED, text_align=ft.TextAlign.CENTER),
                text(mood_message, 11, "#52766A", text_align=ft.TextAlign.CENTER),
            ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            watering_screen(plant),
            app_button(
                f"Water: {formatted_amount(amount, unit)}" if amount else "Enough water for today",
                lambda e, pid=plant["id"]: water_plant(pid),
                icon=ft.Icons.WATER_DROP_OUTLINED,
                bgcolor="#1CA9CC",
                expand=True,
                disabled=water_warning,
            ),
            text("I've had enough water today—too much water can hurt my roots!" if water_warning else weather_tip(plant), 11, RED if water_warning else "#52766A", max_lines=2),
            panel(ft.Column([
                ft.Row([text("Sunlight", 14, DEEP_GREEN, True), text(f"{sun:.0f}%", 16, ORANGE, True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                progress_bar(sun, meter_color(sun, water=False)),
                text(f"{min(hours, need_hours):.1f} / {need_hours:g} hour daily need", 12, MUTED),
                text(sunlight_note, 11, "#698075", max_lines=3),
            ], spacing=8), bgcolor="#FFF9E8", padding=13),
            botanical_care_guide(plant),
            care_path_view(plant),
            ft.Row([
                app_button("Rename", lambda e, pid=plant["id"]: rename_plant(pid), bgcolor="#EEF6E7", color=DEEP_GREEN, expand=True),
                app_button("🌱 Growth notes", lambda e, pid=plant["id"]: journal_dialog(pid), bgcolor="#FFF0DA", color="#89521D", expand=True),
            ]),
            journal_panel(plant),
            plant_quiz_card(plant),
            care_log_panel(plant),
        ]
        body = ft.Column(controls, spacing=10, scroll=ft.ScrollMode.AUTO, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        return ft.Column([profile_header, body], spacing=8, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def care_path_view(plant: dict[str, Any]) -> ft.Control:
        """Build one saved, plant-specific care path for the open profile only."""
        initialize_care_path(plant, data.get("species_database"))
        plant_id = str(plant["id"])
        step_count = int(plant["care_path_steps"])
        progress = int(plant["care_path_progress"])
        stage = int(plant["care_path_stage"])
        stages = growth_stages_for(plant, data.get("species_database"))
        stage_data = stages[stage]
        instructions = stage_data.get("instructions", [])
        spacing = 59
        start_y = 30
        centers = [142, 202, 142, 82]
        icons = [ft.Icons.WATER_DROP_OUTLINED, ft.Icons.WB_SUNNY_OUTLINED, ft.Icons.SPA_OUTLINED, ft.Icons.COMPOST_OUTLINED]
        gate_top = start_y + step_count * spacing - 2
        gate_height = 140
        show_locked_preview = stage < len(stages) - 1 and not plant.get("care_path_complete")
        path_height = gate_top + gate_height + (spacing * 2 + 62 if show_locked_preview else 10)
        path_controls: list[ft.Control] = []

        for index in range(step_count + 1):
            x1 = centers[index % len(centers)]
            x2 = centers[(index + 1) % len(centers)]
            y1 = start_y + index * spacing + 21
            y2 = start_y + (index + 1) * spacing + 21
            dx, dy = x2 - x1, y2 - y1
            length = math.sqrt(dx * dx + dy * dy)
            path_controls.append(ft.Container(
                left=(x1 + x2) / 2 - length / 2,
                top=(y1 + y2) / 2 - 2,
                width=length,
                height=4,
                bgcolor="#A7C99C" if index < progress else "#DDE8D8",
                border_radius=5,
                rotate=math.atan2(dy, dx),
            ))

        for index in range(step_count):
            complete = index < progress
            current = index == progress and progress < step_count
            left = centers[index % len(centers)] - 21
            top = start_y + index * spacing
            if complete:
                bgcolor, foreground, icon, border_color = GREEN, WHITE, ft.Icons.CHECK_ROUNDED, "#24692C"
            elif current:
                bgcolor, foreground, icon, border_color = "#FFF4C7", "#946B10", icons[index % len(icons)], "#E3B844"
            else:
                bgcolor, foreground, icon, border_color = "#EEF2EB", "#9AA89A", icons[index % len(icons)], "#DCE5D9"
            path_controls.append(ft.Container(
                left=left,
                top=top,
                width=42,
                height=42,
                alignment=ft.Alignment.CENTER,
                bgcolor=bgcolor,
                border=ft.Border.all(2, border_color),
                border_radius=24,
                shadow=ft.BoxShadow(blur_radius=6, color="#1D4A2518", offset=(0, 3)),
                content=ft.Icon(icon, size=19, color=foreground),
                tooltip=str(instructions[index].get("title", f"Step {index + 1}")) if index < len(instructions) else f"Care step {index + 1}",
                ink=True,
                on_click=lambda e, pid=plant_id, step=index: open_growth_step(pid, step),
            ))
            label_left = left + 47 if index % 2 == 0 or centers[index % len(centers)] <= 142 else left - 82
            path_controls.append(ft.Container(
                left=label_left,
                top=top + 11,
                width=78,
                height=20,
                alignment=ft.Alignment.CENTER_LEFT if label_left > left else ft.Alignment.CENTER_RIGHT,
                content=text(
                    str(instructions[index].get("title", f"Step {index + 1}")) if index < len(instructions) else f"Step {index + 1}",
                    9, DEEP_GREEN if complete or current else MUTED, complete or current,
                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ))

        if show_locked_preview:
            preview_start_y = gate_top + gate_height + 12
            for index in range(2):
                left = centers[(step_count + index) % len(centers)] - 21
                top = preview_start_y + index * spacing
                path_controls.append(ft.Container(
                    left=left, top=top, width=42, height=42,
                    alignment=ft.Alignment.CENTER,
                    bgcolor="#F1F4EF", border=ft.Border.all(2, "#E1E8DE"), border_radius=24,
                    content=ft.Icon(ft.Icons.LOCK_OUTLINE, size=17, color="#AAB5A7"),
                    tooltip="Complete the AI Scan checkpoint to unlock this preview.",
                ))

        checkpoint_ready = progress >= step_count
        path_complete = bool(plant.get("care_path_complete"))
        left_to_checkpoint = max(0, step_count - progress)
        gate_content = ft.Column([
            ft.Row([
                text("☁️", 17), text("☁️", 21), text("☁️", 17),
            ], alignment=ft.MainAxisAlignment.CENTER, spacing=0, height=23),
            text(str(stage_data.get("scan_checkpoint", {}).get("title", "AI Scan checkpoint")), 12, DEEP_GREEN, True, text_align=ft.TextAlign.CENTER),
            text(
                f"{plant.get('name', 'Plant')} mastery unlocked! 🌟" if path_complete else "Ready to check this plant's growth!" if checkpoint_ready else f"{left_to_checkpoint} care step{'s' if left_to_checkpoint != 1 else ''} to go",
                10, GREEN if checkpoint_ready or path_complete else MUTED, checkpoint_ready or path_complete, text_align=ft.TextAlign.CENTER,
            ),
            app_button(
                "Plant Mastery ✓" if path_complete else "AI Scan · clear clouds" if checkpoint_ready else "AI Scan checkpoint",
                lambda e, pid=plant_id: open_scan_checkpoint(pid),
                icon=ft.Icons.IMAGE_SEARCH_ROUNDED,
                bgcolor=GREEN if checkpoint_ready else "#E7EEE4",
                color=WHITE if checkpoint_ready else "#6E806F",
                disabled=path_complete,
                expand=True,
            ),
        ], spacing=3, horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER)
        path_controls.append(ft.Container(
            left=11,
            top=gate_top,
            width=262,
            height=gate_height,
            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            alignment=ft.Alignment.CENTER,
            bgcolor="#F7FBF4",
            border=ft.Border.all(1, "#D8E8D2"),
            border_radius=25,
            shadow=ft.BoxShadow(blur_radius=10, color="#1D4A2518", offset=(0, 3)),
            content=gate_content,
        ))

        path = ft.Container(
            width=284,
            height=path_height,
            opacity=0 if plant_id in path_reveal_pending else 1,
            animate_opacity=ft.Animation(360, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Stack(width=284, height=path_height, controls=path_controls),
        )
        path_view_nodes[plant_id] = path
        helper = (
            "Every growth stage is complete. Your plant's journey is ready to celebrate!"
            if path_complete else
            "All steps done! Run the AI Scan below to unlock the next stage."
            if checkpoint_ready else
            "Tap the glowing step to see what to do next."
        )
        stage_progress = 1.0 if path_complete else clamp((stage + progress / max(1, step_count)) / max(1, len(stages)), 0, 1)
        return ft.Column([
            ft.Column([
                text(f"Stage {stage + 1} of {len(stages)}: {stage_data.get('title', 'Growing')}", 12, DEEP_GREEN, True, max_lines=2),
                ft.Row([text(str(stage_data.get("duration_label", "")), 10, MUTED), text(f"{progress}/{step_count} steps", 11, GREEN, True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.ProgressBar(value=stage_progress, color=GREEN, bgcolor="#E7EEE3", bar_height=6, border_radius=6),
            ], spacing=2),
            text(helper, 10, GREEN if checkpoint_ready or path_complete else MUTED, checkpoint_ready or path_complete, max_lines=2),
            ft.Container(alignment=ft.Alignment.CENTER, content=path),
        ], spacing=5)

    def open_growth_step(plant_id: str, step_index: int) -> None:
        plant = get_plant(plant_id)
        initialize_care_path(plant, data.get("species_database"))
        stages = growth_stages_for(plant, data.get("species_database"))
        stage_index = int(plant["care_path_stage"])
        stage_data = stages[stage_index]
        instructions = stage_data.get("instructions", [])
        if not 0 <= step_index < len(instructions):
            return
        instruction = instructions[step_index]
        active = step_index == int(plant["care_path_progress"]) and int(plant["care_path_progress"]) < int(plant["care_path_steps"])
        completed = step_index < int(plant["care_path_progress"])
        tip = str(instruction.get("tip", "Follow your plant's care needs."))

        def finish(e: Any) -> None:
            page.pop_dialog()
            complete_growth_step(plant_id, step_index)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text(str(instruction.get("title", "Care step")), 19, DEEP_GREEN, True),
            content=ft.Column([
                text(f"Stage {stage_index + 1} of {len(stages)} · Step {step_index + 1}", 11, GREEN, True),
                panel(ft.Column([
                    text("What to do", 12, DEEP_GREEN, True), text(str(instruction.get("do", "Care for your plant gently.")), 13, INK),
                    text("Why it helps", 12, DEEP_GREEN, True), text(str(instruction.get("why", "Small care steps support healthy growth.")), 13, INK),
                ], spacing=4), bgcolor="#F7FAF5", padding=11),
                panel(ft.Row([ft.Icon(ft.Icons.TIPS_AND_UPDATES_OUTLINED, color="#A87912", size=18), text(tip, 12, "#775B1B", expand=True)], spacing=7), bgcolor="#FFF8E1", padding=10),
                text("This step is already complete." if completed else "Complete the highlighted step to open the next node." if active else "This step opens after the earlier steps are finished.", 11, GREEN if completed else MUTED),
            ], tight=True, spacing=7, width=330),
            actions=[
                app_button(
                    "Completed ✓" if completed else "Complete Step · +10" if active else "Step locked",
                    finish,
                    icon=ft.Icons.CHECK_ROUNDED,
                    bgcolor="#E8EEE6" if completed else GREEN,
                    color="#718276" if completed else WHITE,
                    disabled=not active,
                ),
                app_button("Close", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def open_scan_checkpoint(plant_id: str) -> None:
        plant = get_plant(plant_id)
        initialize_care_path(plant, data.get("species_database"))
        stages = growth_stages_for(plant, data.get("species_database"))
        stage_data = stages[int(plant["care_path_stage"])]
        checkpoint = stage_data.get("scan_checkpoint", {})
        ready = int(plant["care_path_progress"]) >= int(plant["care_path_steps"])
        if plant.get("care_path_complete"):
            prompt = f"You completed every {plant.get('species', 'plant')} growth stage. Its mastery badge is ready in Achievements!"
        else:
            prompt = f"When to scan: {checkpoint.get('when', 'after the care steps are complete')}\n\nLook for: {checkpoint.get('criteria', 'healthy leaves and steady growth')}"

        def go_scan(e: Any) -> None:
            page.pop_dialog()
            data["selected_plant_id"] = plant_id
            data["pending_scan_plant_id"] = plant_id
            store.save()
            navigate_to(2)

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text(str(checkpoint.get("title", "AI Scan checkpoint")), 19, DEEP_GREEN, True),
            content=ft.Column([
                text(prompt, 13, INK),
                text("Finish the highlighted care steps first; your progress is saved for this plant." if not ready and not plant.get("care_path_complete") else "Your scan will check this plant and open its next growth stage." if ready else "", 11, MUTED),
            ], tight=True, spacing=8, width=340),
            actions=[
                app_button("Scan Now", go_scan, icon=ft.Icons.IMAGE_SEARCH_ROUNDED, disabled=not ready or bool(plant.get("care_path_complete"))),
                app_button("Close", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    async def animate_path_reveal(plant_id: str) -> None:
        await asyncio.sleep(0.05)
        path = path_view_nodes.get(plant_id)
        if path is not None:
            path.opacity = 1
            path.update()
        await asyncio.sleep(0.4)
        path_reveal_pending.discard(plant_id)

    def close_plant_overlay() -> None:
        nonlocal active_plant_id
        active_plant_id = None
        refresh()

    def pet_profile_card(plant: dict[str, Any]) -> ft.Control:
        plant_id = str(plant["id"])
        water = float(plant.get("water", 0))
        sun = float(plant.get("sun", 0))
        level = max(0, int(plant.get("care_actions", 0)) // 3)
        try:
            planted_at = datetime.fromisoformat(str(plant.get("planted_at", "")))
            age_days = max(0, (clock_now().date() - planted_at.date()).days)
        except (TypeError, ValueError):
            age_days = 0
        age_label = "today" if age_days == 0 else f"{age_days} day" if age_days == 1 else f"{age_days} days"

        def hover(e: Any) -> None:
            e.control.scale = 1.012 if e.data == "true" else 1.0
            e.control.update()

        return ft.Container(
            padding=12,
            bgcolor=WHITE,
            border=ft.Border.all(1, "#E5EEE4"),
            border_radius=20,
            shadow=ft.BoxShadow(blur_radius=8, color="#163B2812", offset=(0, 3)),
            ink=True,
            on_click=lambda e, pid=plant_id: open_plant(pid),
            on_hover=hover,
            animate_scale=ft.Animation(170, ft.AnimationCurve.EASE_OUT),
            content=ft.Column([
                ft.Row([
                    plant_sprite(plant, 58, 66),
                    ft.Column([
                        text(plant.get("name", plant.get("species", "Plant")), 17, DEEP_GREEN, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        text(f"Age · {age_label}  |  Lvl {level}", 11, MUTED, True, max_lines=1),
                    ], spacing=4, expand=True, alignment=ft.MainAxisAlignment.CENTER),
                ], spacing=11, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Column([
                    ft.Row([text("Water / Hydration", 11, DEEP_GREEN, True), text(f"{water:.0f}%", 11, "#168DAD", True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    progress_bar(water, meter_color(water, water=True)),
                ], spacing=4),
                ft.Column([
                    ft.Row([text("Sunlight", 11, DEEP_GREEN, True), text(f"{sun:.0f}%", 11, "#A97419", True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    progress_bar(sun, meter_color(sun, water=False)),
                ], spacing=4),
            ], spacing=9),
        )

    def pets_screen() -> ft.Control:
        sync_environment()
        pets_heading = text("Pets", 27, DEEP_GREEN, True)
        if not data["plants"]:
            add_button = app_button(
                "Add a plant",
                lambda e: navigate_to(2),
                icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                bgcolor=GREEN,
                color=WHITE,
            )
            add_button.width = 220
            add_button.height = 52
            return ft.Column([
                pets_heading,
                ft.Container(
                    height=170,
                    padding=16,
                    bgcolor="#F9FBF9",
                    border=ft.Border.all(1, "#E5EEE4"),
                    border_radius=22,
                    content=ft.Column([
                        ft.Icon(ft.Icons.SPA_OUTLINED, color=GREEN, size=32),
                        text("Your plant list is empty", 16, DEEP_GREEN, True, align=ft.TextAlign.CENTER),
                        text("Add a plant to start your garden.", 12, MUTED, align=ft.TextAlign.CENTER),
                    ], tight=True, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                ),
                ft.Container(height=64, alignment=ft.Alignment.CENTER, content=add_button),
            ], spacing=12, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        add_plant_button = ft.Row(
            [app_button("Add a plant", lambda e: navigate_to(2), icon=ft.Icons.ADD_CIRCLE_OUTLINE, bgcolor=GREEN, color=WHITE)],
            alignment=ft.MainAxisAlignment.CENTER,
        )
        profile_list = ft.Column(
            controls=[
                pets_heading,
                *(pet_profile_card(plant) for plant in data["plants"]),
                add_plant_button,
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        selected = next((plant for plant in data["plants"] if plant.get("id") == active_plant_id), None)
        if selected is None:
            return profile_list
        return ft.Stack(expand=True, controls=[
            profile_list,
            ft.Container(left=0, top=0, right=0, bottom=0, bgcolor="#881D3525", on_click=lambda e: close_plant_overlay()),
            ft.Container(
                left=5, top=5, right=5, bottom=5,
                bgcolor="#FBFFF7", border=ft.Border.all(1, "#D7EAD0"), border_radius=28,
                shadow=ft.BoxShadow(blur_radius=22, color="#183C2940", offset=(0, 8)),
                padding=13,
                content=plant_detail_overlay(selected),
            ),
        ])

    def quest_card(quest: dict[str, Any]) -> ft.Control:
        complete = bool(data["daily_quests"].get(quest["id"]))
        action = lambda e, qid=quest["id"]: complete_micro_quest(qid)
        label = "Done ✓" if complete else quest.get("action", "Do it")
        disabled = complete or (not data["plants"] and quest.get("id") != "garden_visit")
        return panel(ft.Row([
            ft.Container(width=42, height=42, bgcolor="#EFF5E9", border_radius=14, alignment=ft.Alignment.CENTER, content=text(quest["icon"], 21)),
            ft.Column([
                text(quest["title"], 14, DEEP_GREEN, True),
                text(f"{quest['detail']} · +{quest['xp']} XP", 12, MUTED),
            ], spacing=3, expand=True),
            app_button(label, action, bgcolor="#E8F1E3" if complete else GREEN, color=GREEN if complete else WHITE, disabled=disabled),
        ], spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=12, bgcolor="#F6FAF2" if complete else WHITE)

    def reminder_card(reminder: dict[str, Any]) -> ft.Control:
        repeat_names = {"daily": "Daily", "every2": "Every 2 days", "every14": "Every 14 days", "every30": "Every 30 days", "weekends": "Weekends", "once": "Once", "checkpoint": "Growth checkpoint"}
        due = bool(reminder.get("due")) if reminder.get("auto") else custom_reminder_is_due(reminder)
        linked_plant = next((plant for plant in data["plants"] if str(plant.get("id")) == str(reminder.get("plant_id", ""))), None)
        target = "All plants" if reminder.get("target") == "all" else linked_plant.get("name", "Selected plant") if linked_plant else "Selected plant"
        due_label = "AI Scan ready" if due and reminder.get("kind") == "scan_checkpoint" else "1 step away" if reminder.get("kind") == "scan_checkpoint" else "Due now" if due else f"Due {reminder.get('next_due_date') or reminder.get('due_date', '')}"

        def toggle(e: Any) -> None:
            if reminder.get("auto") and linked_plant is not None:
                linked_plant.setdefault("auto_reminder_enabled", {})[str(reminder.get("rule_id"))] = bool(e.control.value)
            else:
                reminder["enabled"] = bool(e.control.value)
            store.save()
            refresh()

        def delete(e: Any) -> None:
            data["reminders"] = [item for item in data["reminders"] if item["id"] != reminder["id"]]
            store.save()
            refresh()
            show_snack("Reminder removed.")

        if reminder.get("kind") == "scan_checkpoint":
            action = app_button("AI Scan" if due else "View checkpoint", lambda e, pid=str(reminder.get("plant_id")): open_scan_checkpoint(pid), icon=ft.Icons.IMAGE_SEARCH_ROUNDED, bgcolor=GREEN if due else "#E8F1E3", color=WHITE if due else DEEP_GREEN, disabled=not reminder.get("enabled", True))
        else:
            action = app_button("Done · +10 XP", lambda e, rid=reminder["id"]: complete_reminder(rid), bgcolor="#E8F1E3", color=GREEN, disabled=not reminder.get("enabled", True))
        return panel(ft.Row([
            ft.Column([
                ft.Row([text("☁️" if reminder.get("kind") == "scan_checkpoint" else "🔔", 18), text(reminder.get("title", "Plant care"), 14, DEEP_GREEN, True, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS), text(due_label, 10, GREEN if due else MUTED, due)], spacing=6),
                text(f"{reminder.get('time', '09:00')} · {repeat_names.get(reminder.get('repeat'), 'Daily')} · {target}", 11, MUTED),
                text(str(reminder.get("instruction", "")), 11, "#52766A", max_lines=2) if reminder.get("instruction") else ft.Container(height=0),
            ], spacing=4, expand=True),
            ft.Switch(value=bool(reminder.get("enabled", True)), on_change=toggle, active_color=GREEN),
            action,
            ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=RED, tooltip="Delete reminder", on_click=delete) if not reminder.get("auto") else ft.Container(width=4),
        ], spacing=5, vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=10)

    def quests_screen() -> ft.Control:
        sync_environment()
        done = sum(1 for quest in QUESTS if data["daily_quests"].get(quest["id"]))
        quest_total = len(QUESTS)
        controls: list[ft.Control] = [screen_heading("Little steps, big leaves", "Quests & Reminders", "Finish today's quests to find a Dew Drop.")]
        controls.append(panel(ft.Column([
            ft.Row([text("Today's mini-quests", 16, DEEP_GREEN, True), text(f"{done} / {quest_total}", 13, GREEN, True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.ProgressBar(value=done / quest_total, color=GREEN, bgcolor="#E7EEE3", bar_height=9, border_radius=8),
            text("Little checks count, even on days your plants do not need water. Finish all three for a Dew Drop. 💧", 12, MUTED),
        ], spacing=8), bgcolor=LEAF, padding=13))
        controls.extend(quest_card(quest) for quest in QUESTS)
        controls.append(ft.Row([
            text("Care reminders", 19, DEEP_GREEN, True),
            app_button("+ Add reminder", lambda e: add_reminder_dialog(), icon=ft.Icons.ADD_ALARM, bgcolor="#FFF0DA", color="#89521D"),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        selected_label = next((plant.get("name", "Plant") for plant in data["plants"] if str(plant.get("id")) == reminder_filter_id), "All plants")
        filter_options = [ft.DropdownOption(key="all", text="All plants")]
        filter_options.extend(ft.DropdownOption(key=str(plant["id"]), text=str(plant.get("name", plant.get("species", "Plant")))) for plant in data["plants"])
        filter_field = ft.Dropdown(
            label="Reminders for", value=reminder_filter_id if reminder_filter_id == "all" or any(str(plant.get("id")) == reminder_filter_id for plant in data["plants"]) else str(data.get("selected_plant_id") or "all"),
            options=filter_options, on_select=change_reminder_filter,
            border_color="#DDE8D8", focused_border_color=GREEN, filled=True, fill_color=WHITE,
        )
        controls.append(filter_field)
        shown_reminders = reminders_for_filter(reminder_filter_id)
        if not shown_reminders:
            controls.append(panel(text(f"No reminders for {selected_label} yet. Add a gentle care reminder when you need one.", 13, MUTED)))
        else:
            controls.extend(reminder_card(reminder) for reminder in shown_reminders)
        return ft.Column(controls, spacing=12, scroll=ft.ScrollMode.AUTO, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def scan_photo_or_sprite(record: dict[str, Any], width: int, height: int) -> ft.Control:
        plant = {
            "name": record.get("pet_name") or record.get("name", "Plant"),
            "species": record.get("species", "Plant"),
            "category": record.get("category", "potted"),
        }
        encoded = str(record.get("image_data") or "")
        if encoded.startswith("data:image/") and "," in encoded:
            encoded = encoded.split(",", 1)[1]
        if encoded:
            try:
                photo_bytes = base64.b64decode(encoded, validate=True)
                return ft.Image(
                    src=photo_bytes,
                    width=width,
                    height=height,
                    fit=ft.BoxFit.CONTAIN,
                    filter_quality=ft.FilterQuality.HIGH,
                    cache_width=width * 2,
                    cache_height=height * 2,
                    semantics_label=f"Scanned photo of {plant['species']}",
                    error_content=plant_sprite(plant, width, height),
                )
            except (ValueError, TypeError):
                pass
        return plant_sprite(plant, width, height)

    def scan_record_time(record: dict[str, Any]) -> str:
        try:
            return datetime.fromisoformat(str(record.get("scanned_at", ""))).strftime("%b %d, %Y · %H:%M")
        except (TypeError, ValueError):
            return "Earlier discovery"

    def persist_scan_result(result: dict[str, Any]) -> None:
        nonlocal scan_result
        result.setdefault("scan_id", uuid.uuid4().hex[:12])
        result.setdefault("scanned_at", clock_now().isoformat())
        if selected_image:
            try:
                result["image_data"] = base64.b64encode(prepare_image(selected_image)).decode("ascii")
            except PlantScanError:
                result.setdefault("image_data", "")
        if len(str(result.get("image_data") or "")) > 2_000_000:
            result["image_data"] = ""

        species = str(result.get("species", "Mystery plant"))
        scan_id = str(result["scan_id"])
        record = {
            "id": scan_id,
            "scan_id": scan_id,
            "name": str(result.get("pet_name") or species.split()[0]),
            "pet_name": str(result.get("pet_name") or ""),
            "pet_id": str(result.get("pet_id") or ""),
            "species": species,
            "species_id": species_identifier(str(result.get("species_id") or species)),
            "category": str(result.get("category") or category_for_species(species)),
            "scanned_at": str(result["scanned_at"]),
            "source": str(result.get("source") or scan_source),
            "image_data": str(result.get("image_data") or "")[:2_000_000],
            "fact": str(result.get("fact") or "A plant has its own clues in the leaves."),
            "diagnosis": str(result.get("diagnosis") or result.get("health_note") or "Plant clues collected."),
            "mission": str(result.get("mission") or result.get("care_tip") or "Keep observing its leaves."),
            "difficulty": str(result.get("difficulty") or "Growing - two stars"),
            "health_note": str(result.get("health_note") or result.get("diagnosis") or "Plant clues collected."),
            "care_tip": str(result.get("care_tip") or result.get("mission") or "Check the soil before watering."),
        }
        confidence = result.get("confidence")
        if isinstance(confidence, int) and not isinstance(confidence, bool):
            record["confidence"] = max(0, min(100, confidence))
        history = data.setdefault("scan_history", [])
        existing_index = next((index for index, item in enumerate(history) if str(item.get("scan_id") or item.get("id")) == scan_id), None)
        if existing_index is None:
            history.insert(0, record)
        else:
            history[existing_index] = record
        del history[100:]
        scan_result = result
        data["last_scan"] = dict(result)
        store.save()

    def clear_selected_scan(e: Any = None) -> None:
        nonlocal selected_scan
        selected_scan = None

    def open_scan_result(scan_record: dict[str, Any]) -> None:
        nonlocal selected_scan
        selected_scan = dict(scan_record)
        record = selected_scan
        saved_pet_id = str(record.get("pet_id") or "")
        saved_pet = next((item for item in data.get("plants", []) if str(item.get("id")) == saved_pet_id), None)
        name_field: ft.TextField | None = None
        add_button: ft.Control | None = None

        def close_result(e: Any = None) -> None:
            page.pop_dialog()
            clear_selected_scan()

        content: list[ft.Control] = [
            ft.Row([
                ft.Container(
                    width=116,
                    height=128,
                    bgcolor="#E8F5E9",
                    border_radius=22,
                    alignment=ft.Alignment.CENTER,
                    content=scan_photo_or_sprite(record, 108, 120),
                ),
                ft.Column([
                    text(str(record.get("species", "Plant")), 17, GREEN, True, max_lines=2),
                    text(scan_record_time(record), 11, MUTED),
                    text(str(record.get("difficulty", "Growing - two stars")), 11, ORANGE, True),
                    text(
                        f"Visual match · {record['confidence']}%"
                        if isinstance(record.get("confidence"), int) and not isinstance(record.get("confidence"), bool)
                        else "Offline plant guide",
                        11,
                        GREEN if isinstance(record.get("confidence"), int) else MUTED,
                        True,
                    ),
                ], spacing=6, expand=True),
            ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            panel(ft.Column([
                text("Plant clue", 13, DEEP_GREEN, True),
                text(str(record.get("fact", "A plant has its own clues in the leaves.")), 12, INK),
                text("Health notes", 13, DEEP_GREEN, True),
                text(str(record.get("health_note") or record.get("diagnosis") or "Plant clues collected."), 12, INK),
                text("Little mission", 13, DEEP_GREEN, True),
                text(str(record.get("care_tip") or record.get("mission") or "Check the soil before watering."), 12, INK),
            ], spacing=6), bgcolor="#F9FBF9", padding=12),
        ]

        if saved_pet:
            content.append(text(f"Pet name · {saved_pet.get('name', '')}", 12, DEEP_GREEN, True))
            add_button = app_button(
                "Open plant profile",
                lambda e, plant_id=saved_pet_id: (close_result(), open_plant(plant_id)),
                icon=ft.Icons.SPA_OUTLINED,
                expand=True,
            )
        else:
            name_field = ft.TextField(label="Pet name", max_length=24, autofocus=True)
            name_field.error_text = "Enter a unique name to continue."

            def name_error() -> str | None:
                normalized = " ".join((name_field.value or "").split()).casefold()
                if not normalized:
                    return "Enter a name for your new pet."
                used_names = {
                    " ".join(str(plant.get("name", "")).split()).casefold()
                    for plant in data.get("plants", [])
                    if str(plant.get("name", "")).strip()
                }
                if normalized in used_names:
                    return "This name is already in use. Please choose another name."
                return None

            def add_named_plant(e: Any) -> None:
                error = name_error()
                if error:
                    name_field.error_text = error
                    page.update()
                    return
                name = " ".join((name_field.value or "").split())
                close_result()
                add_scanned_plant(name, record)

            def validate_name(e: Any = None) -> None:
                error = name_error()
                name_field.error_text = error
                add_button.disabled = bool(error)
                add_button.bgcolor = "#DCE6DA" if error else GREEN
                add_button.color = "#8A9B8D" if error else WHITE
                add_button.elevation = 0 if error else 2
                page.update()

            add_button = app_button("Name and add as a new pet", add_named_plant, icon=ft.Icons.ADD_CIRCLE_OUTLINE, expand=True, disabled=True)
            name_field.on_change = validate_name
            content.extend([
                text("Give this plant a unique name to add it to your garden.", 12, MUTED),
                name_field,
            ])

        def dismiss_result(e: Any = None) -> None:
            clear_selected_scan()

        actions = [add_button] if add_button else []
        page.show_dialog(ft.AlertDialog(
            modal=False,
            title=ft.Row([
                ft.Column([
                    text(str(record.get("pet_name") or record.get("name") or record.get("species", "Plant")), 20, DEEP_GREEN, True),
                    text("Plant scan result", 11, MUTED),
                ], spacing=1, expand=True),
                ft.IconButton(icon=ft.Icons.CLOSE_ROUNDED, tooltip="Close scan result", on_click=close_result),
            ], vertical_alignment=ft.CrossAxisAlignment.START),
            content=ft.Column(content, width=330, height=380, spacing=10, scroll=ft.ScrollMode.AUTO),
            actions=actions,
            actions_alignment=ft.MainAxisAlignment.END,
            on_dismiss=dismiss_result,
            shape=ft.RoundedRectangleBorder(radius=24),
            bgcolor=WHITE,
            barrier_color="#990D1B12",
        ))

    def close_scan_result_on_keyboard(e: ft.KeyboardEvent) -> None:
        if selected_scan is not None and str(e.key).casefold() in {"escape", "esc"}:
            page.pop_dialog()
            clear_selected_scan()

    def close_scan_result_on_back(e: ft.ViewPopEvent) -> None:
        if selected_scan is not None:
            page.pop_dialog()
            clear_selected_scan()

    page.on_keyboard_event = close_scan_result_on_keyboard
    page.on_view_pop = close_scan_result_on_back

    def scan_history_card(entry: dict[str, Any]) -> ft.Control:
        try:
            scanned_time = datetime.fromisoformat(str(entry.get("scanned_at", ""))).strftime("%b %d · %H:%M")
        except (TypeError, ValueError):
            scanned_time = "Earlier discovery"
        card = panel(ft.Row([
            ft.Container(width=58, height=62, bgcolor="#E8F5E9", border_radius=16, alignment=ft.Alignment.CENTER,
                         content=scan_photo_or_sprite(entry, 54, 58)),
            ft.Column([
                text(entry.get("name", "Mystery plant"), 14, DEEP_GREEN, True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                text(entry.get("species", "Plant discovery"), 11, GREEN, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                text("🕒 " + scanned_time, 10, MUTED),
            ], spacing=3, expand=True),
            ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=GREEN, size=22),
        ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=10, bgcolor=WHITE, margin=ft.Margin.only(bottom=7))
        card.on_click = lambda e, item=entry: open_scan_result(item)
        card.ink = True
        return card

    def scanner_screen() -> ft.Control:
        target_label = f"Scan target: {get_plant().get('name', 'your plant')} · discoveries stay in your history." if data["plants"] else "Scan or add your first plant to begin your collection."
        controls: list[ft.Control] = [screen_heading("Look closely, little detective", "AI Scan 🔍", target_label)]
        controls.append(ft.Container(
            content=ft.Row([
                ft.Container(width=48, height=48, bgcolor=WHITE, border_radius=16, alignment=ft.Alignment.CENTER,
                             content=ft.Icon(ft.Icons.AUTO_AWESOME, color=GREEN, size=26)),
                ft.Column([
                    text("Scan a plant", 17, DEEP_GREEN, True),
                    text("Add a photo or enter a plant yourself", 11, MUTED),
                ], spacing=2, expand=True),
                ft.Icon(ft.Icons.ARROW_FORWARD_IOS_ROUNDED, color=GREEN, size=18),
            ], spacing=11, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=14, border_radius=22, bgcolor="#E8F5E9", ink=True,
            shadow=ft.BoxShadow(blur_radius=12, color="#182E6C3212", offset=(0, 4)),
            on_click=lambda e: scan_options_dialog(),
            tooltip="Choose a photo scan or add a plant manually",
        ))
        if scan_busy:
            controls.append(panel(ft.Row([ft.ProgressRing(width=25, height=25, stroke_width=3, color=GREEN), text("Looking for leaf clues…", 13, GREEN, True)], spacing=9)))
        elif scan_error:
            retry_label = "Choose a plant for the offline guide" if scan_error_kind in {"missing_key", "setup"} else (
                "Choose another photo" if scan_error_kind in {"unclear", "image"} else "Retry scan"
            )
            retry_action = choose_offline_scan_species if scan_error_kind in {"missing_key", "setup"} else (
                (lambda e: page.run_task(pick_scan_photo)) if scan_error_kind in {"unclear", "image"} else
                (lambda e: page.run_task(scan_plant))
            )
            controls.append(panel(ft.Column([
                text("Let's try that another way", 15, DEEP_GREEN, True),
                text(scan_error, 12, MUTED),
                app_button(retry_label, retry_action, bgcolor="#E8F5E9", color=DEEP_GREEN, expand=True),
            ], spacing=8), bgcolor="#FFF9E9", padding=13))

        controls.append(ft.Row([
            text("Scanned Plants History", 19, DEEP_GREEN, True),
            text(f"{len(data.get('scan_history', []))} saved", 11, GREEN, True),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        history = data.get("scan_history", [])
        if history:
            controls.extend(scan_history_card(entry) for entry in history)
        else:
            controls.append(panel(ft.Row([
                ft.Container(width=44, height=44, bgcolor="#F1F8F2", border_radius=15, alignment=ft.Alignment.CENTER,
                             content=text("📚", 23)),
                ft.Column([
                    text("Your discoveries will live here", 13, DEEP_GREEN, True),
                    text("Scan a photo or add a plant manually to begin your story.", 11, MUTED),
                ], spacing=3, expand=True),
            ], spacing=10), bgcolor="#F9FBF9", padding=11))
        return ft.Column(controls, spacing=11, scroll=ft.ScrollMode.AUTO, expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def scan_options_dialog() -> None:
        def choose_photo(e: Any) -> None:
            nonlocal selected_sample, selected_image, selected_image_name, scan_result, scan_error, scan_error_kind
            page.pop_dialog()
            selected_sample = None
            selected_image = None
            selected_image_name = ""
            scan_result = None
            scan_error = None
            scan_error_kind = ""
            page.run_task(pick_scan_photo)

        def add_manually(e: Any) -> None:
            page.pop_dialog()
            add_plant_dialog()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("How would you like to add a plant?", 19, DEEP_GREEN, True),
            content=ft.Column([
                app_button("Add Photo / Scan", choose_photo, icon=ft.Icons.ADD_PHOTO_ALTERNATE, bgcolor=GREEN, color=WHITE, expand=True),
                text("Choose a clear leaf photo for Gemini recognition. If recognition is unavailable, you can still open a plant care guide.", 11, MUTED),
                app_button("Add Manually", add_manually, icon=ft.Icons.EDIT_OUTLINED, bgcolor="#E8F5E9", color=DEEP_GREEN, expand=True),
                text("Enter the plant name, type, and watering interval.", 11, MUTED),
            ], tight=True, spacing=9),
            actions=[app_button("Cancel", lambda e: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def buy_decor(decor_id: str) -> None:
        item = next((item for item in GARDEN_DECOR if item["id"] == decor_id), None)
        if not item or decor_id in data.get("garden_decor", []):
            return
        if int(data.get("xp", 0)) < item["cost"]:
            show_snack(f"Earn {item['cost'] - int(data.get('xp', 0))} more Care Points to unlock this.", color="#496A80")
            return
        data["xp"] = int(data.get("xp", 0)) - item["cost"]
        data.setdefault("garden_decor", []).append(decor_id)
        store.save()
        refresh()
        show_snack(f"{item['name']} added to your yard! ✨")

    def decor_card(item: dict[str, Any]) -> ft.Control:
        owned = item["id"] in data.get("garden_decor", [])
        affordable = int(data.get("xp", 0)) >= item["cost"]
        return panel(ft.Row([
            ft.Container(width=44, height=44, bgcolor="#F0F7E9", border_radius=15, alignment=ft.Alignment.CENTER, content=text(item["icon"], 23)),
            ft.Column([text(item["name"], 14, DEEP_GREEN, True), text(item["detail"], 11, MUTED, max_lines=2)], spacing=2, expand=True),
            app_button("Owned ✓" if owned else f"{item['cost']} XP", lambda e, did=item["id"]: buy_decor(did), bgcolor="#E8F1E3" if owned else ("#FFF0DA" if affordable else "#F1F2EE"), color=GREEN if owned else ("#89521D" if affordable else MUTED), disabled=owned),
        ], spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=10, bgcolor="#FCFFF9")

    def show_garden_rewards() -> None:
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("Garden rewards", 20, DEEP_GREEN, True),
            content=ft.Column([
                text(f"Spend Care Points to decorate your yard · {data.get('xp', 0)} points", 12, MUTED),
                *(decor_card(item) for item in GARDEN_DECOR),
            ], tight=True, spacing=8, scroll=ft.ScrollMode.AUTO, height=390),
            actions=[app_button("Close", lambda e: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def show_profile() -> None:
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("Your Greeny Lab profile", 20, DEEP_GREEN, True),
            content=ft.Column([
                ft.Row([
                    ft.CircleAvatar(content=ft.Icon(ft.Icons.PERSON_ROUNDED, color=WHITE, size=28), bgcolor=GREEN, radius=28),
                    ft.Column([
                        text(f"{data.get('xp', 0)} Care Points", 16, DEEP_GREEN, True),
                        text(f"Dew Drops: {data.get('dew_drops', 0)}", 12, BLUE, True),
                    ], spacing=3, expand=True),
                ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                app_button("Achievements & badges", lambda e: (page.pop_dialog(), show_badges()), icon=ft.Icons.EMOJI_EVENTS, bgcolor="#FFF8E1", color=DEEP_GREEN, expand=True),
                app_button("Garden decorations", lambda e: (page.pop_dialog(), show_garden_rewards()), icon=ft.Icons.YARD_OUTLINED, bgcolor="#E8F5E9", color=DEEP_GREEN, expand=True),
            ], tight=True, spacing=12),
            actions=[app_button("Close", lambda e: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def build_screen() -> ft.Control:
        if current_tab == 0:
            return home_screen()
        if current_tab == 1:
            return pets_screen()
        if current_tab == 2:
            return scanner_screen()
        return quests_screen()

    top_container = ft.Container(content=header(), width=1120, max_width=1120)
    body = ft.Container(
        expand=True,
        width=1120,
        max_width=1120,
        padding=ft.Padding.only(left=18, right=18, top=5, bottom=14),
    )

    def refresh() -> None:
        top_container.content = header()
        body.content = build_screen()
        page.update()

    def change_garden_preview(e: Any) -> None:
        nonlocal garden_preview_mode
        chosen = getattr(e.control, "value", None)
        if chosen in {"auto", "dawn", "day", "golden", "night", "rain", "snow", "thunder", "cloudy", "clear"}:
            garden_preview_mode = chosen
            refresh()

    def change_reminder_filter(e: Any) -> None:
        nonlocal reminder_filter_id
        selected = str(getattr(e.control, "value", "all") or "all")
        if selected != "all" and any(str(plant.get("id")) == selected for plant in data["plants"]):
            data["selected_plant_id"] = selected
            reminder_filter_id = selected
        else:
            reminder_filter_id = "all"
        data["reminder_filter_id"] = reminder_filter_id
        store.save()
        refresh()

    def navigate(e: Any) -> None:
        nonlocal current_tab, active_plant_id
        current_tab = int(e.control.selected_index)
        if current_tab != 1:
            active_plant_id = None
        refresh()

    def navigate_to(index: int) -> None:
        nonlocal current_tab, active_plant_id
        current_tab = index
        if index != 1:
            active_plant_id = None
        page.navigation_bar.selected_index = index
        refresh()

    def open_plant(plant_id: str) -> None:
        nonlocal active_plant_id, reminder_filter_id
        if not any(plant.get("id") == plant_id for plant in data["plants"]):
            return
        if data.get("pending_scan_plant_id") and str(data.get("pending_scan_plant_id")) != plant_id:
            data.pop("pending_scan_plant_id", None)
        data["selected_plant_id"] = plant_id
        reminder_filter_id = plant_id
        data["reminder_filter_id"] = plant_id
        active_plant_id = plant_id
        store.save()
        navigate_to(1)

    def add_care_action(plant: dict[str, Any], action: str, details: str) -> str:
        append_care_log(plant, action, details)
        plant["care_actions"] = int(plant.get("care_actions", 0)) + 1
        plant["last_care_at"] = clock_now().isoformat()
        return advance_plant_path(plant, action)

    def care_action(
        action: str,
        plant_id: str | None = None,
        *,
        water_gain: float | None = None,
        starting_water: float | None = None,
        show_feedback: bool = True,
    ) -> str | None:
        if not data["plants"]:
            show_snack("Add a plant before starting a care action.", color="#496A80")
            return None
        sync_environment()
        plant = get_plant(plant_id)
        old_water = float(plant.get("water", 0))
        path_result = ""
        if action == "water":
            unit = "bucket" if plant.get("category") == "tree" else "glass"
            if water_gain is None:
                amount, unit, gain = water_plan(plant)
                if amount <= 0 or old_water >= 95:
                    show_snack("I've had enough water today\u2014too much water can hurt my roots!", color="#496A80")
                    return
                plant["water"] = round(clamp(old_water + gain, 0, 100), 1)
                before = old_water
            else:
                gain = max(0.0, float(water_gain))
                per_unit = 22.0 if unit == "bucket" else 23.0
                amount = max(0.1, round(gain / per_unit, 1))
                before = old_water - gain if starting_water is None else float(starting_water)
            details = f"Watered {formatted_amount(amount, unit)} \u00b7 hydration {before:.0f}% \u2192 {plant['water']:.0f}% at {temperature_c():.0f}\u00b0C"
            path_result = add_care_action(plant, "Water", details)
            if "hydration_hero" not in data["unlocked_badges"]:
                data["unlocked_badges"].append("hydration_hero")
            message = f"{plant['name']} got {formatted_amount(amount, unit)}! +15 XP \U0001F4A7"
            xp = 15
        elif action == "scan":
            details = f"Scanned {plant.get('species', 'a leaf')} · {scan_result.get('diagnosis', 'plant clues found') if scan_result else 'plant clues found'}"
            path_result = add_care_action(plant, "Scan", details)
            if "plant_detective" not in data["unlocked_badges"]:
                data["unlocked_badges"].append("plant_detective")
            discovered_name = str((scan_result or {}).get("species") or plant.get("species", "Mystery plant")).strip()
            scan_id = str((scan_result or {}).get("scan_id") or uuid.uuid4().hex[:12])
            history_entry = {
                "id": scan_id,
                "scan_id": scan_id,
                "name": str((scan_result or {}).get("pet_name") or (discovered_name.split()[0] if discovered_name else "Mystery plant")),
                "pet_name": str((scan_result or {}).get("pet_name") or ""),
                "pet_id": str((scan_result or {}).get("pet_id") or plant.get("id", "")),
                "species": discovered_name or "Mystery plant",
                "species_id": species_identifier(str((scan_result or {}).get("species_id") or discovered_name)),
                "category": category_for_species(discovered_name),
                "scanned_at": str((scan_result or {}).get("scanned_at") or clock_now().isoformat()),
                "source": str((scan_result or {}).get("source") or "Offline plant guide"),
                "image_data": str((scan_result or {}).get("image_data") or "")[:2_000_000],
                "fact": str((scan_result or {}).get("fact") or "A new plant discovered in the garden."),
                "diagnosis": str((scan_result or {}).get("diagnosis") or "Plant clues collected."),
                "mission": str((scan_result or {}).get("mission") or "Keep observing its leaves."),
                "difficulty": str((scan_result or {}).get("difficulty") or "Growing · ★★"),
                "health_note": str((scan_result or {}).get("health_note") or (scan_result or {}).get("diagnosis") or "Plant clues collected."),
                "care_tip": str((scan_result or {}).get("care_tip") or (scan_result or {}).get("mission") or "Keep observing its leaves."),
            }
            confidence = (scan_result or {}).get("confidence")
            if isinstance(confidence, int) and not isinstance(confidence, bool):
                history_entry["confidence"] = max(0, min(100, confidence))
            scan_history = data.setdefault("scan_history", [])
            existing_scan_index = next((index for index, entry in enumerate(scan_history) if str(entry.get("scan_id") or entry.get("id")) == scan_id), None)
            if existing_scan_index is None:
                scan_history.insert(0, history_entry)
            else:
                scan_history[existing_scan_index] = history_entry
            del scan_history[100:]
            known = {item.casefold() for item in data.get("discovered_plants", [])}
            if discovered_name.casefold() not in known and len(data.get("discovered_plants", [])) < 20:
                data.setdefault("discovered_plants", []).append(discovered_name)
                card = {
                    "species": discovered_name,
                    "difficulty": str((scan_result or {}).get("difficulty") or "Growing · ★★"),
                    "fact": str((scan_result or {}).get("fact") or "Each plant has special clues in its leaves."),
                }
                data.setdefault("plant_cards", []).insert(0, card)
            message = f"Plant Detective! +30 XP for {plant['name']} 🔎"
            xp = 30
        else:
            return

        new_day, streak_message = record_care_day()
        award_xp(xp)
        if new_day:
            award_xp(25)
            streak_message = (streak_message + " " if streak_message else "") + "Daily care streak bonus +25 XP! 🔥"
        unlocked = unlock_badges()
        if path_result == "checkpoint_reached":
            message += " Care checkpoint reached! Run an AI Scan in this plant's profile to clear its clouds."
        elif path_result == "checkpoint_cleared":
            message += " Growth checked! The clouds cleared and the next path opened."
        elif path_result == "mastery_unlocked":
            message += f" All {plant.get('species', 'plant')} stages complete! Its mastery badge is unlocked."
        if streak_message:
            message += " " + streak_message
        store.save()
        refresh()
        if show_feedback:
            show_snack("Badge unlocked: " + ", ".join(unlocked) + " 🎉" if unlocked else message)

        return path_result

    async def water_plant(plant_id: str) -> None:
        plant = get_plant(plant_id)
        if float(plant.get("water", 0)) >= 95:
            show_snack("I've had enough water today—too much water can hurt my roots!", color="#496A80")
            return
        care_action("water", plant_id)
        await asyncio.sleep(0.04)
        splash = watering_splashes.get(plant_id)
        if splash:
            splash.opacity = 1
            splash.offset = (0, 0.02)
            splash.update()
            await asyncio.sleep(0.12)
            splash.offset = (0, -0.28)
            splash.opacity = 0
            splash.update()

    def trigger_plant_tap(plant_id: str, *, open_profile: bool = False) -> None:
        plant = get_plant(plant_id)
        reactions = ("Thanks! I feel great!", "Yay, sunshine!", "Happy to see you!")
        reaction = reactions[int(plant.get("care_actions", 0)) % len(reactions)]
        plant_reactions[plant_id] = reaction
        if open_profile:
            open_plant(plant_id)
        else:
            label = reaction_labels.get(plant_id)
            if label:
                label.value = reaction
                label.update()
        page.run_task(animate_plant_reaction, plant_id, reaction)

    async def animate_plant_reaction(plant_id: str, reaction: str) -> None:
        await asyncio.sleep(0.04)
        motion = plant_motion_nodes.get(plant_id)
        bubble = reaction_bubbles.get(plant_id)
        sparkles = reaction_sparkles.get(plant_id)
        if motion:
            motion.scale = 1.13
            motion.rotate = 0.07
            motion.offset = (0, -0.07)
            motion.update()
        if bubble:
            bubble.opacity = 1
            bubble.offset = (0, -0.05)
            bubble.update()
        if sparkles:
            sparkles.opacity = 1
            sparkles.update()
        await asyncio.sleep(0.19)
        if motion:
            motion.scale = 0.98
            motion.rotate = -0.045
            motion.update()
        await asyncio.sleep(0.16)
        if motion:
            motion.scale = 1.0
            motion.rotate = 0
            motion.offset = (0, 0)
            motion.update()
        await asyncio.sleep(0.55)
        if bubble:
            bubble.opacity = 0
            bubble.update()
        if sparkles:
            sparkles.opacity = 0
            sparkles.update()
        if plant_reactions.get(plant_id) == reaction:
            plant_reactions.pop(plant_id, None)

    def fast_forward() -> None:
        data["clock_offset_hours"] = int(data.get("clock_offset_hours", 0)) + 6
        sync_environment()
        refresh()
        show_snack("Six demo hours passed. Water needs were recalculated from the live weather forecast.", color="#496A80")

    def complete_reminder(reminder_id: str) -> None:
        reminder = next((item for item in reminders_for_filter("all") if item.get("id") == reminder_id), None)
        if not reminder:
            return
        if reminder.get("kind") == "scan_checkpoint":
            plant_id = str(reminder.get("plant_id", data.get("selected_plant_id", "")))
            data["selected_plant_id"] = plant_id
            open_scan_checkpoint(plant_id)
            return
        today = clock_now().date()
        today_text = today.isoformat()
        if reminder.get("auto"):
            plant_id = str(reminder.get("plant_id", ""))
            targets = [plant for plant in data["plants"] if str(plant.get("id")) == plant_id]
            if targets:
                target_plant = targets[0]
                rule_id = str(reminder.get("rule_id"))
                interval_days = int(str(reminder.get("repeat", "every14")).replace("every", "") or 14)
                target_plant.setdefault("auto_reminder_state", {})[rule_id] = {
                    "last_done": today_text,
                    "next_due_date": (today + timedelta(days=interval_days)).isoformat(),
                }
        elif reminder.get("plant_id"):
            targets = [plant for plant in data["plants"] if str(plant.get("id")) == str(reminder["plant_id"])]
            reminder["last_done"] = today_text
        elif reminder.get("target") == "all":
            targets = list(data["plants"])
            reminder["last_done"] = today_text
        else:
            targets = [get_plant()] if data["plants"] else []
            reminder["last_done"] = today_text
        if not reminder.get("auto"):
            interval_days = {"daily": 1, "every2": 2, "every14": 14, "every30": 30, "weekends": 7}.get(str(reminder.get("repeat")))
            if str(reminder.get("repeat")) == "once":
                reminder["enabled"] = False
                reminder["next_due_date"] = ""
            elif interval_days:
                reminder["next_due_date"] = (today + timedelta(days=interval_days)).isoformat()
        checkpoint_ready = False
        for plant in targets:
            detail = reminder.get("title", "Care reminder")
            if reminder.get("instruction"):
                detail += " · " + str(reminder["instruction"])
            append_care_log(plant, "Reminder", detail + " marked done")
            plant["care_actions"] = int(plant.get("care_actions", 0)) + 1
            plant["last_care_at"] = clock_now().isoformat()
            checkpoint_ready = advance_plant_path(plant, "Reminder") == "checkpoint_reached" or checkpoint_ready
        new_day, streak_message = record_care_day()
        award_xp(10)
        if new_day:
            award_xp(25)
        store.save()
        refresh()
        message = "Reminder complete! +10 XP. AI Scan checkpoint ready." if checkpoint_ready else "Reminder complete! +10 XP. Nice work! 🌿"
        if streak_message:
            message += " " + streak_message
        show_snack(message)

    async def refresh_weather(e: Any = None, *, silent: bool = False) -> None:
        nonlocal weather_busy, weather_refresh_pending, weather_refresh_pending_silent
        if weather_busy:
            weather_refresh_pending_silent = weather_refresh_pending_silent and silent if weather_refresh_pending else silent
            weather_refresh_pending = True
            return
        weather_busy = True
        refresh()
        try:
            sync_environment()
            location = data.get("weather_location", DEFAULT_LOCATION)
            live = await asyncio.to_thread(fetch_live_weather, float(location["latitude"]), float(location["longitude"]))
            data["weather"] = live
            sync_environment()
            store.save()
            if not silent:
                show_snack(f"Weather refreshed for {location.get('name', 'your garden')}.")
        except (urllib.error.URLError, TimeoutError, OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            weather = get_weather()
            weather["is_live"] = False
            store.save()
            if not silent:
                show_snack("Live weather is unavailable. Your garden can still use its saved weather and care tools.", color="#496A80")
        finally:
            weather_busy = False
            refresh()
            if weather_refresh_pending:
                should_be_silent = weather_refresh_pending_silent
                weather_refresh_pending = False
                weather_refresh_pending_silent = True
                page.run_task(refresh_weather, silent=should_be_silent)

    async def weather_refresh_loop() -> None:
        await refresh_weather(silent=True)
        while True:
            await asyncio.sleep(20 * 60)
            await refresh_weather(silent=True)

    async def weather_scene_loop() -> None:
        tick = 0
        while True:
            await asyncio.sleep(0.7)
            if current_tab != 0 or not weather_scene_nodes:
                continue
            tick += 1
            weather = get_weather()
            phase, condition = garden_scene_state()
            try:
                temperature = float(weather.get("temperature") if weather.get("temperature") is not None else 20)
                wind_speed = float(weather.get("wind_speed") or 0)
            except (TypeError, ValueError):
                temperature, wind_speed = 20.0, 0.0
            rainy = condition in {"rain", "thunderstorm"}
            snowing = condition == "snow"
            cloudy = condition in {"cloudy", "rain", "thunderstorm", "snow"}
            night = phase == "night"
            wind_strength = clamp(wind_speed / 70, 0, 1)
            palette_key = (phase, condition)

            if weather_scene_nodes.get("palette_key") != palette_key:
                sky_colors, grass_colors, hill_colors, ground_color, scene_text_color = scene_palette(phase, condition)
                sky = weather_scene_nodes.get("sky")
                if sky:
                    sky.gradient = ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=sky_colors)
                    sky.update()
                grass = weather_scene_nodes.get("grass")
                if grass:
                    grass.gradient = ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=grass_colors)
                    grass.update()
                ground = weather_scene_nodes.get("ground")
                if ground:
                    ground.bgcolor = ground_color
                    ground.update()
                for index, hill in enumerate(weather_scene_nodes.get("hills", [])):
                    hill.bgcolor = hill_colors[index]
                    hill.update()
                label = weather_scene_nodes.get("scene_label")
                if label and isinstance(label.content, ft.Column) and len(label.content.controls) > 1:
                    info_row = label.content.controls[1]
                    if isinstance(info_row, ft.Row) and len(info_row.controls) > 1:
                        info_row.controls[0].icon = weather_icon_for_code(weather.get("weather_code"))
                        info_row.controls[1].value = f"{weather.get('condition', 'Weather')} · {temperature:.0f}\u00b0C"
                        info_row.controls[0].update()
                        info_row.controls[1].update()
                    label.update()
                weather_scene_nodes["palette_key"] = palette_key

            for index, node in enumerate(list(yard_motion_nodes.values())):
                sway = math.sin(tick * 0.72 + index * 1.4) * wind_strength * 0.085
                node.rotate = sway
                node.offset = (math.sin(tick * 0.54 + index) * wind_strength * 0.025, 0)
                node.opacity = 0.91 if night else 1
                node.update()

            progress = daylight_progress()
            if garden_preview_mode == "dawn":
                progress = 0.08
            elif garden_preview_mode in {"golden", "evening"}:
                progress = 0.92
            elif garden_preview_mode == "day":
                progress = 0.48
            width = float(weather_scene_nodes.get("scene_width", 430))
            sun_left = 18 + progress * max(24, width - 86)
            sun_top = 16 + 42 * abs(2 * progress - 1)
            sun = weather_scene_nodes.get("sun")
            if sun:
                sun.left, sun.top = sun_left - 78, sun_top - 78
                sun.opacity = 0.30 if not night and condition == "clear" and temperature >= 12 else 0.13 if phase in {"dawn", "golden"} else 0
                sun.update()
            sun_disc = weather_scene_nodes.get("sun_disc")
            if sun_disc:
                sun_disc.left, sun_disc.top = sun_left, sun_top
                sun_disc.opacity = 0 if night else 1
                sun_disc.bgcolor = "#FFD58A" if phase in {"dawn", "golden"} else "#FFE78E"
                sun_disc.update()
            cool = weather_scene_nodes.get("cool")
            if cool:
                cool.opacity = 0.20 if rainy else 0.13 if snowing or cloudy else 0
                cool.update()
            night_layer = weather_scene_nodes.get("night")
            if night_layer:
                night_layer.opacity = 0.24 if night else 0
                night_layer.update()
            moon = weather_scene_nodes.get("moon")
            if moon:
                moon.opacity = 1 if night else 0
                moon.update()
            for index, star in enumerate(weather_scene_nodes.get("stars", [])):
                star.opacity = (0.65 + 0.3 * ((tick + index) % 4) / 3) if night else 0
                star.update()
            for index, firefly in enumerate(weather_scene_nodes.get("fireflies", [])):
                firefly.opacity = (0.35 if (tick + index) % 3 else 0.9) if night else 0
                firefly.update()
            for index, cloud in enumerate(weather_scene_nodes.get("clouds", [])):
                cloud.offset = (math.sin(tick * 0.12 + index * 2) * (0.035 + wind_strength * 0.05), 0)
                cloud.opacity = (0.78 if rainy else 0.70 if snowing else 0.67 if cloudy else 0.13) if not night else (0.34 if cloudy else 0)
                cloud.content.color = "#A9B8C3" if rainy else "#CBD3D7" if snowing or cloudy else "#F4FCF7"
                cloud.update()
            yard_height = float(weather_scene_nodes.get("scene_height", 420))
            for index, flake in enumerate(weather_scene_nodes.get("snow", [])):
                flake.top = float(flake.top or 75) + 3 + index % 3
                if flake.top > yard_height - 55:
                    flake.top = 72 + index * 11
                flake.left = float(flake.left or 0) + math.sin(tick * 0.18 + index) * 1.1
                flake.opacity = 0.88 if snowing else 0
                flake.update()
            time_label = weather_scene_nodes.get("time_label")
            if time_label:
                time_label.value = location_now().strftime("%H:%M")
                time_label.update()

    async def precipitation_animation_loop() -> None:
        """Advance rain by elapsed time; client-side position transitions smooth each update."""
        loop = asyncio.get_running_loop()
        last_frame = loop.time()
        next_flash_at = last_frame + random.uniform(9.0, 18.0)
        flash_started_at: float | None = None
        last_lightning_opacity = 0.0
        while True:
            await asyncio.sleep(0.12)
            now = loop.time()
            delta_seconds = max(0.0, now - last_frame)
            last_frame = now
            if current_tab != 0 or not weather_scene_nodes:
                continue

            _, condition = garden_scene_state()
            raining = condition in {"rain", "thunderstorm"}
            storming = condition == "thunderstorm"
            weather = get_weather()
            try:
                wind_speed = max(0.0, float(weather.get("wind_speed") or 0.0))
            except (TypeError, ValueError):
                wind_speed = 0.0
            width = max(1.0, float(weather_scene_nodes.get("scene_width", 430)))
            rain_top = float(weather_scene_nodes.get("rain_top", 70))
            rain_bottom = float(weather_scene_nodes.get("rain_bottom", 390))
            fall_span = max(100.0, rain_bottom - rain_top + 28.0)
            wind_angle = -min(0.52, 0.16 + wind_speed / 115.0)
            sideways_speed = wind_speed * 0.72
            changed_controls: list[ft.Control] = []

            for particle in weather_scene_nodes.get("rain_particles", []):
                node = particle["node"]
                if not raining:
                    if node.opacity != 0:
                        node.opacity = 0
                        changed_controls.append(node)
                    continue
                particle["y"] = rain_top + ((float(particle["y"]) - rain_top + float(particle["speed"]) * delta_seconds) % fall_span)
                particle["x"] = (float(particle["x"]) + sideways_speed * delta_seconds) % width
                node.left = float(particle["x"])
                node.top = float(particle["y"])
                node.rotate = wind_angle
                node.opacity = 0.48 + float(particle["depth"]) * 0.38
                changed_controls.append(node)

            for index, ripple in enumerate(weather_scene_nodes.get("ripples", [])):
                pulse = (math.sin(now * 2.6 + index * 1.37) + 1) / 2
                ripple.opacity = (0.14 + pulse * 0.20) if raining else 0
                ripple.scale = 0.82 + pulse * 0.30
                changed_controls.append(ripple)

            target_flash_opacity = 0.0
            if storming:
                if flash_started_at is None and now >= next_flash_at:
                    flash_started_at = now
                    next_flash_at = now + random.uniform(11.0, 22.0)
                if flash_started_at is not None:
                    flash_age = now - flash_started_at
                    if flash_age < 0.12:
                        target_flash_opacity = 0.11
                    elif flash_age < 0.22:
                        target_flash_opacity = 0.018
                    elif flash_age < 0.31:
                        target_flash_opacity = 0.065
                    elif flash_age > 0.48:
                        flash_started_at = None
            else:
                flash_started_at = None
                next_flash_at = now + random.uniform(11.0, 22.0)

            lightning = weather_scene_nodes.get("lightning")
            if lightning and abs(target_flash_opacity - last_lightning_opacity) >= 0.015:
                lightning.opacity = target_flash_opacity
                changed_controls.append(lightning)
                last_lightning_opacity = target_flash_opacity
            if changed_controls:
                page.update(*changed_controls)

    def change_location_dialog() -> None:
        current = data.get("weather_location", DEFAULT_LOCATION)
        search_field = ft.TextField(label="Search Azerbaijan cities", autofocus=True, max_length=40)
        city_rows = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

        def choose_city(city_id: str) -> None:
            data["weather_location"] = city_location(city_id)
            store.save()
            page.pop_dialog()
            page.run_task(refresh_weather, silent=False)

        def render_city_rows(e: Any = None) -> None:
            query = city_search_key(search_field.value or "")
            city_rows.controls.clear()
            for city_id, city in AZERBAIJAN_CITIES.items():
                searchable = " ".join([city["name"], *city["aliases"]])
                if query and query not in city_search_key(searchable):
                    continue
                selected = city_id == current.get("city_id")
                city_rows.controls.append(ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.LOCATION_ON_ROUNDED, color=GREEN if selected else "#8A9B8D", size=20),
                        ft.Column([
                            text(city["name"], 14, DEEP_GREEN, True),
                            text(f"{city['latitude']:.4f}, {city['longitude']:.4f}", 10, MUTED),
                        ], spacing=1, expand=True),
                        ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED if selected else ft.Icons.CHEVRON_RIGHT_ROUNDED, color=GREEN if selected else MUTED, size=19),
                    ], spacing=9, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                    bgcolor="#E8F5E9" if selected else WHITE,
                    border=ft.Border.all(1, "#CFE3CC" if selected else "#E5EEE4"),
                    border_radius=15,
                    ink=True,
                    on_click=lambda event, selected_id=city_id: choose_city(selected_id),
                ))
            if not city_rows.controls:
                city_rows.controls.append(text("No matching city. Try another spelling.", 12, MUTED))
            if e is not None:
                page.update()

        search_field.on_change = render_city_rows
        render_city_rows()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("Choose an Azerbaijan city", 19, DEEP_GREEN, True),
            content=ft.Column([
                text("Weather and garden time use Asia/Baku.", 11, MUTED),
                search_field,
                city_rows,
            ], width=360, height=430, spacing=9, scroll=ft.ScrollMode.AUTO),
            actions=[app_button("Cancel", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN)],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def add_plant_dialog() -> None:
        name_field = ft.TextField(label="Plant nickname", value="Little Leaf", max_length=24)
        species_field = ft.TextField(label="Plant type or species", value="Aloe vera", max_length=42)
        watering_frequency_field = ft.TextField(label="Watering frequency (days)", value="7", max_length=2, keyboard_type=ft.KeyboardType.NUMBER, helper="A gentle reminder interval; check the soil before watering.")
        category_field = ft.Dropdown(label="Category", value="potted", options=[
            ft.DropdownOption(key="potted", text="Potted plant"),
            ft.DropdownOption(key="flower", text="Flower"),
            ft.DropdownOption(key="herb", text="Herb"),
            ft.DropdownOption(key="tree", text="Tree"),
        ])

        def save_plant(e: Any) -> None:
            nonlocal reminder_filter_id
            name = (name_field.value or "").strip()
            species = (species_field.value or "").strip()
            if not name or not species:
                name_field.error_text = "Add both a nickname and plant type."
                page.update()
                return
            try:
                watering_frequency = int((watering_frequency_field.value or "").strip())
            except ValueError:
                watering_frequency = 0
            if not 1 <= watering_frequency <= 30:
                watering_frequency_field.error_text = "Choose a number from 1 to 30 days."
                page.update()
                return
            species_id = species_identifier(species.strip())
            core_definition = next((item for item in REFERENCE_PLANTS if item["species_id"] == species_id), None)
            category = str(core_definition["category"] if core_definition else (category_field.value or category_for_species(species)))
            plant_id = uuid.uuid4().hex[:10]
            plant = {
                "id": plant_id,
                "name": name,
                "species": species,
                "species_id": species_id,
                "category": category,
                "watering_frequency_days": watering_frequency,
                "water": 65.0,
                "sun": 0.0,
                "sunlight_hours": 0.0,
                "sunlight_need_hours": sunlight_need_for({"species": species, "category": category}),
                "care_actions": 0,
                "care_log": [],
                "journal": [],
                "quiz_date": "",
                "quiz_answered": False,
                "last_environment_at": clock_now().isoformat(),
                "planted_at": clock_now().isoformat(),
            }
            ensure_species_profile(data.setdefault("species_database", {}), plant)
            initialize_care_path(plant, data.get("species_database"))
            data["plants"].append(plant)
            data["selected_plant_id"] = plant_id
            reminder_filter_id = plant_id
            data["reminder_filter_id"] = plant_id
            award_xp(20)
            unlock_badges()
            store.save()
            page.pop_dialog()
            navigate_to(0)
            show_snack(f"{name} has a new sunny spot in your garden! +20 XP 🌱")

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("Plant a new friend", 20, DEEP_GREEN, True),
            content=ft.Column([name_field, species_field, category_field, watering_frequency_field], tight=True, spacing=9),
            actions=[
                app_button("Add to yard", save_plant),
                app_button("Cancel", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def rename_plant(plant_id: str) -> None:
        plant = get_plant(plant_id)
        name_field = ft.TextField(label="Plant nickname", value=plant.get("name", ""), max_length=24, autofocus=True)

        def save_name(e: Any) -> None:
            name = (name_field.value or "").strip()
            if not name:
                name_field.error_text = "Give your plant a name first."
                page.update()
                return
            plant["name"] = name
            store.save()
            page.pop_dialog()
            refresh()
            show_snack(f"{name} says hello! 👋")

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("Name your plant", 20, DEEP_GREEN, True),
            content=name_field,
            actions=[app_button("Save name", save_name), app_button("Cancel", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN)],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    def add_scanned_plant(plant_name: str, result: dict[str, Any]) -> None:
        nonlocal reminder_filter_id, active_plant_id, scan_result
        species = str(result.get("species", "Mystery plant")).strip()
        species_id = species_identifier(str(result.get("species_id") or species))
        category = str(result.get("category") or category_for_species(species))
        if category not in CATEGORY_LABELS:
            category = category_for_species(species)
        core_definition = next((item for item in REFERENCE_PLANTS if item["species_id"] == species_id), None)
        plant_id = uuid.uuid4().hex[:10]
        now = clock_now()
        pet = {
            "id": plant_id,
            "name": plant_name,
            "species": str(core_definition["species"] if core_definition else species),
            "species_id": species_id,
            "category": category,
            "watering_frequency_days": default_watering_frequency_days(category),
            "water": 65.0,
            "sun": 0.0,
            "sunlight_hours": 0.0,
            "sunlight_need_hours": sunlight_need_for({"species": species, "category": category}),
            "care_actions": 0,
            "care_log": [],
            "journal": [],
            "quiz_date": "",
            "quiz_answered": False,
            "last_environment_at": now.isoformat(),
            "planted_at": now.isoformat(),
            "last_scanned_at": now.isoformat(),
        }
        ensure_species_profile(data.setdefault("species_database", {}), pet)
        initialize_care_path(pet, data.get("species_database"))
        data["plants"].append(pet)
        result["pet_id"] = plant_id
        result["pet_name"] = plant_name
        result["source"] = result.get("source") or scan_source
        scan_result = result
        data["last_scan"] = dict(result)

        today = now.date().isoformat()
        data.setdefault("reminders", []).append({
            "id": uuid.uuid4().hex[:10],
            "title": f"Check {plant_name}'s soil",
            "time": "09:00",
            "repeat": "daily",
            "target": "selected",
            "plant_id": plant_id,
            "enabled": True,
            "created": today,
            "due_date": today,
            "next_due_date": today,
            "last_done": "",
        })

        # Keep the scan journal, care points, and growth-path logic on the new profile.
        care_action("scan", plant_id, show_feedback=False)
        award_xp(50)
        unlock_badges()
        data["selected_plant_id"] = plant_id
        reminder_filter_id = plant_id
        data["reminder_filter_id"] = plant_id
        active_plant_id = plant_id
        store.save()
        navigate_to(1)
        show_snack(f"{plant_name} joined your garden! +50 XP 🌱")


    def on_file_result(e: ft.FilePickerResultEvent) -> None:
        nonlocal selected_image, selected_image_name, scan_result, scan_error, scan_error_kind, journal_pending_photo
        if not e.files:
            return
        picked = e.files[0]
        if journal_target_id:
            if picked.bytes:
                journal_pending_photo = (picked.name, picked.bytes)
                show_snack("Photo ready for your growth snapshots. 📷")
            else:
                show_snack("This photo could not be opened. Try another image.", color=RED)
            return
        selected_image = picked.bytes
        selected_image_name = picked.name
        scan_result = None
        scan_error = None
        scan_error_kind = ""
        refresh()
        show_snack("Leaf photo ready! Starting the plant scan. 📷")

    file_picker = ft.FilePicker(on_result=on_file_result)
    page.services.append(file_picker)

    async def pick_scan_photo() -> None:
        nonlocal selected_image, selected_image_name, scan_result, scan_error, scan_error_kind
        try:
            files = await file_picker.pick_files(allow_multiple=False, with_data=True, file_type=ft.FilePickerFileType.IMAGE)
        except Exception:
            show_snack("Couldn't open the photo picker. Please try again or add the plant manually.", color=RED)
            return
        if not files:
            return
        if not files[0].bytes:
            show_snack("That photo could not be read. Please choose a JPG or PNG image.", color=RED)
            return
        selected_image = files[0].bytes
        selected_image_name = files[0].name
        scan_result = None
        scan_error = None
        scan_error_kind = ""
        await scan_plant()

    def offline_diagnosis(sample: str | None, filename: str = "") -> dict[str, str] | None:
        filename_key = species_identifier(Path(filename).stem) if filename else ""
        key = sample if sample in SAMPLES else filename_key if filename_key in SAMPLES else None
        if key is None:
            return None
        result = dict(SAMPLES[key])
        profile = BOTANICAL_DATABASE.get(key, {})
        facts = profile.get("fun_facts", [])
        if facts:
            result["fact"] = facts[clock_now().date().toordinal() % len(facts)]
        lower = filename.casefold().translate(str.maketrans({chr(305): "i", chr(601): "e", chr(351): "s", chr(231): "c", chr(287): "g", chr(246): "o", chr(252): "u"}))
        for symptom in profile.get("symptom_guide", []):
            if any(keyword in lower for keyword in symptom.get("keywords", [])):
                result["diagnosis"] = f"Possible clue: {symptom['clue']} — {symptom['cause']}"
                result["mission"] = symptom["action"]
                break
        return result

    def gemini_diagnosis(image: bytes) -> dict[str, Any]:
        """Map Gemini's structured name and health result to an existing plant record."""
        recognition = scan_image(image)
        confidence_ratio = float(recognition.get("confidence", 0.0))
        confidence = max(0, min(100, int(round(confidence_ratio * 100))))
        species_id = species_identifier(str(recognition.get("name", ""))) if recognition.get("is_valid") else "unknown"
        if species_id not in BOTANICAL_DATABASE or confidence_ratio < 0.65:
            return {
                "plant_id": "unknown",
                "is_valid": False,
                "confidence": confidence,
                "health_status": str(recognition.get("health_status", "")),
                "tip": str(recognition.get("tip", "")),
            }
        plant_ids = {"aloe_vera": "aloe", "tomato": "tomato", "rose": "rose"}
        profile = BOTANICAL_DATABASE[species_id]
        sample = SAMPLES[species_id]
        facts = profile.get("fun_facts", [])
        fact = facts[clock_now().date().toordinal() % len(facts)] if facts else sample["fact"]
        health_note = str(recognition.get("health_status", "Plant clues collected."))
        care_tip = str(recognition.get("tip", "Keep observing the plant gently."))
        return {
            "plant_id": plant_ids[species_id],
            "is_valid": True,
            "confidence": confidence,
            "species": str(sample["species"]),
            "species_id": species_id,
            "category": str(profile["category"]),
            "fact": str(fact)[:280],
            "diagnosis": health_note,
            "health_note": health_note,
            "mission": care_tip,
            "care_tip": care_tip,
            "difficulty": str(sample["difficulty"]),
        }

    def choose_offline_scan_species(e: Any = None, reason: str | None = None) -> None:
        def choose_species(species_id: str) -> None:
            nonlocal selected_sample, scan_error, scan_error_kind
            selected_sample = species_id
            scan_error = None
            scan_error_kind = ""
            page.pop_dialog()
            page.run_task(scan_plant, None, True)

        options = [
            ("aloe_vera", "Aloe Vera"),
            ("tomato", "Tomato"),
            ("rose", "Rose"),
        ]
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text("Choose a plant care guide", 18, DEEP_GREEN, True),
            content=ft.Column([
                text(reason or "Photo recognition is unavailable right now. Choose a plant and Greeny Lab will open its care guide.", 12, MUTED),
                *(app_button(label, lambda e, key=key: choose_species(key), bgcolor="#EAF3E4", color=DEEP_GREEN, expand=True) for key, label in options),
            ], tight=True, spacing=8, width=330),
            actions=[app_button("Cancel", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN)],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    async def scan_plant(e: Any = None, force_offline: bool = False) -> None:
        nonlocal scan_busy, scan_result, scan_source, scan_error, scan_error_kind
        if scan_busy:
            return
        scan_busy = True
        scan_error = None
        scan_error_kind = ""
        refresh()
        result = None
        if selected_image and not force_offline:
            try:
                result = await asyncio.to_thread(gemini_diagnosis, selected_image)
            except MissingAPIKeyError as exc:
                scan_busy = False
                scan_error = str(exc)
                scan_error_kind = "missing_key"
                refresh()
                return
            except InvalidImageError as exc:
                scan_busy = False
                scan_error = str(exc)
                scan_error_kind = "image"
                refresh()
                return
            except ScannerUnavailableError as exc:
                scan_busy = False
                scan_error = str(exc)
                scan_error_kind = "setup"
                refresh()
                return
            except PlantScanError as exc:
                scan_busy = False
                scan_error = str(exc)
                scan_error_kind = "api"
                refresh()
                return
            except Exception:
                scan_busy = False
                scan_error = "We couldn't finish the photo scan. Please try again."
                scan_error_kind = "api"
                refresh()
                return
            confidence = result.get("confidence", 0) if isinstance(result, dict) else 0
            if not isinstance(result, dict) or result.get("is_valid") is False or result.get("plant_id") == "unknown" or not isinstance(confidence, int) or confidence < 65:
                scan_busy = False
                scan_error = "I couldn't confidently spot Aloe Vera, Tomato, or Rose. Please choose a clearer, closer photo of one of those plants."
                scan_error_kind = "unclear"
                refresh()
                return
            scan_source = "Gemini Vision"
        else:
            result = offline_diagnosis(selected_sample, selected_image_name)
            scan_source = "Offline plant guide"
        if result is None:
            scan_busy = False
            scan_error = "Choose Aloe Vera, Tomato, or Rose to open its offline care guide."
            scan_error_kind = "missing_key"
            refresh()
            return
        result.setdefault("difficulty", "Growing · ★★")
        result.setdefault("fact", "Every plant has its own clues in the leaves.")
        result.setdefault("source", scan_source)
        scan_busy = False
        persist_scan_result(result)
        refresh()
        open_scan_result(result)

    def add_reminder_dialog() -> None:
        title_field = ft.TextField(label="Reminder name", value="Water my plant", max_length=36)
        time_field = ft.TextField(label="Time (24-hour clock)", value="08:00", max_length=5)
        due_date_field = ft.TextField(label="First due date (YYYY-MM-DD)", value=clock_now().date().isoformat(), max_length=10)
        repeat_field = ft.Dropdown(label="Repeat", value="daily", options=[
            ft.DropdownOption(key="daily", text="Daily"),
            ft.DropdownOption(key="every2", text="Every 2 days"),
            ft.DropdownOption(key="every14", text="Every 14 days"),
            ft.DropdownOption(key="every30", text="Every 30 days"),
            ft.DropdownOption(key="weekends", text="Weekends"),
            ft.DropdownOption(key="once", text="Once"),
        ])
        linked_plant = get_plant() if data["plants"] else None

        def save_reminder(e: Any) -> None:
            title_value = (title_field.value or "").strip()
            time_value = (time_field.value or "").strip()
            try:
                datetime.strptime(time_value, "%H:%M")
            except ValueError:
                time_field.error_text = "Use a time like 08:00."
                page.update()
                return
            try:
                datetime.strptime((due_date_field.value or "").strip(), "%Y-%m-%d")
            except ValueError:
                due_date_field.error_text = "Use a date like 2026-12-26."
                page.update()
                return
            if not title_value:
                title_field.error_text = "Add a short reminder name."
                page.update()
                return
            data["reminders"].append({
                "id": uuid.uuid4().hex[:10],
                "title": title_value,
                "time": time_value,
                "repeat": repeat_field.value or "daily",
                "target": "selected" if linked_plant else "all",
                "plant_id": str(linked_plant["id"]) if linked_plant else None,
                "enabled": True,
                "created": clock_now().date().isoformat(),
                "due_date": (due_date_field.value or "").strip(),
                "next_due_date": (due_date_field.value or "").strip(),
                "last_done": "",
            })
            store.save()
            page.pop_dialog()
            refresh()
            show_snack("Your new reminder is ready. 🔔")

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=text(f"Add a reminder for {linked_plant.get('name', 'your garden') if linked_plant else 'your garden'}", 20, DEEP_GREEN, True),
            content=ft.Column([title_field, time_field, due_date_field, repeat_field], tight=True, spacing=9, scroll=ft.ScrollMode.AUTO, height=380),
            actions=[app_button("Save reminder", save_reminder), app_button("Cancel", lambda e: page.pop_dialog(), bgcolor="#E9EFE6", color=DEEP_GREEN)],
            actions_alignment=ft.MainAxisAlignment.END,
        ))

    top_container.content = header()
    body.content = build_screen()
    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=WHITE,
        indicator_color="#DDEED9",
        indicator_shape=ft.RoundedRectangleBorder(radius=22),
        elevation=5,
        shadow_color="#183C2914",
        border=ft.Border.all(1, "#E9EFE7"),
        animation_duration=320,
        label_padding=5,
        label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icon(ft.Icons.YARD_OUTLINED, color=MUTED, size=22), selected_icon=ft.Icon(ft.Icons.YARD, color=DEEP_GREEN, size=23), label="My garden"),
            ft.NavigationBarDestination(icon=ft.Icon(ft.Icons.SPA_OUTLINED, color=MUTED, size=22), selected_icon=ft.Icon(ft.Icons.LOCAL_FLORIST, color=DEEP_GREEN, size=23), label="Pets"),
            ft.NavigationBarDestination(icon=ft.Icon(ft.Icons.IMAGE_SEARCH_OUTLINED, color=MUTED, size=22), selected_icon=ft.Icon(ft.Icons.IMAGE_SEARCH, color=DEEP_GREEN, size=23), label="AI scan"),
            ft.NavigationBarDestination(icon=ft.Icon(ft.Icons.NOTIFICATIONS_OUTLINED, color=MUTED, size=22), selected_icon=ft.Icon(ft.Icons.NOTIFICATIONS, color=DEEP_GREEN, size=23), label="Reminders"),
        ],
        on_change=navigate,
    )
    page.add(top_container, body)
    store.save()
    page.run_task(weather_refresh_loop)
    page.run_task(weather_scene_loop)
    page.run_task(precipitation_animation_loop)


def main(page: ft.Page) -> None:
    """Render a fresh login form for every new Flet page session."""
    page.title = "Greeny Lab — Log in"
    page.padding = 0
    page.bgcolor = CREAM
    page.fonts = {"Nunito": "fonts/Nunito-Variable.ttf"}
    page.theme = ft.Theme(
        color_scheme_seed=GREEN,
        font_family="Nunito",
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
        scaffold_bgcolor=CREAM,
        navigation_bar_theme=ft.NavigationBarTheme(
            bgcolor=WHITE,
            indicator_color="#DDEED9",
            label_text_style={
                ft.ControlState.DEFAULT: ft.TextStyle(size=13, color=MUTED, weight=ft.FontWeight.W_500),
                ft.ControlState.SELECTED: ft.TextStyle(size=13, color=DEEP_GREEN, weight=ft.FontWeight.W_700),
            },
        ),
    )
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.spacing = 0
    try:
        page.window.width = 430
        page.window.height = 840
        page.window.min_width = 360
        page.window.min_height = 560
    except (AttributeError, TypeError):
        pass

    users = UserStore()
    username_field = ft.TextField(
        label="Username or email",
        hint_text="Username or mail",
        prefix_icon=ft.Icons.PERSON_OUTLINE,
        capitalization=ft.TextCapitalization.NONE,
        color=INK,
        text_style=ft.TextStyle(size=16, color=INK, weight=ft.FontWeight.W_600),
        hint_style=ft.TextStyle(size=14, color="#68766A"),
        label_style=ft.TextStyle(color=DEEP_GREEN),
        autofocus=True,
        border={
            ft.ControlState.DEFAULT: ft.OutlineInputBorder(side=ft.BorderSide(color="#DDE8D8")),
            ft.ControlState.FOCUSED: ft.OutlineInputBorder(side=ft.BorderSide(color=GREEN, width=2)),
        },
        filled=True,
        fill_color=WHITE,
    )
    password_field = ft.TextField(
        label="Password",
        prefix_icon=ft.Icons.LOCK_OUTLINE,
        password=True,
        can_reveal_password=True,
        on_submit=lambda e: login(e),
        color=INK,
        text_style=ft.TextStyle(size=16, color=INK, weight=ft.FontWeight.W_600),
        label_style=ft.TextStyle(color=DEEP_GREEN),
        border={
            ft.ControlState.DEFAULT: ft.OutlineInputBorder(side=ft.BorderSide(color="#DDE8D8")),
            ft.ControlState.FOCUSED: ft.OutlineInputBorder(side=ft.BorderSide(color=GREEN, width=2)),
        },
        filled=True,
        fill_color=WHITE,
    )
    error_message = ft.Text("", size=12, color=RED, visible=False)

    def login(e: Any = None) -> None:
        if users.verify(username_field.value or "", password_field.value or ""):
            page.clean()
            _build_app(page)
            return
        error_message.value = "Username or password is incorrect. Please try again."
        error_message.visible = True
        password_field.value = ""
        page.update()

    username_field.on_submit = login
    login_card_width = min(390, max(320, float(page.width or 430) - 32))
    login_card = ft.Container(
        width=login_card_width,
        padding=24,
        border_radius=28,
        bgcolor=WHITE,
        border=ft.Border.all(1, "#E5EDE2"),
        shadow=ft.BoxShadow(blur_radius=22, color="#183C291A", offset=(0, 8)),
        content=ft.Column([
            ft.Image(
                src="Greeny Lab logo.png",
                width=96,
                height=96,
                fit=ft.BoxFit.CONTAIN,
                filter_quality=ft.FilterQuality.HIGH,
                semantics_label="Greeny Lab cactus mascot",
            ),
            ft.Text("Greeny Lab", size=28, weight=ft.FontWeight.BOLD, color=DEEP_GREEN),
            ft.Text("Log in to your garden", size=14, color=MUTED),
            username_field,
            password_field,
            error_message,
            ft.Row([app_button("Log in", login, icon=ft.Icons.LOGIN_ROUNDED, bgcolor=GREEN, color=WHITE, expand=True)]),
        ], spacing=13, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
    )
    page.add(ft.Container(
        expand=True,
        width=float("inf"),
        alignment=ft.Alignment.CENTER,
        padding=16,
        content=ft.Column([login_card], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
    ))



if __name__ == "__main__":
    ft.run(main)
