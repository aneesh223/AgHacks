# BiteCount research report: the science of listening to pests

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026. Plant Track, Challenge 2 (greenhouse crop performance). Entry: BiteCount, "the greenhouse that listens."

Researched Fri Nov 13, 2026. Every claim below carries its source. Where a number could not be verified against a primary source, that is stated. No em dashes are used anywhere in this file.

## The one-paragraph physics that governs everything

Insects make three kinds of sound, and the physics of each kind decides what a phone can and cannot do. First, tonal sounds: wingbeats and stridulation produce a fundamental frequency with harmonics, and that frequency is species specific, so a classifier can name the species. Second, broadband impulses: feeding crunches and movement sounds are short bursts of noise spread across a wide frequency band with no harmonic signature, so a classifier can count them but cannot name the species that made them. Third, substrate vibrations: feeding on roots or inside stems shakes the plant itself, and the plant carries that vibration meters further than soil carries sound, but only a contact sensor touching the plant can pick it up; an air microphone cannot. The entire BiteCount design follows from these three facts. The wingbeat mode is tonal, so it claims species ID. The jar mode is broadband, so it claims activity counting only. The stem clip is a contact sensor, because the phone's air mic cannot hear through soil or through a plant.

## 1. Mankin 2000: the founding paper, and the limit it set

Mankin, R. W., Brandhorst-Hubbard, J., Flanders, K. L., Zhang, M., Crocker, R. L., Lapointe, S. L., McCoy, C. W., Fisher, J. R., and Weaver, D. K. (2000). Eavesdropping on insects hidden in soil and interior structures of plants. Journal of Economic Entomology 93(4): 1173 to 1182. USDA Agricultural Research Service, Center for Medical, Agricultural, and Veterinary Entomology, Gainesville, Florida. Full text free at the USDA ARS publications archive.

What they did: evaluated accelerometer, electret microphone, and piezoelectric disk acoustic systems for detecting hidden insect infestations in soil and inside plant structures. Test insects were coleopteran grubs (Phyllophaga spp. and Cyclocephala spp.) and curculionids (Diaprepes abbreviatus and Otiorhynchus sulcatus) weighing 50 to 300 mg, plus wheat stem sawfly larvae (Cephus cinctus) weighing 1 to 12 mg.

What they found, with the exact numbers the team should quote:

- Grubs of 50 to 300 mg were "detected easily in the laboratory and in the field except under extremely windy or noisy conditions."
- Cephus cinctus larvae of 1 to 12 mg could be detected in small pots of wheat in the laboratory "by taking moderate precautions to eliminate background noise." Small insects need quiet. This is why the jar demo uses a quiet box.
- "Insect sounds could be distinguished from background noises by differences in frequency and temporal patterns, but insects of similarly sized species could not be distinguished easily from each other." This is the sentence that governs the jar mode. It is 26 years old and it still stands in the peer-reviewed literature.
- "Under laboratory or ideal field conditions, active insects within 30 cm were identified with nearly 100 percent reliability. In field tests under adverse conditions, the reliability decreased to 75 percent." Detection range is short and weather dependent. The jar demo works because the phone is centimeters from the insects, not meters.
- "Insect activity was highly variable among individuals and species." Any per-minute count must be reported with a range or interval, never as a single stable number. A quiet insect is not an absent insect.

The companion paper sharpens the limit. Mankin, R. W., Crocker, R. L., Flanders, K. L., and Shapiro, J. P. Acoustic detection and identification of insects in soil. USDA ARS. Quote: "The ability to precisely monitor soil insect populations and identify specific pests is limited by the high rate of attenuation of sound in soil, and a lack of species-specific features in the typically broad-band spectrum of movement-generated signals." Two separate limits in one sentence: the signal dies in soil, and even when it survives it carries no species signature.

Follow-up: Mankin, R. W., Lapointe, S. L., and Franqui, R. A. (2001). Acoustic surveying of subterranean insect populations in citrus groves. Journal of Economic Entomology 94(4): 853 to 859. A portable accelerometer system rated infestation likelihood in citrus groves. Pest insects were excavated from all 11 sites rated high likelihood, and were absent from 20 of 25 low rated sites. Activity rate regressed significantly against the number of pests present. This is the earliest proof that acoustic activity rate predicts pest count, which is the scientific basis for the jar mode's counter.

