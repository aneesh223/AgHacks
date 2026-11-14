# BiteCount judge attack list: every hard question, with the pre-written honest answer

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026. Plant Track, Challenge 2.

How to use this document: rehearse out loud. The judge asks the question in the attack line. The team answers with the answer line, in their own words, hitting the facts in bold. The trap line is what the team must NOT say. If the team does not know an answer, the correct response is "We do not know yet, and here is how we would find out." Never invent a number on stage.

No em dashes are used anywhere in this file.

## Category A: the science attacks (Mankin, species ID, physics)

### A1. "Mankin showed in 2000 that you cannot tell species apart by feeding sound. Your whole idea is 26 years old and already disproven."

Answer: "Mankin 2000 is the paper our whole design is built around, and we agree with it. The exact quote is that insects of similarly sized species could not be distinguished easily from each other, because feeding sounds are broadband impulses with no species signature. That is why our jar mode never claims species ID. It counts feeding activity per minute. The species ID in our app comes only from wingbeats, which are tonal, and tonal signals are a different physics. Mankin was writing about feeding crunches. We do not claim to beat Mankin. We built inside his limit."

Trap: do not say "modern ML can do what Mankin could not." No peer-reviewed paper has shown species ID from broadband feeding sound for similarly sized species. Bick's contact-sensor work claims progress but is not peer-reviewed. If the judge presses, say: "If someone shows peer-reviewed species ID from feeding sound, we will update our claim. As of today, the peer-reviewed literature says activity counting, not species ID."

### A2. "Bick already built this. She has a patent, a startup, and 27 species. What did two freshmen add?"

Answer: "Dr. Bick built the real version, and we name her first. Her Insect Eavesdropper is a contact piezoelectric microphone on the plant plus a Raspberry Pi, about 120 dollars, patented through WARF, with a startup called BugBug. It is a research instrument. We built the phone tier. Our jar mode runs on a phone microphone with zero additional hardware. Our wingbeat classifier runs on the phone instead of a server. And we built the grower-facing decision layer, the spray card and the map, which none of the research systems have. We are not competing with Dr. Bick. We are building the layer below her instrument, the triage screen that tells a grower which plants are worth putting her sensor on. We would love to talk to her lab about validating it."

Trap: do not say "our phone is better than her sensor." It is not. Her contact sensor hears root feeding the phone cannot hear. Do not say "we did not know about Bick." The team knows, and says so first.

### A3. "Your phone cannot hear through soil. Soil attenuates sound at 600 dB per meter. Your whole pitch is physically impossible."

Answer: "Correct, and we say that on our honesty slide. Soil attenuation is about 600 dB per meter, from Mankin 1998, versus 0.008 dB per meter in air. A phone microphone in the air above soil hears nothing from underground. That is why we have three modes and only one of them touches soil. The jar mode listens inside a jar, not through soil. The wingbeat mode listens in air. The stem clip is the only mode that reaches underground pests, and it works because the plant carries vibration up to 8 meters, also from Mankin 1998. The plant is the wire. The phone is the listener at the end of the wire."

Trap: do not say "our app hears rootworms." The app hears vibrations through the plant stem via a contact sensor, and only if the stem clip module is built. If the stem clip is cut, the team must say on stage: "We do not hear underground pests in this build. That is the next module."

### A4. "A crunch is a crunch. How do you know the impulses you count are insects and not the building settling, or the fan, or someone bumping the table?"

Answer: "Three defenses. First, the frequency band: A-SPIDS showed insect signals dominate ambient noise in the 1565 to 6000 Hz band, so we count impulses only in that band. Building vibration and fan noise live below it. Second, burst structure: Mankin showed that real larval feeding comes in trains of impulses separated by under 500 ms, with bursts of 6 to 200 impulses. A single impulse is noise. A burst is an insect. We count bursts, not impulses. Third, the control jar: an identical jar with no insects sits next to the infested jar, and if the control jar counts impulses, we know our threshold is wrong and we say so. The control is on screen the whole time."

