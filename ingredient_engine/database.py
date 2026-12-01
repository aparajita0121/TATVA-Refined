"""Structured ingredient records used by TATVA's screening.

Important: every record is a *notice for the user to verify*, not a diagnosis.
Hazard classifications below reflect the author's understanding of the named
bodies' published evaluations at the time of writing. ``source_verified`` is
``False`` for every record because this build was produced without live access
to the primary sources. Re-check each classification against the primary
source (see ``reference_hint``) before relying on it, and set the flag to
``True`` only after that check has been done and dated in the repository.
"""
from __future__ import annotations

from dataclasses import dataclass

# Evidence vocabulary. Keys are stable identifiers; labels are shown to users.
EVIDENCE_LABELS: dict[str, str] = {
    "IARC_1": "IARC Group 1: carcinogenic to humans",
    "IARC_2A": "IARC Group 2A: probably carcinogenic to humans",
    "IARC_2B": "IARC Group 2B: possibly carcinogenic to humans",
    "REGULATORY": "Regulatory safety concern (not an IARC carcinogen classification)",
    "LIMITED": "Limited or inconclusive evidence",
    "NONE": "No established classification",
}


@dataclass(frozen=True)
class IngredientRecord:
    key: str
    name: str
    screen: str                      # "cancer" or "reproductive"
    category: str
    evidence_level: str              # key of EVIDENCE_LABELS
    evidence_basis: str              # human / animal / lab / mixed, in words
    hazard_classification: str
    regulatory_status: str
    concern: str
    source_org: str
    reference_hint: str
    codes: tuple[str, ...] = ()              # E/INS numbers without prefix, e.g. "250", "150d"
    aliases: tuple[str, ...] = ()            # specific names: high-confidence matches
    uncertain_aliases: tuple[str, ...] = ()  # generic names: shown as "possible", never as definitive
    source_verified: bool = False


def _caramel_specific_aliases() -> tuple[str, ...]:
    out = []
    for spelling in ("colour", "color"):
        for roman in ("iii", "iv", "class iii", "class iv"):
            out.append(f"caramel {spelling} {roman}")
        out.append(f"class iii caramel {spelling}")
        out.append(f"class iv caramel {spelling}")
    return tuple(dict.fromkeys(out))


