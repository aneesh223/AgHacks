# BiteCount claim check: every claim in the teammate explainer, verified or corrected

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026.

This file checks every factual claim in bitecount-teammate-explainer.md against primary sources. Verdicts: VERIFIED (correct as written), CORRECT WITH NUANCE (true but needs a qualifier), SHAKY (partly true, misleading as written, must be reworded), WRONG (false, must be corrected). Each entry gives the evidence and the exact replacement wording.

No em dashes are used anywhere in this file.

## Claim 1: "There is no pest challenge in this hackathon. None of the 8 challenges is about pests."

Verdict: VERIFIED.

Evidence: the 8 revealed challenges are Plant 1 (sugar beet water deficit), Plant 2 (greenhouse crop performance), Livestock 1 (dairy monitoring), Livestock 2 (dairy heat load), Automation 1 (robot localization), Automation 2 (people tracking), Food 1 (durian maturity), Food 2 (cinnamon adulteration). No challenge mentions pests, insects, or pest management. Source: challenges.md, transcribed from the reveal slides.

Replacement wording: none needed. Keep as written.

## Claim 2: "Plant 2 greenhouse is the closest home."

Verdict: CORRECT WITH NUANCE.

Evidence: Plant 2 is the closest home because the greenhouse is the only environment where acoustic monitoring is physically practical (enclosed, no wind, short distances) and because pest pressure is a major input to crop performance (15 to 30 percent yield loss, Horticulturae 2026). But the prompt's data list does not include audio, and the entry must build the forecaster on organizer data to be on-prompt. The claim is true as a strategic choice, not as a natural fit. The explainer already says this honestly in the next sentences.

Replacement wording: "Plant 2 greenhouse is the closest home, and it is a stretch. The prompt does not list audio. We are adding a sensing layer the prompt does not name, and we will say so on stage." (This is already in the explainer. Keep it.)

## Claim 3: "A greenhouse is enclosed and quiet, so microphones actually work there."

Verdict: SHAKY. Must be reworded.

Evidence: a greenhouse is enclosed and wind-free, which helps, but it is not quiet. Greenhouses have ventilation fans, heating systems, irrigation pumps, and workers. A-SPIDS needed 45 dB of physical noise isolation plus an external noise-cancellation microphone to achieve 100 percent detection at over 100 dBA ambient noise. The HumBug team lists ambient noise as a primary constraint on field accuracy. No source describes a working greenhouse as quiet. The jar mode works because the jar is inside an enclosed box, not because the greenhouse is quiet.

Replacement wording: "A greenhouse is enclosed and wind-free, which helps microphones, but fans and HVAC are real noise sources. Our jar mode works because the jar sits inside a quiet box, not because the greenhouse is quiet. The wingbeat mode in an open greenhouse with fans running is an unmeasured problem."

## Claim 4: "Pests are one of the biggest reasons greenhouse crops underperform."

Verdict: VERIFIED.

Evidence: pests are responsible for approximately 15 to 30 percent of potential yield losses in protected vegetable production, even under advanced climate control. Source: Horticulturae 2026, 12, 415, doi 10.3390/horticulturae12040415. Whitefly up to 30 percent yield impairment in extreme cases. Spider mites 25 percent reduction in cucumber yields. Source: Journal of Advances in Biology and Biotechnology greenhouse pest review, 2024.

Replacement wording: none needed. Optionally add the number: "Pests cause 15 to 30 percent of potential yield losses in protected vegetable production (Horticulturae 2026)."

## Claim 5: "Farmers spend millions spraying pesticides on a schedule because they do not know which pest is actually in the field."

Verdict: VERIFIED, with a stronger number available.

Evidence: corn rootworm insecticide is used in the greatest volume of any agricultural insecticide in the United States (IPM training documentation). Onion thrips spray programs cost 188 to 326 dollars per acre per season (Greenway et al. 2024, Journal of Extension). Pear orchards apply over 10 sprays per season at 2,500 dollars per acre (SARE WRGR23-004). Calendar-based spraying is the documented norm, and scouting-based programs cut sprays by 25 to 40 percent (UC IPM, lettuce).

Replacement wording: none needed. Optionally add: "Corn rootworm insecticide is the highest-volume agricultural insecticide in the US, and calendar spraying is the norm."

## Claim 6: "We listen to the pests and tell the farmer exactly what is there."

Verdict: WRONG. This is the biggest overclaim in the explainer. Must be corrected.

Evidence: the jar mode cannot name species (Mankin 2000). The wingbeat mode names mosquito species only, not crop pests. The stem clip (stretch goal) counts activity, not species. No mode in the entry tells the farmer "exactly what is there" for a greenhouse pest. The honest product tells the farmer what is active, where, and how much, and names flying insects by wingbeat when the species is in the training set.

Replacement wording: "We listen to the pests and tell the farmer what is active, where, and how much, and we name flying insects by their wingbeat when we can. We do not claim to name every pest."