Trap: do not claim zero false positives on the phone. A-SPIDS achieved zero false alarms with piezo sensors in an engineered chamber and an external noise-cancellation microphone. The phone in a towel box will have false positives. Report the measured false positive rate on the control jar.

### A5. "Insects are not active all the time. Mankin said activity is highly variable. Your counter will read zero half the time even when the jar is infested."

Answer: "That is true and it is the biggest operational limitation of the jar mode. Mankin 2000 says insect activity was highly variable among individuals and species. Our answer is time: we report impulses per minute over a 10-minute window, not a snapshot, and we report the range across windows. A zero in one minute is not a clean bill of health, and the card says 'no activity detected in this window, recheck in one hour' instead of 'no insects.' The honest output is a rate with a confidence interval, not a yes or no."

Trap: do not present a single 30-second demo count as a reliable measurement. The demo shows the counter working. The validation slide shows the rate over time with error bars.

### A6. "Your wingbeat accuracy of 89 to 97 percent is from lab recordings. In a real greenhouse with fans running, what is your accuracy?"

Answer: "Our measured number is 73.9 percent ensemble accuracy on HumBugDB, 6 species, grouped by recording, n=3,452 test windows. The 89 to 97 percent range you are quoting is published laboratory data on the Wingbeats opto-acoustic dataset, not our model, and we do not present it as ours. We have not measured accuracy in a real greenhouse with fans running, because we do not have a greenhouse. Two published caveats apply. Augustin et al. 2026 showed that temperature and sex change wingbeat frequency, and that no single temperature correction works for all species. The HumBug team showed that microphone variation, ambient noise, and overlapping flight tones constrain taxonomic certainty in the field. Our live demo is a pipeline proof: a recording played through a speaker, classified by the phone. It proves the classifier runs on the phone. It does not prove field accuracy. The field number is the next experiment, and it needs a greenhouse."

Trap: do not present the speaker-playback demo as a field test. Label it on stage: "This is a pipeline proof on a played-back recording, not a field recording."

## Category B: the prior art attacks

### B1. "A-SPIDS already does your jar mode, with 100 percent detection and zero false alarms, published in 2026. You rebuilt it worse, on a phone."

Answer: "Yes. A-SPIDS, from Stevens Institute, published in Sensors in 2024 and 2026, detects stored product insects with piezo sensors in an insulated container, 100 percent detection and zero false alarms at over 100 dBA ambient noise. It is the best system in the field and we cite it. Our jar mode is the same detection idea on a phone air microphone in a towel-lined box. It is worse, and we measure how much worse. That gap is the result. If the phone gets within 10 points of A-SPIDS on detection rate, the phone tier is worth building, because it costs nothing and A-SPIDS is a dedicated instrument. If the gap is 40 points, the phone tier is not worth building for this use case, and we will say that too. The experiment is the point."

Trap: do not hide the A-SPIDS comparison. Put it on the validation slide: A-SPIDS piezo result next to the phone result, same dataset, same metric.

### B2. "HumBug already built a phone mosquito app in 2021. Your wingbeat mode is a five-year-old idea."

Answer: "HumBug, from Oxford, published in Methods in Ecology and Evolution in 2021, turns a budget Android phone into a mosquito sensor with the MozzWear app. It is the direct prior art for our wingbeat mode and we name it first. The differences: HumBug uploads recordings to a server for classification. Our classifier runs on the phone, on-device, with no upload and no latency. HumBug is a public health surveillance tool for malaria vectors. Our wingbeat mode is one module in a greenhouse pest management app, fused with the jar mode and the decision layer. The wingbeat classifier itself is not novel. The system around it is."

Trap: do not claim the team invented phone-based mosquito ID. Do not claim on-device classification is a breakthrough; it is an engineering choice with a real benefit (works offline, no data cost, instant result).