INGREDIENTS: tuple[IngredientRecord, ...] = (
    # ---------------- Cancer-related screen ----------------
    IngredientRecord(
        key="sodium_nitrite", name="Sodium nitrite", screen="cancer",
        category="Curing agent / preservative",
        codes=("250",), aliases=("sodium nitrite",),
        evidence_level="IARC_2A",
        evidence_basis="Mixed evidence on ingested nitrate/nitrite under conditions that favour endogenous nitrosation",
        hazard_classification="IARC Group 2A, for ingested nitrate or nitrite under conditions that result in endogenous nitrosation",
        regulatory_status="Permitted with maximum-level limits in many jurisdictions; check current local rules.",
        concern=("Nitrite can form N-nitroso compounds in the body under some conditions. The classification "
                 "concerns that pathway and its conditions, not a single serving. Quantity and food type matter."),
        source_org="IARC Monographs",
        reference_hint="IARC Monographs evaluation of ingested nitrate and nitrite (2010)",
    ),
    IngredientRecord(
        key="potassium_nitrite", name="Potassium nitrite", screen="cancer",
        category="Curing agent / preservative",
        codes=("249",), aliases=("potassium nitrite",),
        evidence_level="IARC_2A",
        evidence_basis="Same nitrite pathway as sodium nitrite",
        hazard_classification="IARC Group 2A class for ingested nitrite under nitrosation conditions (applied by analogy to the nitrite group)",
        regulatory_status="Permitted with maximum-level limits in many jurisdictions; check current local rules.",
        concern="Same nitrite-to-N-nitroso pathway as sodium nitrite. Context and quantity matter.",
        source_org="IARC Monographs",
        reference_hint="IARC Monographs evaluation of ingested nitrate and nitrite (2010)",
    ),
    IngredientRecord(
        key="sodium_nitrate", name="Sodium nitrate", screen="cancer",
        category="Curing agent / preservative",
        codes=("251",), aliases=("sodium nitrate",),
        evidence_level="IARC_2A",
        evidence_basis="Mixed evidence; nitrate is converted to nitrite in the body",
        hazard_classification="IARC Group 2A class for ingested nitrate under nitrosation conditions",
        regulatory_status="Permitted with maximum-level limits in many jurisdictions; check current local rules.",
        concern=("Nitrate is also naturally present in vegetables, which is a different exposure context from "
                 "a processed-food additive. The label alone cannot show the amount actually consumed."),
        source_org="IARC Monographs",
        reference_hint="IARC Monographs evaluation of ingested nitrate and nitrite (2010)",
    ),
    IngredientRecord(
        key="potassium_nitrate", name="Potassium nitrate", screen="cancer",
        category="Curing agent / preservative",
        codes=("252",), aliases=("potassium nitrate",),
        evidence_level="IARC_2A",
        evidence_basis="Mixed evidence; nitrate is converted to nitrite in the body",
        hazard_classification="IARC Group 2A class for ingested nitrate under nitrosation conditions",
        regulatory_status="Permitted with maximum-level limits in many jurisdictions; check current local rules.",
        concern="Same nitrate-to-nitrite pathway as sodium nitrate. Context and quantity matter.",
        source_org="IARC Monographs",
        reference_hint="IARC Monographs evaluation of ingested nitrate and nitrite (2010)",
    ),
    IngredientRecord(
        key="potassium_bromate", name="Potassium bromate", screen="cancer",
        category="Flour improver",
        codes=("924",), aliases=("potassium bromate",),
        evidence_level="IARC_2B",
        evidence_basis="Primarily animal studies",
        hazard_classification="IARC Group 2B: possibly carcinogenic to humans",
        regulatory_status="Not permitted in the EU and several other jurisdictions; check current FSSAI rules for your market.",
        concern="Evidence comes mainly from animal studies. Its presence in a product is a regulatory question as much as a dietary one.",
        source_org="IARC Monographs",
        reference_hint="IARC Monographs evaluation of potassium bromate (1999)",
    ),
    IngredientRecord(
        key="bha", name="Butylated hydroxyanisole (BHA)", screen="cancer",
        category="Antioxidant preservative",
        codes=("320",), aliases=("bha", "butylated hydroxyanisole", "butylated hydroxy anisole"),
        evidence_level="IARC_2B",
        evidence_basis="Primarily animal studies",
        hazard_classification="IARC Group 2B: possibly carcinogenic to humans",
        regulatory_status="Permitted with limits in several jurisdictions; check current local rules.",
        concern="Evidence is limited for humans. Permitted levels reflect regulatory risk assessment, not a claim that a serving causes cancer.",
        source_org="IARC Monographs",
        reference_hint="IARC Monographs evaluation of BHA (1986)",
    ),
    IngredientRecord(
        key="aspartame", name="Aspartame", screen="cancer",
        category="Artificial sweetener",
        codes=("951",), aliases=("aspartame", "aspartam"),
        evidence_level="IARC_2B",
        evidence_basis="IARC judged the human and animal evidence limited",
        hazard_classification="IARC Group 2B: possibly carcinogenic to humans (2023 evaluation)",
        regulatory_status="JECFA maintained an acceptable daily intake after its 2023 review.",
        concern=("IARC classifies hazard, not the amount in a product. Regulators set acceptable intake levels "
                 "based on exposure. Hazard classification alone does not establish risk at typical intake."),
        source_org="IARC Monographs; WHO/FAO JECFA",
        reference_hint="IARC Monographs evaluation of aspartame (2023); JECFA evaluation of aspartame (2023)",
    ),
    IngredientRecord(
        key="titanium_dioxide", name="Titanium dioxide", screen="cancer",
        category="White colour",
        codes=("171",), aliases=("titanium dioxide",),
        evidence_level="REGULATORY",
        evidence_basis="Animal and laboratory genotoxicity data; IARC classification relates to inhaled dust",
        hazard_classification="IARC Group 2B for inhaled titanium dioxide dust. Oral food use is evaluated separately.",
        regulatory_status=("EFSA (2021) concluded it can no longer be considered safe as a food additive. "
                           "EU authorisation was withdrawn in 2022. Check the current status in your market."),
        concern="The food-additive concern is a regulatory safety finding about genotoxicity that could not be ruled out.",
        source_org="EFSA; IARC Monographs",
        reference_hint="EFSA scientific opinion on titanium dioxide as a food additive (2021); IARC Monographs (2010)",
    ),
    IngredientRecord(
        key="caramel_colour_class_iii_iv", name="Caramel colour (Class III / IV)", screen="cancer",
        category="Colour",
        codes=("150c", "150d"),
        aliases=_caramel_specific_aliases(),
        uncertain_aliases=("caramel colour", "caramel color", "caramel colouring"),
        evidence_level="LIMITED",
        evidence_basis="Animal (rodent) carcinogenicity data for 4-methylimidazole, a manufacturing by-product",
        hazard_classification="Concern centres on 4-methylimidazole (4-MEI), not on caramel colour as a whole",
        regulatory_status=("Regulators differ. 4-MEI was listed under California Proposition 65 in 2011. "
                           "Check the current status in your market."),
        concern=("Class III and IV caramel colours can contain 4-MEI, formed during manufacture. "
                 "Plain caramel colour without a class stated cannot be assessed from the label alone."),
        source_org="California OEHHA (Prop 65); manufacturer disclosures",
        reference_hint="California Proposition 65 listing for 4-methylimidazole (2011)",
    ),

    # ---------------- Reproductive / endocrine screen ----------------
    IngredientRecord(
        key="partially_hydrogenated_oil", name="Partially hydrogenated oils (industrial trans fats)",
        screen="reproductive", category="Fat / oil",
        aliases=("partially hydrogenated oil", "partially hydrogenated vegetable oil",
                 "partially hydrogenated fat", "partially hydrogenated"),
        uncertain_aliases=("vanaspati", "hydrogenated vegetable oil", "hydrogenated vegetable fat"),
        evidence_level="LIMITED",
        evidence_basis="Human observational (prospective cohort) associations; causation is not established",
        hazard_classification="Not an IARC carcinogen class. Industrial trans fat is established as a cardiovascular risk factor.",
        regulatory_status="WHO recommends eliminating industrial trans fat from the food supply; many countries restrict or ban partially hydrogenated oils.",
        concern=("Potential reproductive-health concern — evidence is limited. Observational research has reported "
                 "associations with ovulatory infertility. Products can show 0 g trans fat when amounts fall below "
                 "rounding thresholds, so check the ingredient list."),
        source_org="WHO",
        reference_hint="WHO guideline on the elimination of industrial trans fat (2018); prospective cohort research on trans fat and ovulatory infertility (2007)",
    ),
    IngredientRecord(
        key="bisphenol_a", name="Bisphenol A (BPA)", screen="reproductive",
        category="Packaging chemical (not normally an ingredient)",
        aliases=("bisphenol a", "bisphenol-a", "bpa"),
        evidence_level="LIMITED",
        evidence_basis="Animal and laboratory studies, plus observational human research; exposure and causation remain uncertain",
        hazard_classification="Endocrine-activity concern; not an IARC carcinogen class for this use",
        regulatory_status="EFSA reassessed BPA in 2023 and set a much lower tolerable daily intake. Several jurisdictions restrict BPA in food-contact materials.",
        concern=("Potential endocrine-disruption concern — evidence is limited. It usually comes from packaging, "
                 "and a food label rarely shows it, so its presence cannot be confirmed from the ingredient list."),
        source_org="EFSA",
        reference_hint="EFSA scientific opinion on bisphenol A (2023)",
    ),
    IngredientRecord(
        key="phthalates", name="Phthalates", screen="reproductive",
        category="Plasticiser (packaging or process contamination)",
        aliases=("phthalate", "phthalates", "dehp", "dibutyl phthalate", "diethylhexyl phthalate"),
        evidence_level="LIMITED",
        evidence_basis="Mainly animal and laboratory studies; human associations are observational",
        hazard_classification="Endocrine-activity concern; not an IARC carcinogen class",
        regulatory_status="Restricted in certain food-contact materials in several jurisdictions.",
        concern=("Potential endocrine-disruption concern — evidence is limited. Exposure usually comes from "
                 "packaging or processing, not from declared ingredients."),
        source_org="EFSA",
        reference_hint="EFSA scientific opinions on phthalates in food contact materials",
    ),
)

# Negation phrases such as "BPA-free" or "free from aspartame" must not trigger a match.
NEGATION_PATTERNS: tuple[str, ...] = (
    r"\b(?:bpa|bisphenol a|phthalate|aspartame|bha|nitrite|nitrate)[- ]?free\b",
    r"\b(?:free|without|no)(?: from| of)? (?:bpa|bisphenol a|phthalates?|aspartame|bha|nitrites?|nitrates?)\b",
)
