# Honest assessment: what the piezo contact mic can and cannot hear

This file is the truth sheet for the piezo module. Every claim is labeled PROVED or COMPUTED. Read it before writing any slide or demo line about this sensor.

## The physics in one paragraph

Sound travels through soil very badly. Soil attenuates sound at about 600 dB per meter (PROVED, cited in the BiteCount research base). That means a feeding sound made 1 cm underground loses 6 dB, and a sound made 10 cm underground loses 60 dB, which is effectively gone. No air microphone, including the phone's, can hear an insect feeding underground. This is a hard physical limit, not an engineering problem.

The piezo contact mic does not beat this limit. It goes around it. The insect feeds on the root, the root vibrates, the vibration travels up the plant stem (a solid, which conducts vibration far better than soil), and the piezo disc clipped to the stem converts that vibration into a signal. The plant is the conductor. The soil is bypassed. This is the entire idea, and it is the idea Emily Bick's lab proved works.

## What it CAN hear

PROVED by Bick's published work (Mehrotra et al., bioRxiv 2024, doi 10.1101/2024.09.23.614472; Farm Progress June 2026; Grow Magazine, UW-Madison):

- Vibrations conducted through a plant stem from insects feeding on the plant, including insects feeding on roots below ground, when the sensor is clipped to the stem a few centimeters above the ground.
- Feeding activity of tobacco hornworm on tobacco, Colorado potato beetle on potato, European corn borer on corn, and northern corn rootworm on corn, in both lab and field settings.
- Differences in feeding patterns, frequency, and amplitude between insect species, in controlled lab conditions with a trained classifier.
- Presence vs absence of feeding: plants fed on by rootworms produced more sounds than control plants in a replicated fashion.
- Treatment effects: whether an insecticide changes feeding behavior, by comparing bite counts before and after treatment.
- Up to 96 percent accuracy for corn rootworm detection in the lab, and 95 percent accuracy from just 40 seconds of recording, per Bick's lab reports.
- 27 pest species labeled across 17 cropping systems, 30 field sites, 5 countries, as of early 2026.

PROVED by physics and by the DIY contact mic literature (EDN, Purdue AD23300 workshop, diy.org, and others):

- Taps, scratches, and mechanical impulses on any solid surface the disc is pressed against.
- Vibrations through wood, glass, metal, and plant stems, as long as the disc sits flat with no air gap.
- The sensor is nearly deaf to air sound, which makes it naturally noise-rejecting for room noise, voices, and music.

COMPUTED by us (see build-guide.md for the math):

- With the direct iPhone connection, the sensor passes frequencies above about 3 to 5 kHz. Feeding impulses are broadband bursts with energy in that band, so impulse counting survives the direct connection. Low-frequency content below 3 kHz is lost without a preamp.

## What it CANNOT hear

- It cannot hear through soil. The sensor hears vibrations that travel up the plant, not sound that travels through the soil. If an insect is in the soil but not touching the plant, the sensor hears nothing. Never say "the phone hears through soil" or "the sensor hears underground." The correct line is "the sensor hears vibrations that travel up the plant stem from the roots."
- It cannot identify pest species from feeding sound with this DIY build and no training data. Bick's team labeled 27 species, but that took months of controlled recordings, a proper preamp, and a trained classifier. We have 36 hours and no labeled recordings of our target insects. Our sensor counts activity (bites per minute, presence vs absence). It does not name species. Mankin 2000 (USDA) found that "insects of similarly sized species could not be distinguished easily from each other" by feeding sound. Bick's later work shows species differences exist in controlled conditions, but reproducing that in a weekend with a 3 dollar sensor is not a credible claim.
- It cannot hear nematodes. Bick states this directly: the method does not work for nematodes.
- It cannot hear insects that are not in mechanical contact with the plant. A flying insect near the plant is invisible to this sensor. That is what the wingbeat mode is for.
- It cannot hear at a distance. The sensor must be clipped to the plant, within centimeters of the feeding site for small insects. Bick clipped "a couple centimeters above the ground" for rootworm. A sensor on a stem 1 meter from the feeding site will hear nothing from a small insect.
- It cannot hear through an air gap. If the disc is not flat against the stem, the signal drops to near zero. Mounting quality is everything.