### B3. "BugByte is 23 minutes of audio. You cannot train anything on that. Your jar model has no data."

Answer: "BugByte is 95 recordings totaling about 23 minutes, and less than 15 percent is stored product insects. You are right, it is too small to train on. That is why our primary dataset is ASPID, the A-SPIDS dataset on Kaggle, which has almost 37 hours of recordings across three species and four materials, including control recordings of clean material. We use BugByte as a secondary validation set only. And we collect our own data: the mealworm jar recordings from Friday night are our own labeled dataset, with the control jar as the negative class. The n for each dataset is on the validation slide."

Trap: do not say "we trained on BugByte." Do not report an accuracy number from a dataset too small to split.

### B4. "There is a 2025 patent on smartphone-based pest detection with a piezo needle. Your stem clip may infringe it."

Answer: "US Patent 12,279,605, issued April 2025, covers a smartphone-based apparatus with a needle-coupled piezoelectric microphone inserted into a tree to detect red palm weevil larvae. We know about it. Our stem clip is a surface-mounted piezo disc clipped to the outside of a greenhouse plant stem, not a needle inserted into a tree. Different sensor geometry, different host, different pest. We are not lawyers and we are not making a freedom-to-operate claim on stage. This is a hackathon prototype, not a product, and any commercial version would need a patent review. We flag it here because the judge asked, and because knowing the patent landscape is part of doing the research."

Trap: do not dismiss the patent question. Do not claim the team did a freedom-to-operate analysis. They did not.

### B5. "Potamitis got 94 percent species ID on crickets in 2006. Insect acoustic ID is a solved problem. What is new here?"

Answer: "Potamitis 2006 got 94 percent at species level on 105 cricket species, and over 99 percent at family level. Crickets stridulate, which is a tonal signal, and tonal signals are classifiable. That result is 20 years old and it supports our wingbeat mode. It has nothing to do with feeding sounds, which are broadband and not species specific. The unsolved problem is not tonal ID. It is cheap, deployable, multi-modal pest monitoring with a decision layer. Nobody has put activity counting, wingbeat ID, and a spray decision in one phone app for a greenhouse grower. That is the gap we are filling."

Trap: do not confuse tonal and broadband signals. If the team mixes them up on stage, the judge will catch it immediately.

## Category C: the demo attacks

### C1. "Your demo insects are mealworms from a pet store. Mealworms are not crop pests. You proved nothing about agriculture."

Answer: "Mealworms are Tenebrio molitor larvae, and they are a real stored product pest. They are one of the three species in the A-SPIDS dataset, tested in oatmeal, rice, wheat, and corn. They are also the only live insect we can buy in Champaign on a Friday night in November. We label them honestly: the demo shows that the phone counts feeding activity from a real stored product pest in grain. It does not show that the phone detects corn rootworm, or whitefly, or thrips. The greenhouse pests are the next validation. The mealworm is the proof that the sensor and the algorithm work on a real insect eating real grain."

Trap: do not call the mealworm a "crop pest" without qualification. Say "stored product pest, and the species in the A-SPIDS dataset." Do not imply the mealworm result transfers to rootworm.

### C2. "You played a mosquito recording through a speaker. That is not detection. That is a tape recorder."

Answer: "Correct. The wingbeat demo is a pipeline proof, and we label it that way on stage. A Wingbeats recording plays through a speaker, the phone microphone captures it, the on-device classifier names the species. What it proves: the classifier runs on the phone in real time, and the phone microphone is good enough to capture a wingbeat tone through air. What it does not prove: that the phone can detect a live mosquito in a greenhouse. There are no live mosquitoes in Champaign in November, and we are not going to fake one. The field test is the next experiment."

Trap: do not let the audience think the phone heard a live mosquito. Say "played-back recording" out loud, on stage, before the demo runs.

### C3. "Your quiet box is a towel in a cardboard box. A-SPIDS used a 620 kg engineered chamber. Your noise isolation is a joke."