## 2. Soil attenuation: why the phone cannot hear underground

Mankin et al. Methods for acoustic detection of insect pests in soil. Proceedings of the Soil Science Society of America Conference on Agroacoustics, Third Symposium, November 3 to 6, 1998, Bouyoucos, Mississippi. Quote: "Sound attenuation is greater in soil than in air (about 600 dB per meter, compared with about 0.008 dB per meter)." The figure is confirmed by independent citation in the termite acoustic-emission literature (ScienceDirect, Applied Acoustics 2004, and the Academia.edu termite bispectrum paper, both citing the same 600 dB per meter figure).

What 600 dB per meter means in practice: a sound that travels 10 cm through soil loses about 60 dB, which is roughly the difference between a conversation and a whisper. A sound that travels 50 cm loses about 300 dB, which is more than the entire dynamic range of any microphone. This is why Mankin measured a detection range of only 20 to 50 cm for a 100 to 300 mg larva, using a soil probe with an accelerometer pressed into the ground, and why a phone microphone in the air above the soil hears nothing at all.

The same paper contains the fact that makes the stem clip possible: "there is evidence that low frequency sounds (under 5 kHz) traveling through sandy soil can be detected over distances of 5 to 50 cm, and detectable sound transmission has been reported through plants and leaf mats for distances up to 8 m." The plant is a vastly better conductor than the soil. A contact sensor on the stem hears root feeding that an air microphone above the soil never will. This is the scientific justification for the stem clip module, and it is 28 years old.

## 3. Bick and the Insect Eavesdropper: the real version, and what it does and does not prove

Emily Bick, Assistant Professor of Entomology and Extension Specialist, University of Wisconsin-Madison. bicklab.com, ebick@wisc.edu.

The device: a piezoelectric contact microphone (a small brass disc) clipped or strapped onto the plant stem, connected to a Raspberry Pi that records and analyzes the vibration signal. The current version costs about 120 dollars: the Raspberry Pi costs 45 dollars, plus four contact microphones. Source: Farm Show magazine profile of Bick, quoting her directly.

The record, verified across multiple independent sources:

- Won first place at the 2023 Antlion Pit Competition at the Entomological Society of America national meeting, with student Dev Mehrotra. Nominated for the 2023 WARF Innovation Award. Source: UW-Madison Entomology department news, November 22, 2023.
- US patent filed, Bick sole inventor, through the Wisconsin Alumni Research Foundation (WARF). WARF funded development. A Mid-West Farm Report episode (2026) reports the patent has been received. Source: Mid-West Farm Report podcast transcript, podscan.fm, and the UW Extension slides (November 2023) marked "US Patent Submitted."
- Startup: BugBug, co-founded with Laurence Still in the UK, to commercialize the sensor. Source: Farmers Weekly (fwi.co.uk), 2026.
- Scale of testing: 27 pest species labeled, some with multiple life stages (northern, southern, and western corn rootworm, adults and juveniles separately), across 17 cropping systems, deployed at 30 sites in the US and four other countries, with two commercial contracts. Source: Mid-West Farm Report, February 8, 2026, and Farmers Weekly.
- Academic use: free for academic research use license. Source: Mid-West Farm Report.
- The rootworm result: "We injected soil with 2,000 corn rootworm eggs and when we dug up the plants, we could see plants that were fed on had more sounds in a replicated fashion than control plants that were not fed on." Source: Farmers Weekly.
- The bite counting claim: "I can tell you how many times this corn rootworm has been biting on the roots and whether an insecticide is changing the feeding behavior of the insect." Source: Farm Progress, "New tech listens to insects feeding on crop roots," 2026.
- The quote the team should use on stage: "No expert in the world can tell what a corn rootworm feeding underground sounds like. It is just not something we listen to. So, we had to figure out some clever ways to infer which sounds are corn rootworm sounds." Source: Farm Progress, 2026, quoting Bick directly. This is the best single sentence in the whole field for justifying why the problem is unsolved and why listening is the approach.

What Bick's work does NOT prove, and the team must be precise about this:

- The 27-species identification claim appears in press and podcast coverage, not in a peer-reviewed paper found by this research. The UW Entomology page (November 2023) says Bick "has created a machine-learning algorithm to detect and identify insect infestations in crops," but no peer-reviewed publication of the species classifier was located. The team must describe Bick's species ID as "reported in field testing, not yet peer-reviewed" and must not cite it as settled science.
- Bick's sensor is a contact piezoelectric microphone on the plant plus a Raspberry Pi. It is not a phone. The phone cannot replicate it, because the phone's microphones are air-coupled and the phone has no piezo input. The team's stem clip is an attempt to close that gap with a 3 dollar piezo disc wired to the phone, and it is a stretch goal, not the core product.
- Bick's lab is the obvious collaboration target after the hackathon. The team should say so on stage: "Dr. Bick's lab at Wisconsin is doing the real version of this with contact sensors. We built the phone tier. We would love to talk to her about validating it."

## 4. A-SPIDS and ASPID: the jar mode already exists, with a 37-hour dataset

Kadyrov, D., Sutin, A., Sedunov, N., Sedunov, A., and Salloum, H. (2024). Vibro-acoustic signatures of various insects in stored products. Sensors 24, 6736. doi 10.3390/s24206736. Stevens Institute of Technology, STAR Center. Funded by the US Department of Homeland Security, Science and Technology, grant 18STCBT00001.

Kadyrov, D., and Sutin, A. (2026). Acoustic detection of insects in stored products in the presence of strong ambient noise. Sensors 26, 1511. doi 10.3390/s26051511. Published February 27, 2026.

What A-SPIDS is: a sound-insulated container for product samples with a built-in internal array of piezoelectric sensors and external electret microphones to record outside noise. It detects stored product insect infestations non-destructively. The species tested are Callosobruchus maculatus (cowpea beetle), Tribolium confusum (confused flour beetle), and Tenebrio molitor (mealworm, the larva). The materials tested are oatmeal, rice, wheat, and corn products.

Numbers the team should quote:

- The NSPA (Normalized Signal Pulse Amplitude) detection metric was optimized to the 1565 Hz to 6000 Hz frequency band. Insect signals dominate ambient noise in this band. The team should use this band for its own impulse counter, and cite it.
- 99.4 percent detection accuracy at 80 dBA ambient noise.
- 100 percent detection with zero false alarms across the recorded dataset at noise levels exceeding 100 dBA, achieved by using the external microphone to identify and remove noise-generated impulses from the internal piezoelectric sensor recordings.
- Physical noise isolation achieved an average attenuation of 45 dB above 2000 Hz.
- NSPA reached 70 dB for T. molitor in corn flakes. Insect signals were lower in flour. The substrate matters; the team should test its jar in grain, not flour.

The ASPID dataset (Acoustic Stored Product Insect Dataset) is public on Kaggle as the "A-SPIDS Stored Product Insect Dataset," with access code on GitHub ("Stored Product Insect Database," version 0.1). At publication it contained almost 37 hours of recordings of different insect-material pairings, including control recordings of clean materials without insects, recorded in silence and with ambient and simulated noise. This is the dataset the team should validate against. It is roughly 100 times larger than BugByte.

What this means for BiteCount: the jar mode is a reimplementation of A-SPIDS on a phone air microphone in a towel-lined box, instead of piezo sensors in an engineered insulated container. That is an honest and defensible position, but only if the team says it. The team's contribution is the phone tier (zero marginal hardware, no dedicated instrument) and the decision layer (the spray card, the map), not the detection idea. The team must report the gap between its phone air-mic results and the A-SPIDS piezo results, not hide it.

## 5. BugByte: the only public stored-product pest sound library, and it is tiny

Bug Bytes sound library: stored product insect pest sounds. USDA Agricultural Research Service, Center for Medical, Agricultural, and Veterinary Entomology. Archived at data.nal.usda.gov, dataset last updated November 21, 2025. Catalog entry at catalog.data.gov.