## Claim 7: "Wingbeats: a flying insect's wings make a tone, and each species hums at a different frequency. The phone can genuinely name the species from that tone. Published accuracy 89 to 97 percent for mosquitoes."

Verdict: VERIFIED, with two qualifiers needed.

Evidence: wingbeat frequencies are species specific. Aedes albopictus 463 to 541 Hz (JUTIF 2025). Published accuracies on the Wingbeats dataset: WbNet 89.9 percent (Wei et al. 2022, Scientific Reports), ResNet-9 95.37 percent (Szekeres et al. 2023), BiLSTM 96.85 percent (JUTIF 2025), Log-Mel 96.71 percent. The 89 to 97 percent range is correct. Qualifier 1: these are laboratory recordings. Augustin et al. 2026 showed temperature and sex change wingbeat frequency and no single temperature correction works for all species. Qualifier 2: HumBug already does phone-based mosquito ID (Sinka et al. 2021). The team must name HumBug.

Replacement wording: "Wingbeats: a flying insect's wings make a tone, and each species hums at a different frequency. Published accuracy on the Wingbeats dataset is 89 to 97 percent in laboratory conditions. Temperature and sex change the frequency, so field accuracy will be lower. HumBug built the phone mosquito app in 2021; our wingbeat classifier runs on-device instead of on a server."

## Claim 8: "Feeding sounds in grain: the phone can hear chewing inside a jar of grain and count it, so you know bugs are in there and whether your treatment is working. But it cannot tell you which species from the crunch alone, because a crunch is a burst of noise with no species signature in it. Activity yes, species no."

Verdict: VERIFIED, with one nuance.

Evidence: Mankin 2000: "insects of similarly sized species could not be distinguished easily from each other." Mankin et al. soil paper: "a lack of species-specific features in the typically broad-band spectrum of movement-generated signals." A-SPIDS counts impulses in the 1565 to 6000 Hz band and achieves 99.4 percent detection at 80 dBA. The "activity yes, species no" framing is exactly right. Nuance: Bick's lab claims species identification from contact vibration with ML (27 species, press reports, not yet peer-reviewed). The team's statement is correct for air-coupled phone-microphone signals. If a judge raises Bick, the answer is: "Bick uses a contact sensor on the plant, not an air microphone, and her species claims are from field testing, not yet peer-reviewed. Our jar mode uses an air microphone, and for air-coupled feeding sounds the peer-reviewed literature says activity counting, not species ID."

Replacement wording: none needed for the explainer. Add the Bick nuance to the judge prep, not to the teammate explainer.

## Claim 9: "Bugs eating roots underground: the phone cannot hear those at all, because soil eats sound."

Verdict: VERIFIED.

Evidence: soil attenuation about 600 dB per meter, versus 0.008 dB per meter in air (Mankin et al. 1998, Agroacoustics Symposium). Detection range for a 100 to 300 mg larva is 20 to 50 cm using a soil probe with an accelerometer pressed into the ground. A phone microphone in the air above the soil hears nothing.

Replacement wording: none needed. Optionally add the number: "Soil attenuates sound at about 600 dB per meter, so a phone in the air hears nothing from underground."

## Claim 10: "The real version uses a small contact microphone clipped to the plant stem, a piezo disc that costs about 3 dollars, wired to the phone. The plant itself carries the vibration up from the roots."

Verdict: CORRECT WITH NUANCE.

Evidence: the plant conduction claim is verified. Mankin et al. 1998: "detectable sound transmission has been reported through plants and leaf mats for distances up to 8 m." Bick's device is a piezo contact mic clipped to the plant. The 3 dollar figure for a piezo disc is a reasonable retail price for a bare disc (piezo discs sell for 1 to 3 dollars in small quantities). Nuance: "wired to the phone" glosses over the connection problem. The iPhone 17 Pro Max has no headphone jack. The piezo disc needs a USB-C audio interface or TRRS adapter, and a high-impedance piezo disc may need a preamplifier. The 3 dollar disc is the sensor, not the complete interface. The total stem clip cost is the disc plus the adapter plus (possibly) a preamp.

Replacement wording: "The real version uses a contact microphone clipped to the plant stem. The sensor is a piezo disc that costs about 3 dollars, connected to the phone through a USB-C audio adapter. The plant carries vibration up from the roots, up to 8 meters according to Mankin 1998. The connection is the technical risk, which is why the stem clip is a stretch goal with a 2-hour time box."

## Claim 11: "A researcher named Emily Bick at Wisconsin built the research version of this, a 120 dollar device, and it counts bites on the roots."

Verdict: VERIFIED.

Evidence: Bick, Assistant Professor of Entomology, UW-Madison. The Insect Eavesdropper costs about 120 dollars (Raspberry Pi 45 dollars plus four contact microphones). Source: Farm Show magazine profile, quoting Bick. Bite counting: "I can tell you how many times this corn rootworm has been biting on the roots and whether an insecticide is changing the feeding behavior of the insect." Source: Farm Progress, 2026.