Answer: "Our box is a towel-lined cardboard box. A-SPIDS used a sound-insulated container with 45 dB attenuation above 2000 Hz, and the InsectSound1000 team used a 620 kg spring-suspended double-wall chamber with 50 dB attenuation. Our box is worse, and we know it. The question is whether it is good enough for the phone to count impulses in the 1565 to 6000 Hz band, and the control jar tells us. If the control jar reads zero while the infested jar counts, the box is good enough for this demo. The box is not the product. The product is the algorithm. The box is the cheapest way to prove the algorithm works."

Trap: do not claim the towel box achieves a specific dB of attenuation. The team did not measure it. Say "unmeasured, adequate for this demo, not a product claim."

### C4. "Your insects might go quiet on stage. What happens then?"

Answer: "They might. Insect activity is highly variable, per Mankin 2000. We have three mitigations. First, we record backup clips of the jar counter working, and if the live insects go quiet, we play the backup and say so. Second, we run the demo on a 10-minute window, not a 30-second snapshot, so a quiet minute does not kill the demo. Third, the wingbeat mode and the forecaster do not depend on live insects, so the demo still works even if the jar goes silent. The backup video is pre-recorded and labeled as a recording, never presented as live."

Trap: do not present the backup video as live. Label it on screen: "Recorded Friday night, same jar, same phone."

### C5. "Your stem clip is a 3 dollar piezo disc wired to a phone with no headphone jack. How does that even connect?"

Answer: "That is the honest technical risk of the stem clip module, and it is why it is a stretch goal with a 2-hour time box. The iPhone 17 Pro Max has no 3.5 mm jack, so the piezo disc connects through a USB-C audio interface or a TRRS adapter with a microphone input. A piezo disc is high impedance, so it may need a small preamplifier for a clean signal. If we cannot get a clean signal in 2 hours, we cut the module and the demo still works on the jar and wingbeat modes. The stem clip is the bridge to underground pests, but it is not the core product, and we will not let it sink the weekend."

Trap: do not promise the stem clip will work. Present it as a stretch goal with a time box and a cut rule.

## Category D: the track fit attacks

### D1. "There is no pest challenge. Why is this in Plant 2? The prompt asks for climate, control, weather, plant measurements, and RGB-D. Where is your climate model? Where is your RGB-D?"

Answer: "You are right that there is no pest challenge, and we say that on our first slide. We are in Plant 2 because the greenhouse is the environment where acoustic monitoring is physically practical, and because pest pressure causes 15 to 30 percent of yield loss in protected vegetable production, which makes it the largest uncontrolled input to the crop performance forecast the prompt asks for. We built the forecaster on the organizer data: climate, control, weather, and plant measurements go in, predicted crop performance comes out. Then we measured what pest activity adds to that forecast with an ablation. The RGB-D data feeds the same trait pipeline as the forecaster. The acoustic layer is an additional input, not a replacement for the assignment. If the acoustic layer adds nothing to the forecast, the ablation will show that, and we will report it."

Trap: do not present the acoustic layer as the whole entry. If the forecaster is a mockup, cut the acoustic framing and build the forecaster first. A mockup forecaster plus a real acoustic demo is an off-prompt entry. A real forecaster plus a real acoustic demo is a Plant 2 entry with a novel input.

### D2. "You are forcing a pest idea into a greenhouse challenge. The organizers gave you greenhouse data and you brought a mosquito dataset."

Answer: "The mosquito dataset is for the wingbeat module, which is one of three listening modes, and it is the mode that proves tonal species ID works on a phone. The core of the Plant 2 entry is the jar mode and the forecaster, both grounded in the organizer greenhouse data and the ASPID stored product dataset. The wingbeat mode is the proof that the listening platform generalizes across insect sounds. If the judges think the wingbeat mode dilutes the Plant 2 entry, we will cut it from the pitch and lead with the jar and the forecaster. The entry stands without it."