## What is UNVERIFIED for our specific build

- Whether our 3 dollar direct-connection build (no preamp) can detect mealworm root feeding in soil through a potted plant stem. Bick's results used a proper preamp and a 120 dollar device. Our build has a worse signal chain. Test 7 in the test protocol answers this. Until it runs, the mealworm-in-soil result is UNVERIFIED, and no slide or demo line should claim it.
- Whether the direct iPhone connection passes enough signal for reliable impulse counting on feeding-scale vibrations. The tap and scratch tests (Tests 2, 3, 4) will confirm or deny this. Taps and scratches are much louder than feeding, so passing those tests does not guarantee the mealworm test passes.
- The exact high-pass cutoff of our build. The 4.8 kHz figure is COMPUTED from typical component values (15 nF disc, 2.2 k ohm input). The actual disc capacitance and the actual adapter input impedance may differ. The real cutoff could be anywhere from about 2 kHz to about 8 kHz. The practical test is: do taps and scratches show up clearly? If yes, the cutoff does not matter for impulse counting.

## How to talk about this sensor on stage

Say this:

- "The phone cannot hear through soil. Nobody's phone can. So we stopped trying to listen through the soil and started listening through the plant."
- "This is a 3 dollar piezo disc clipped to the stem. The plant carries vibrations up from the roots, and the disc turns them into a signal the phone can record."
- "This is the same principle as the Insect Eavesdropper from Emily Bick's lab at UW-Madison, which costs about 120 dollars and has detected 27 pest species. We built the 3 dollar version."
- "We count feeding activity, bites per minute, presence vs absence, and whether treatment is working. We do not claim to name the species from a bite, because the published research says that is not reliable at this scale."
- "The tap test you just saw proves the plant conducts vibration to the phone. The scratch test proves the sensor hears feeding-scale vibrations. The mealworm test is our next experiment." (Only say the last sentence if Test 7 has not yet passed. If it passed, show it.)

Do NOT say this:

- "The phone hears insects underground." (It does not. The sensor hears vibrations through the plant.)
- "We can identify any pest species by its feeding sound." (Mankin 2000, and Bick needed months of labeled data.)
- "This replaces the Insect Eavesdropper." (It does not. Bick's device has a preamp, a proper mount, a classifier, and years of validation. Ours is a 3 dollar proof of the sensing channel.)
- "Our sensor hears rootworms." (Unless Test 7 passed with mealworms, and even then, mealworms are not rootworms. Say "mealworms in soil" if that is what you tested.)
- "The phone hears through soil." (Never. This is the single most important do-not-pitch line in the entire BiteCount project.)

## The research lineage to cite

- Mankin et al. 2000, USDA: the foundational finding that similarly sized insect species cannot be distinguished by feeding sound alone. This is why we count activity, not species.
- Mehrotra, Still, Agrawal, Gibson, Crall, and Bick 2024, bioRxiv 10.1101/2024.09.23.614472: "Eavesdropping on Herbivores: Using contact microphones to quantify plant-insect interactions." The preprint proving contact piezo mics detect feeding on tobacco, potato, and corn, in lab and field.
- Bick, UW-Madison, Insect Eavesdropper, 2022 to present: the device, about 120 dollars, clip plus rubberized pad plus piezo mic, Raspberry Pi recording, free academic license, patent via WARF, startup BugBug with Laurence Still. 27 species, 17 cropping systems, 30 sites, 5 countries. 40 seconds of recording gives 95 percent accuracy for corn rootworm in the lab.
- EDN, "Simple Surface Microphone": the impedance analysis showing a piezo disc needs about 1 M ohm input impedance, and that a 50 k ohm line input creates a 200 Hz high-pass. The basis for our COMPUTED cutoff figures.
- Purdue AD23300, "Building a Contact Microphone": the standard DIY build method (piezo disc, 3.5 mm jack, bottle cap enclosure).