Contents, per the A-SPIDS 2026 paper: "BugBytes features 95 recordings of insects in different environments totaling approximately 23 minutes, with less than 15 percent pertaining to stored product insects." The 2025 review in the International Food Research Journal (32(2): 379 to 399) states: "The BugByte sound library is the only publicly available dataset of insect sounds with recordings of stored product pests' movement and feeding sounds." That statement was true when written; ASPID (2024, 2026) now supersedes it as the larger resource, but BugByte remains the only USDA library.

The team should use BugByte as a secondary validation set and ASPID as the primary one. The team should never train a model on BugByte alone and report accuracy, because 23 minutes across 95 recordings is too small to split honestly.

## 6. Wingbeats: the species ID that works, and its limits

The Wingbeats dataset: 279,566 audio samples of mosquito wingbeat sounds across six species: Aedes aegypti (85,553), Aedes albopictus (20,231), Anopheles arabiensis (19,297), Anopheles gambiae (49,471), Culex pipiens (30,415), Culex quinquefasciatus (74,599). Each sample is 0.625 seconds at 8 kHz sample rate. Source: Kaggle, kaggle.com/datasets/potamitis/wingbeats (Potamitis). Also in the UCR time series archive as MosquitoSound. Origin: Fanioudakis et al. 2018; Potamitis 2018; low-cost insect sensor work at TEI Crete.

Published accuracies on Wingbeats, all from peer-reviewed or journal sources:

- WbNet (ResNet plus self-attention), Wei et al. 2022, Scientific Reports 12:10334, doi 10.1038/s41598-022-14372-x: 89.9 percent on Wingbeats, 98.9 percent on ABUZZ. Code at github.com/xutong30/WbNet-ResNet-Atten.
- ResNet-9, 1D convolution on raw audio, Szekeres et al. 2023: 95.37 percent average accuracy, outperforming DenseNet121 and WbNet.
- GFCC plus MLP: 93.82 percent.
- Log-Mel features: 96.71 percent.
- CNN with Residual Attention Network on mel spectrograms: 89.9 percent.
- BiLSTM with hybrid LPC-Mel features and ensemble learning, 2025, Jurnal Teknik Informatika (JUTIF) 6(4), doi 10.52436/1.jutif.2025.6.4.4922: 96.85 percent accuracy, 95.03 percent F1 score.
- CNN on image-transformed wingbeat features, Luna-Gonzalez et al., IOS Press: 90.75 percent.

UPDATE Nov 13, 10pm CT: our own classifier is now trained and measured. The number that goes on stage is OUR number: 73.9 percent ensemble accuracy on HumBugDB (6-class, grouped by recording, n=3,452 test windows). The published 89 to 97 percent range is laboratory data on the Wingbeats opto-acoustic dataset, not our model, and must never be presented as our number. The range is real and well replicated across at least seven independent papers, and it stays in this report as literature context only.

The caveat that makes the team sound expert: Augustin et al. 2026, HUN-REN Centre for Ecological Research, ELTE University Budapest, University of Szeged. "Environmental and biological drivers of acoustic variability in mosquitoes: implications for AI-based species recognition." A study of 10 Hungarian mosquito species found that temperature and sex significantly alter wingbeat frequencies. Females have lower frequencies than males across species. Higher temperatures generally produce higher frequencies, but the temperature response differs by species, so no single temperature correction formula works for all species. The authors' conclusion: "We cannot ignore intra-specific and intra-individual variability for AI-based acoustic classification." The team's answer: report accuracy on the dataset, label the live demo as a pipeline proof, and name temperature and sex as the known confounders.

Related datasets the team should know about:

- ABUZZ: Mukundarajan et al., 20 mosquito species across four genera, on Dryad, doi 10.5061/dryad.98d7s. Wei et al. reached 98.9 percent on ABUZZ.
- HumBugDB: Oxford HumBug project, large-scale acoustic mosquito dataset of wild-captured flight tones.
- InsectSound (UCR archive): 50,000 one-second segments at 16 kHz, 10 classes, four mosquito species split by sex plus housefly and fruit fly.
- FruitFlies: 34,518 recordings, three fruit fly species.
- InsectSet32, InsectSet47, InsectSet66: acoustic identification datasets for Orthoptera and Cicadidae (crickets, katydids, cicadas), on Zenodo.
- InsectSound1000: recorded in a 620 kg spring-suspended double-wall chamber with 50 dB attenuation above 100 Hz. The chamber exists because insect sounds are quiet and ambient noise is the enemy. This is the professional version of the team's towel-lined box.