Trap: do not defend the wingbeat mode as essential to Plant 2. It is not. It is a platform proof. Be willing to cut it from the pitch if the room pushes back.

### D3. "The greenhouse pests are whitefly, thrips, aphids, and spider mites. None of them chew loudly enough for your jar mode, and none of them have a useful wingbeat for your classifier. Your sensors do not match the pests."

Answer: "That is the sharpest criticism of this entry, and we have to answer it honestly. Whitefly, thrips, aphids, and spider mites are sap feeders. They do not chew, and their feeding vibrations are far weaker than a mealworm crunching grain. Our jar mode, validated on mealworms, does not transfer to sap feeders without new validation. The wingbeat mode works for mosquitoes and other flying insects with a strong tonal signal; whitefly wingbeats are weaker and higher frequency, and we have no whitefly wingbeat dataset. What our entry proves is the platform: the phone can count feeding activity and classify wingbeats. What it does not prove is that those specific signals exist for the specific greenhouse pests at a detectable level. That is the next experiment, and it needs a greenhouse with live whitefly. We flag it on the honesty slide as the biggest open question."

Trap: do not claim the mealworm result transfers to whitefly. Do not claim the mosquito wingbeat classifier works on whitefly. The team does not know, and the judge knows they do not know.

### D4. "Sticky traps cost 3 dollars and work. Your app is a solution in search of a problem."

Answer: "Sticky traps are the incumbent, and they are good. They cost 3 to 5 dollars each, they are the standard monitoring tool, and a trained scout can read them. They have three limits that acoustic monitoring addresses. First, they are weekly: a scout checks them once a week, so a pest outbreak has days to establish before anyone notices. Acoustic monitoring is continuous. Second, they are manual: scouting takes about 20 minutes per week per 1,000 square feet, and the grower has to walk every row. Third, they count dead insects on a card, not live activity. A sticky trap tells you what was flying last week. An acoustic sensor tells you what is feeding right now. We are not replacing sticky traps. We are adding a continuous layer on top of them. The grower still walks the rows, but now the app tells them which rows to walk first."

Trap: do not trash sticky traps. They are cheap, proven, and every grower uses them. Position acoustic monitoring as an augmentation, not a replacement.

## Category E: the economics and scalability attacks

### E1. "You claim the farmer saves money, but you have no field data. Your dollar figure is made up."

Answer: "Our dollar figures come from published IPM savings data, not from our own deployment, and the slide says so. Florida vegetable growers who replaced calendar spraying with scouting-based decisions saved an average of 95 dollars per acre. Lettuce programs using scouting cut insecticide applications by 25 to 40 percent with no yield loss. UC IPM estimates threshold-based programs cut total pest control spend by 30 to 40 percent. Our decision card applies those published savings rates to the greenhouse's spray costs. It is a projection, labeled as a projection, not a measured result. The measured result is the next experiment and it needs a season in a real greenhouse."

Trap: do not present a projected dollar saving as a measured saving. The words "illustrative projection from published IPM data" must appear on the decision card slide.

### E2. "Every greenhouse already has fans, heaters, and workers making noise. Your phone mic will hear the fan, not the insect."

Answer: "Greenhouse noise is a real problem and it is the reason our jar mode uses an enclosed box, not an open-air microphone. For the wingbeat mode in an open greenhouse, the fan noise is broadband and low frequency, mostly below 1 kHz, while mosquito wingbeats are tonal at 200 to 800 Hz with harmonics extending higher. There is overlap, and we have not measured the signal-to-noise ratio in a real greenhouse. A-SPIDS solved the equivalent problem with an external microphone that measures the ambient noise and subtracts its impulses from the internal sensor. Our phone has four microphones, and one of them can serve as the noise reference. That is a design idea, not a tested result, and we say so."

Trap: do not claim the greenhouse is quiet. It is not. The teammate explainer says "a greenhouse is enclosed and quiet, so microphones actually work there." That sentence is wrong and must be corrected. A greenhouse is enclosed and wind-free, which helps, but fans and HVAC are real noise sources. Correct the claim on stage.