Replacement wording: none needed.

## Claim 12: "Corn rootworm alone costs over 1 billion dollars a year."

Verdict: VERIFIED, but the number is out of date. Upgrade it.

Evidence: the current figure is about 2 billion dollars per year in yield losses, plus about 1 billion dollars per year in control costs. Source: Tabashnik and Carriere 2025, PNAS 122(38), doi 10.1073/pnas.2518683122, analyzing 998 data values from 2005 to 2023 across 12 field studies. Confirmed by Gassmann (Iowa State) in Farm Progress, June 2026: "double that to 2 billion dollars." The "over 1 billion" figure is correct but understates the current number by half.

Replacement wording: "Corn rootworm costs about 2 billion dollars per year in yield losses, plus about 1 billion dollars per year in control costs (Tabashnik and Carriere, PNAS 2025)."

## Claim 13: "The same core hears mosquitoes, grain pests, and plant vibrations."

Verdict: SHAKY. Must be reworded.

Evidence: the three modes use different algorithms. The wingbeat mode uses a spectrogram CNN classifier. The jar mode uses NSPA-style impulse counting with a burst criterion. The stem clip uses contact vibration recording. They share audio plumbing (capture, filtering, display) but they are not the same model or the same algorithm. Calling them "the same core" implies one model handles all three sounds, which is false and will be caught by any judge who asks how the classifier works.

Replacement wording: "One app, three listening modes. The wingbeat classifier, the impulse counter, and the contact sensor share the same audio pipeline and the same decision layer, but each mode has its own algorithm matched to its physics."

## Claim 14: "A phone plus a 3 dollar sensor replaces lab equipment and calendar spraying."

Verdict: SHAKY. Must be softened.

Evidence: the phone plus a piezo disc is cheaper than lab equipment, and the decision layer aims at replacing calendar spraying with threshold-based spraying. But no field validation exists, no dollar saving has been measured, and the stem clip is a stretch goal that may be cut. "Replaces" is a present-tense claim about a prototype that has not been deployed. The honest version is a path statement, not an accomplished fact.

Replacement wording: "A phone plus a 3 dollar sensor is the path to replacing lab equipment and calendar spraying. The prototype proves the sensing works. The field validation that would prove the replacement is the next step."

## Claim 15: "The decision card: spray this product here, skip that zone, save this much money, and here is how we know the last spray worked."

Verdict: CORRECT WITH NUANCE.

Evidence: the decision card is a legitimate product output. The dollar figure must be labeled as a projection from published IPM savings data (Florida vegetables 95 dollars per acre, lettuce 25 to 40 percent fewer sprays), not as a measured result. The "here is how we know the last spray worked" claim is valid in principle: if the impulse rate drops after treatment, the treatment reduced activity. Bick makes the same claim for her device ("whether an insecticide is changing the feeding behavior"). But the team has not measured a treatment effect, so the demo must show the mechanism (rate before and after a simulated treatment) and label it as a demonstration, not a field result.

Replacement wording: "The decision card: spray this zone, skip that zone, save this much money (projected from published IPM savings data, labeled as a projection), and here is how the activity rate would show whether the last spray worked."

## Claim 16: "We never claim the phone can name a soil pest species from its chewing sound, because the published research says it cannot."

Verdict: VERIFIED.

Evidence: Mankin 2000 and the Mankin soil acoustics paper, quoted in full in the research report. The statement is accurate for the peer-reviewed literature. The Bick nuance (contact sensor, press claims, not peer-reviewed) does not change the verdict for air-coupled phone signals.

Replacement wording: none needed.

## Claim 17: "We never claim the phone hears through soil, because it cannot."

Verdict: VERIFIED.

Evidence: 600 dB per meter soil attenuation, Mankin et al. 1998.

Replacement wording: none needed.

## Summary of corrections

Must fix before the pitch:

1. Claim 6 ("tell the farmer exactly what is there"): WRONG. Replace with the activity/where/how-much wording.
2. Claim 3 ("greenhouse is enclosed and quiet"): SHAKY. Replace with the wind-free but fans-are-noise wording.
3. Claim 13 ("same core"): SHAKY. Replace with "one app, three modes, each with its own algorithm."
4. Claim 14 ("replaces lab equipment and calendar spraying"): SHAKY. Soften to "the path to replacing."
5. Claim 12 (rootworm "over 1 billion"): upgrade to "about 2 billion in yield losses plus about 1 billion in control costs."

Add as qualifiers:

6. Claim 7 (wingbeat): add the laboratory-conditions qualifier and name HumBug.
7. Claim 10 (stem clip): add the USB-C adapter and preamp caveat.
8. Claim 15 (decision card): label the dollar figure as a projection.

No other claims in the explainer require correction. The explainer is unusually honest for a hackathon pitch document. The five fixes above make it bulletproof.