## 7. HumBug: the phone mosquito app already exists

Sinka, M. E., Zilli, D., Li, Y., Kiskin, I., Kirkham, D., Rafique, W., Wang, L., Chan, H., Gutteridge, B., Herreros-Moya, E., Portwood, H., Roberts, S., and Willis, K. J. (2021). HumBug: an acoustic mosquito monitoring tool for use on budget smartphones. Methods in Ecology and Evolution, June 2021. doi 10.1111/2041-210X.13663. Oxford Long-Term Ecology Lab, humbug.ox.ac.uk.

What it is: a system that turns any Android smartphone into a mosquito sensor. The MozzWear app records mosquito flight tones using the phone's built-in microphone, uploads the recording with time and location to a central server, and a suite of algorithms identifies the species. Deployed with an adapted bednet (HumBug Net) in the field, including on budget Itel A-16 Plus phones in Tanzania. The project ran 2020 to 2024.

The team's wingbeat mode is, in substance, a HumBug reimplementation on an iPhone with a live on-device classifier. The team must name HumBug on slide one of the wingbeat section. The honest novelty is: on-device classification instead of server upload, the fusion with the jar mode and the decision layer in one app, and the greenhouse management framing. The team must not claim to have invented phone-based mosquito identification.

HumBug's own caveat, from the paper: "Budget smartphones can support distributed acoustic monitoring, but microphone variation, ambient noise, and overlapping flight tones constrain taxonomic certainty. Acoustic frequency can vary with temperature, sex, physiological condition, flight behaviour, recording geometry, and hardware, while unrelated insects may generate overlapping signal structures." Every one of those caveats applies to BiteCount too.

## 8. Other prior art the team must name

- Potamitis, I., Ganchev, T., and Fakotakis, N. (2006). Automatic acoustic identification of insects inspired by the speaker recognition paradigm. INTERSPEECH 2006, Pittsburgh. Exceeded 99 percent recognition accuracy at family and subfamily level, 94 percent at species level out of 105 cricket species, using the Singing Insects of North America (SINA) database. This is the earliest strong proof that tonal insect sounds (stridulation) are species specific. It supports the wingbeat mode's physics and has nothing to do with feeding crunches.
- US Patent 12,279,605, issued April 22, 2025. Apparatus and method for the detection of wood boring pests. A smartphone-based apparatus with a needle-coupled piezoelectric microphone inserted into the tree, plus a trained deep learning model, to detect red palm weevil larvae inside palm bark. The patent figure explicitly shows a smartphone-based embodiment. This is the closest prior art to the stem clip idea, and it is patented. The team's stem clip is a different sensor (surface clip, not inserted needle) on a different host (greenhouse plant, not palm tree), but the team should know the patent exists.
- Mankin et al. wood-boring beetle work (Florida Entomologist 91: 241): 3 to 10 ms sound impulses from larval feeding and locomotion, in trains separated by under 500 ms, with "bursts" of 6 to 200 impulses occurring frequently when larvae are present and rarely when absent. Incorporating bursts significantly improved discrimination from background noise. The team should use burst structure (trains of impulses, not isolated impulses) as its detection criterion in the jar mode. A single impulse is noise; a burst is an insect.
- BuzzGuard (2025, Assumption College of Davao capstone): ESP32 plus INMP441 I2S microphone, wingbeat frequency detection 200 to 800 Hz, Flutter mobile app, essential oil diffuser triggered after 3 consecutive detections. A student project, not a product, but proof that the wingbeat-plus-app pattern is a known capstone idea.
- Shuman et al. 1993 and Mankin et al. 1997, 1999: early acoustic detection of insects in grain samples, cited throughout the Mankin literature. The grain acoustic detection lineage goes back to the early 1990s.

## 9. The economics: what the decision card is worth

Corn rootworm:

- About 2 billion dollars per year in yield losses to corn in the United States, plus about 1 billion dollars per year invested in control. Source: Tabashnik, B. E., and Carriere, Y. (2025). Rootworm resistance to Bt associated with increased injury to corn pyramids combining Bt proteins and RNA interference. Proceedings of the National Academy of Sciences 122(38). doi 10.1073/pnas.2518683122. Analysis of 998 data values from 2005 to 2023 across 12 published field studies. Quote from Tabashnik: "For each of the past two years, rootworms have caused about 2 billion dollars in yield losses to corn in the US, and there is another billion dollars that is being invested yearly to control them."
- Confirmed by Aaron Gassmann, Iowa State University entomologist, June 2026 (Farm Progress): "double that to 2 billion dollars. New data shows this is the annual dollar loss that corn rootworm inflicts on US corn acres."
- 15 to 17 percent yield loss for every corn root node pruned by corn rootworm. Loss of two root nodes is 30 to 35 percent yield loss. Source: University of Illinois and University of Wisconsin research, reported by Farm Progress, June 2026. Also: up to 45 percent yield loss under heavy pressure (Seed World, Syngenta).
- Economic injury level: 0.25 on the Iowa State University 0 to 3 Node Injury Scale. Source: University of Nebraska-Lincoln CropWatch.
- Bt resistance is field-evolved and growing. Tabashnik and Carriere 2025 found resistance to Bt proteins is associated with increased root injury even on pyramids combining Bt proteins and RNAi. This is why monitoring matters more now than it did ten years ago: the traits are failing, so farmers need to know what is actually in the field.
- Corn rootworm insecticide is used in the greatest volume of any agricultural insecticide in the United States. Source: IPM training documentation (1training.org). The "spray only the right thing" pitch lands hardest on this pest.

Greenhouse pests:

- Pests are responsible for approximately 15 to 30 percent of potential yield losses in protected vegetable production, even under advanced climate control systems. Source: Climate-driven pest and disease dynamics in greenhouse vegetables: a review. Horticulturae 2026, 12, 415. doi 10.3390/horticulturae12040415. Published March 27, 2026.
- Whitefly infestations impair crop yields by up to 30 percent in extreme cases. Spider mite infestations led to a 25 percent reduction in cucumber yields in greenhouse settings (2022 study). Aphid populations can increase up to 15-fold in greenhouse environments compared to outdoor conditions. Source: Journal of Advances in Biology and Biotechnology review of greenhouse pest management, 2024.
- Global crop loss to pests is 20 to 40 percent per year (Oerke 2006). The US floriculture and nursery business, which relies mainly on greenhouse production, is worth nearly 14 billion dollars per year (USDA 2020). Pest management expenses in that industry range from 5 to 20 percent of overall production costs (Pimentel 2009).
- Greenhouse scouting baseline: about 20 minutes per week per 1,000 square feet indoors, once weekly, using yellow sticky traps 2 to 3 feet above the canopy for thrips and whitefly, blue traps for thrips alone, and a raw potato slice on the medium for fungus gnat larvae. Source: Green Methods, "Pest scouting: a practical guide for greenhouse growers." This is the incumbent method BiteCount competes with. It is cheap, manual, and weekly. BiteCount's pitch is continuous monitoring, not cheaper monitoring.

The value of scouting-based decisions over calendar spraying:

- Florida vegetable growers: replacing automatic spray schedules with as-needed treatments based on scouting reports saved 62 percent of growers an average of 95 dollars per acre. The remaining 38 percent reported that monitoring costs equaled pesticide savings. All growers did at least as well economically as with scheduled applications. Source: IPM training documentation, grower example 1.
- Lettuce: twice-weekly scouting programs reduce insecticide applications by 25 to 40 percent compared to calendar spray programs, with no loss in marketable yield. Threshold-based programs reduce total pest control expenditure by roughly 30 to 40 percent compared to prophylactic approaches. Scouting labor costs typically 25 to 40 dollars per hectare per week. Source: University of California Statewide IPM Program, via Wikifarmer pest monitoring review.
- Onion thrips: typical season-long insecticide programs range from 188 to 326 dollars per acre. Source: Greenway et al. 2024, Journal of Extension 62(3), article 21.
- Pear orchards: over 10 insecticide sprays per season at a cost of 2,500 dollars per acre, while failing to prevent pear psylla damage. Source: SARE project WRGR23-004 final report, citing DuPont et al. 2021.