### E3. "How does this scale? One phone per jar is not a product."

Answer: "The jar mode scales as a sampling tool, not as a per-plant sensor. The grower takes a grain sample, puts it in the jar, and gets an infestation reading in 10 minutes. That is the A-SPIDS workflow, and it scales to any grain handler with a phone. The wingbeat mode scales as a phone left in the greenhouse overnight, passively recording. The stem clip scales as a 3 dollar sensor per plant, which is the Bick model. The map scales because every phone is a listening post and the data aggregates in the cloud. The bottleneck is not hardware. It is validation: we need labeled recordings for each new pest and each new crop. That is the real scaling cost, and it is a data problem, not a hardware problem."

Trap: do not claim the product scales to "every farm tomorrow." The scaling story is: zero marginal hardware, but per-pest validation data is required. Say both halves.

### E4. "Who pays for this? A greenhouse grower is not going to buy an app from two freshmen."

Answer: "Nobody pays for a hackathon prototype, and we are not pitching a business. The deployment path is: first, a free triage tool for extension services and IPM scouts, who already walk greenhouses weekly and already count sticky traps. Second, a validation partnership with a research lab, Bick's lab at Wisconsin or the UIUC entomology group, to collect labeled greenhouse pest recordings. Third, if the validation holds, a commercial version. The hackathon deliverable is the prototype and the validation plan, not a revenue model. The judge who asks about revenue is asking the wrong question for a 36-hour build, and we will say that politely."

Trap: do not invent a pricing model. Do not claim a total addressable market number. The team has not done market research.

## Category F: the "why you" attacks

### F1. "You are two CS freshmen with no entomology background. Why should anyone believe your pest claims?"

Answer: "We are two CS freshmen, and we are not entomologists. That is why every claim in our pitch is cited to a primary source, and why we name the experts who did the real work: Mankin at USDA, Bick at Wisconsin, Sutin at Stevens, the HumBug team at Oxford. Our contribution is the software: the on-device classifier, the impulse counter, the decision layer, and the validation harness. We did not discover that insects make sounds. We built the phone tier for a field that already exists, and we validated it against the field's own datasets. If we got an entomology fact wrong, we want to hear about it, and the citations are on the slide so the judges can check us."

Trap: do not fake entomology expertise. Do not use a species name the team cannot pronounce. If the team does not know an entomology fact, say so.

### F2. "What did you actually build in 36 hours, and what did you download?"

Answer: "We built: the iOS or web app with live audio capture and spectrogram display, the impulse counter with the NSPA-style band filter and burst detection, the wingbeat classifier fine-tuned on the Wingbeats dataset and converted to run on-device, the decision card and pest map UI, the forecaster trained on organizer greenhouse data with the ablation, and the validation harness that produced every number on the validation slide. We downloaded: the Wingbeats dataset from Kaggle, the ASPID dataset from Kaggle, the BugByte library from USDA, and pretrained model weights as a starting point for the wingbeat classifier. The rules allow pretrained models and complementary public datasets. The code is ours. The data is public. The validation is ours."

Trap: do not claim the team trained a model from scratch if they fine-tuned a pretrained model. Say "fine-tuned from pretrained weights" if that is what happened. Do not claim the team collected the Wingbeats or ASPID data.

### F3. "What is the single most important thing you learned this weekend?"

Answer: "That the physics decides the product. We came in wanting to identify every pest by sound. The literature told us that feeding sounds cannot identify species, that soil eats sound, and that the phone cannot hear underground. So we redesigned around the physics: count what is countable, classify what is tonal, and use a contact sensor for what the air cannot carry. The product that survives contact with the literature is smaller than the product we imagined, but it is real. That is the lesson."

Trap: do not give a vague answer about teamwork or time management. The judge is testing whether the team learned the science. Answer with the science.