The team's decision card must use these published figures as the basis for its dollar math, labeled as "illustrative, from published IPM savings data," never as measured savings from the team's own deployment. The team has no field deployment and no measured savings. Any dollar figure on the decision card is a projection, and the slide must say so.

## 10. The Plant 2 fit: honest assessment

The challenge prompt for Plant Challenge 2: "How can greenhouse climate, control, weather, plant measurements, and/or RGB-D imagery be used to predict crop performance and provide decision-ready information for greenhouse management?"

Audio is not in the prompt's data list. The team's entry adds a sensing layer the prompt does not name. This is the central structural weakness of the entry, and the team must address it head on, not bury it.

The honest case for the fit:

- The track mission says "uses plant and environmental data to detect crop stress or predict crop performance." Pest feeding is a plant stressor. Acoustic activity is plant data in the broad sense: it is a measurement of the plant's condition (being eaten) and the pest's activity.
- Pests cause 15 to 30 percent of potential yield losses in protected vegetable production. Any crop performance forecast that ignores pest pressure is missing the largest controllable loss factor. A forecaster that includes pest activity as an input is a better forecaster.
- Greenhouses are the one agricultural environment where acoustic monitoring is physically practical: enclosed, no wind, short distances, and the grower is already walking the rows weekly with a scouting routine that acoustic monitoring can augment.
- The decision output ("spray this zone, skip that zone, release biocontrol here") is exactly the "decision-ready information for greenhouse management" the prompt asks for.

The honest case against the fit:

- The prompt's data list is climate, control, weather, plant measurements, and RGB-D. A judge who reads the prompt strictly will ask where the climate model and the RGB-D data are.
- The organizer-provided data for Plant 2 is greenhouse climate, control, weather, plant measurements, and RGB-D. If the team's entry does not use the organizer data, it is not answering the challenge as posed. The team MUST build the performance forecaster on the organizer data and treat the acoustic layer as an additional input, not as a replacement for the assignment.
- The minimum viable Plant 2 entry is: a forecaster trained on organizer data that predicts crop performance, with an ablation showing what pest activity data adds. If the acoustic layer is the whole entry and the forecaster is a mockup, the entry is off-prompt and will be scored as such.

The team's line on stage: "The prompt asks how to predict greenhouse crop performance. We built the forecaster on your data, and then we asked what it was missing. It was missing the pests. Pest pressure causes 15 to 30 percent of yield loss in greenhouses, and no sensor in the standard greenhouse stack measures it. So we added ears."

## 11. What the team actually adds (the honest novelty statement)

Name the prior art first, then state the addition. In that order, always.

- A-SPIDS built the jar. HumBug built the phone mosquito app. Bick built the contact sensor. Mankin set the limits. The team builds the phone tier that combines all three listening modes in one app, plus the greenhouse decision layer, plus the performance forecaster that ties pest activity to crop performance on organizer data.
- The specific technical additions: (a) NSPA-style impulse detection running on a phone air microphone instead of a piezo array, with the phone-vs-piezo performance gap measured and reported; (b) a wingbeat classifier running on-device instead of on a server; (c) a burst-structure detection criterion (trains of impulses, per Mankin) instead of raw impulse counting; (d) the disagreement rule: when the acoustic signal is ambiguous, the card says "uncertain, scout this zone" instead of inventing a confident answer; (e) the forecaster ablation that measures what pest activity adds to a climate-only performance prediction.
- The specific product addition: no prior system puts activity counting, wingbeat ID, and a spray decision in one phone app aimed at a greenhouse grower. A-SPIDS is a lab instrument. HumBug is a public health tool. Bick's device is a research sensor. BiteCount is the grower-facing triage tool. That positioning is defensible if the team says it plainly and does not claim to have invented any single component.

## 12. Full source list

Primary papers and datasets:

1. Mankin et al. 2000. J. Econ. Entomol. 93(4): 1173-1182. USDA ARS full text: ars.usda.gov publications archive, jeev93p1173.pdf.
2. Mankin et al. 1998. Methods for acoustic detection of insect pests in soil. Proc. Soil Science Society of America Agroacoustics Symposium 3, pp. 3-8. USDA ARS, agroacoust3pp3-8.html.
3. Mankin, Lapointe, Franqui 2001. J. Econ. Entomol. 94(4): 853-859. USDA ARS, eev94p853.pdf.
4. Mankin et al. Wood-boring beetle larvae temporal and spectral features. Florida Entomologist 91: 241. USDA ARS, Mankinetalfe91p241.pdf.
5. Kadyrov et al. 2024. Sensors 24, 6736. doi 10.3390/s24206736. PMC11511369.
6. Kadyrov and Sutin 2026. Sensors 26, 1511. doi 10.3390/s26051511.
7. Wei et al. 2022. Scientific Reports 12:10334. doi 10.1038/s41598-022-14372-x. WbNet code: github.com/xutong30/WbNet-ResNet-Atten.
8. Sinka et al. 2021. Methods in Ecology and Evolution. doi 10.1111/2041-210X.13663. humbug.ox.ac.uk.
9. Potamitis, Ganchev, Fakotakis 2006. INTERSPEECH 2006. isca-archive.org.
10. Tabashnik and Carriere 2025. PNAS 122(38). doi 10.1073/pnas.2518683122.
11. Augustin et al. 2026. Environmental and biological drivers of acoustic variability in mosquitoes. HUN-REN Centre for Ecological Research.
12. BiLSTM mosquito classification 2025. JUTIF 6(4). doi 10.52436/1.jutif.2025.6.4.4922.
13. Climate-driven pest and disease dynamics in greenhouse vegetables. Horticulturae 2026, 12, 415. doi 10.3390/horticulturae12040415.
14. Ensuring food security: strategies for insect pest detection in storage. Int. Food Research J. 2025, 32(2): 379-399.
15. US Patent 12,279,605, issued April 22, 2025. Apparatus and method for the detection of wood boring pests.

Datasets:

16. Wingbeats, Kaggle: kaggle.com/datasets/potamitis/wingbeats. 279,566 samples, 6 species, 0.625 s at 8 kHz.
17. ABUZZ, Dryad: doi 10.5061/dryad.98d7s. 20 mosquito species.
18. ASPID, Kaggle: A-SPIDS Stored Product Insect Dataset. About 37 hours. GitHub: Stored Product Insect Database v0.1.
19. BugBytes, USDA ARS: data.nal.usda.gov, dataset bug-bytes-sound-library-stored-product-insect-pest-sounds. 95 recordings, about 23 minutes.
20. HumBugDB, Oxford: humbug.ox.ac.uk.
21. InsectSound, InsectSet32/47/66, SINA, InsectSound1000: UCR time series archive and Zenodo.

Press and extension sources (cite as press, not as peer-reviewed science):

22. Farm Progress, June 18, 2026. "2 billion reasons to battle corn rootworm." Gassmann quote, 15 to 17 percent per node.
23. Farm Progress, 2026. "New tech listens to insects feeding on crop roots." Bick quotes, including "no expert in the world can tell what a corn rootworm feeding underground sounds like."
24. Mid-West Farm Report, February 8, 2026. "Acoustic agriculture: a new frontier in pest management." Bick interview, 27 species, patent, WARF.
25. Farmers Weekly (fwi.co.uk), 2026. "How odour, sound and vibrations can control crop pests." Bick lab, BugBug startup, 2,000 egg experiment.
26. Farm Show magazine. Bick profile, 120 dollar device cost, Raspberry Pi 45 dollars.
27. UW-Madison Entomology, November 22, 2023. Antlion Pit win, WARF Innovation Award nomination.
28. University of Nebraska-Lincoln CropWatch. Corn rootworm management, 2.0 billion dollars, Node Injury Scale 0.25.
29. Greenway et al. 2024. Journal of Extension 62(3), article 21. Onion IPM, 188 to 326 dollars per acre.
30. SARE project WRGR23-004 final report. Pear orchards, 10-plus sprays, 2,500 dollars per acre.
31. Green Methods. "Pest scouting: a practical guide for greenhouse growers." 20 minutes per week per 1,000 square feet.
32. University of California Statewide IPM Program, via Wikifarmer. Lettuce scouting, 25 to 40 percent fewer sprays, 30 to 40 percent lower spend.
