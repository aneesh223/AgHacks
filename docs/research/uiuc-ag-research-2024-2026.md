# UIUC agriculture research 2024 to 2026: threads BiteCount Auto can piggyback on

Research sweep done Fri Nov 13, 2026, for the Precision and Digital Agriculture Hackathon.
Entry: BiteCount Auto, Automation Challenge 1 (robot localization). The phone hears pests,
pins hotspots on a 3D map, and a robot navigates to each hotspot and sprays only that spot.

How to use this file: name the UIUC work first on stage, then say what BiteCount Auto adds.
The hackathon is hosted by the Center for Digital Agriculture, so the judges work in this
orbit. Showing the team knows the department's own research is worth points by itself.

Labels: PROVED means the number or claim comes from a primary paper, a DOI record, or an
official UIUC page. COMPUTED means we calculated it from a PROVED source. Everything else
is a sourced claim with a link. No em dashes anywhere in this file.

## Thread 1: FRESH under-canopy navigation, the direct Challenge 1 lineage

PI: Girish Chowdhary, professor of Computer Science and Agricultural and Biological
Engineering, co-founder of EarthSense. Group: Field Robotics Engineering and Science Hub
(FRESH), Illinois Autonomous Farm, UIUC.

This is the single most important thread. The FRESH group has spent a decade solving
exactly the problem Challenge 1 asks about: keeping a robot localized under a crop canopy
where GPS fails. BiteCount Auto stands on this stack; it does not replace it.

What they published or built, newest first:

- LeCropFollow, Tommaselli et al., IEEE Robotics and Automation Letters, accepted
  June 11, 2026, arXiv:2606.31941 (submitted June 30, 2026). Latent-space planning with a
  TD-MPC2 model-based RL planner, no GNSS, for unstructured crop fields. PROVED: 2.4x
  reduction in semantic failures compared to keypoint-based methods in plantation gaps.
  Link: https://arxiv.org/abs/2606.31941v1
- AdaCropFollow, Sivakumar et al., IROS 2026. Self-supervised test-time adaptation for
  visual under-canopy navigation, using vision foundation model features. Listed on the
  first author's publication page. Link: https://www.arunnarenthiran.com/
- CROW, Affonso et al., Journal of Intelligent and Robotic Systems 111:28, published
  online Feb 14, 2025, doi 10.1007/s10846-025-02219-2. Self-supervised crop row navigation
  for agricultural fields. Link: https://doi.org/10.1007/s10846-025-02219-2
- CropFollow++, Sivakumar et al., Robotics: Science and Systems 2024, July 15-19, 2024,
  Delft, doi 10.15607/RSS.2024.XX.023. Semantic keypoint navigation, Outstanding Demo Paper
  Award Finalist. PROVED: 13 vs 33 collisions over about 1.9 km field runs each, against
  the earlier CropFollow, in late-season fields with heavy occlusion. PROVED: 25 km total
  deployment on under-canopy cover crop planting robots. Link:
  https://www.roboticsproceedings.org/rss20/p023.html
- Learning to Turn, Sivakumar et al., ICRA@40 2024 extended abstract. Conditional diffusion
  imitation learning for tight row turning between crop rows. Link:
  https://mornik.web.illinois.edu/wp-content/uploads/STFGCOC24.pdf
- Under-canopy SLAM dataset, Cuaran et al., International Journal of Robotics Research
  43(6):739-749, 2024 (online Nov 10, 2023), doi 10.1177/02783649231215372. Stereo RGB,
  IMU, wheel odometry, RTK ground truth, corn and soybean fields over three months of
  growth. This is the public benchmark dataset for the Challenge 1 problem. Link:
  https://doi.org/10.1177/02783649231215372
- Gasparino PhD thesis, April 2025: CropNav, which switches autonomously between LiDAR
  row-following and waypoint tracking when GNSS degrades. Link:
  https://www.ideals.illinois.edu/items/136729
- I-FARM testbed (Illinois Farming and Regenerative Management), PI Chowdhary, April 2022
  to March 2025. The autonomous farm testbed behind much of this work.

How BiteCount Auto connects: FRESH taught the robot to follow rows without GPS. We add
two things they do not claim: a sensor integrity layer that notices when a sensing source
has died, quarantines it, and keeps the robot localized; and an acoustic mission layer
that tells the robot where the pests are so it has somewhere worth navigating to. The
under-canopy SLAM dataset is the public validation context for our localization claims.

Stage line: "The FRESH group at Illinois taught robots to navigate under the canopy
without GPS. We build on their work: our robot notices when a sensor dies and keeps going,
and it navigates to pest hotspots it heard with a phone."

## Thread 2: TerraSentia at industrial scale

DeBruin et al., Communications Biology 8:467, published March 21, 2025,
doi 10.1038/s42003-025-07890-7. Authors from Corteva Agriscience, EarthSense (Champaign),
and UIUC Crop Sciences, with Chowdhary as a co-author. Link:
https://www.nature.com/articles/s42003-025-07890-7

PROVED: field teams used TerraSentia autonomous ground robots to capture multi-sensor data
from 198,249 maize experimental units across 142 research fields in the USA and Canada over
five years, with 3 to 5 robots deployed per year. Computer vision and machine learning
delivered ground-truth validated plant height, ear height, stem diameter, and leaf area
index. The paper states the Challenge 1 problem directly: GNSS does not provide reliable
localization under the canopy even with RTK, so row following needs LiDAR and cameras.

How BiteCount Auto connects: TerraSentia is the proof that a small, cheap under-canopy
robot works at industrial scale. Our phone is the same idea taken one step further down
the cost curve: a sensing and navigation head the farmer already owns. Name EarthSense
first. We are not building a rival robot; TerraSentia is a platform our software could
one day run on.

## Thread 3: Camiletti, hotspot mapping plus the ROI decision

PI: Boris Camiletti, Crop Sciences and Extension. Red crown rot (RCR) in soybeans.

- Sept 16, 2026: the Illinois ACES Land Grant Initiative announced a nearly $2M investment
  across four three-year projects. Camiletti is PI on "Integrating satellite-based disease
  detection and economic decision tools for soybean disease management." The team will
  deliver two tools through the Crop Protection Network: a Disease-Area Estimator that maps
  affected portions of fields, and an ROI Calculator that evaluates treatment decisions from
  disease extent, risk, input costs, crop prices, and expected returns. Link:
  https://aces.illinois.edu/news/college-aces-extension-deepen-research-partnership-2m-investment
- PROVED: RCR is now confirmed in 51 Illinois counties, first reported in Pike County in
  2018 (ACES, Oct 22, 2026). The 2024-2025 Illinois Soybean Checkoff project (PROVED:
  $97,796) paired satellite and drone imagery with field data, and the model identified
  RCR hotspots in commercial fields. Potential yield losses up to 50 percent, per the
  checkoff report.
- 2026 CDA REU project: "Deep Learning for Red Crown Rot Detection in Soybeans"
  (Camiletti). Link: https://digitalag.illinois.edu/education/reu-program/reu-current-projects/

How BiteCount Auto connects: Camiletti's pattern is exactly our decision layer: map the
hotspot, price the treatment, treat only the affected area. Our entry is the acoustic,
pest-side analogue, with a robot that acts on the map instead of a report the farmer
reads. Never present our work as a rival estimator; it is a feeder and a decision layer
in the same pattern.

Stage line: "Professor Camiletti maps disease hotspots from satellites and prices the
treatment. We map pest hotspots from sound, and send the robot to them."

## Thread 4: Driggs-Campbell, robot fleets and graceful degradation

PI: Katie Driggs-Campbell, Electrical and Computer Engineering (Associate Professor from
2025), Human-Centered Autonomy Lab.

- NRI: INT, "Increasing the Level of Autonomy for Agricultural Robots Through Effective
  Interaction and Programming Paradigms." PI Driggs-Campbell, PROVED: $1,200,000,
  USDA/NIFA, Sept 1, 2020 to Aug 31, 2025. The project description names small, low-cost
  under-canopy robot fleets doing mechanical weeding, spot spraying, and cover crop
  planting, with programming tools for fleets, runtime monitoring, and human-robot
  interaction. Link: https://digitalag.illinois.edu/?p=2247
- ICRA 2025: delay-compensated video feeds for outdoor mobile robot teleoperation
  (Chakraborty et al.). Link: https://thehcalab.web.illinois.edu/publications/
- IEEE Robotics and Automation Letters 2025: "Do you know the way? Human-in-the-Loop
  Understanding for Fast Traversability Estimation in Mobile Robotics" (Schreiber and
  Driggs-Campbell).
- 2024 CDA REU project "Dead Ahead!": a user interface that alerts teleoperators when a
  robot heads toward a communications dead zone in a corn field, where video feed delays
  make control dangerous.
- Tool-as-Interface, Conference on Robot Learning 2025, arXiv:2504.04612: learning robot
  policies from ordinary videos of people using tools.

How BiteCount Auto connects: the NRI project literally names spot spraying by small robot
fleets as the goal. Our dispatch queue and task system is the same idea at hackathon
scale. The dead-zone work is the communications analogue of our sensor-degradation story:
the field breaks your assumptions, and the system must degrade gracefully instead of
failing silently.

## Thread 5: VLA and Vision-RAG, the VLM direction CDA is already funding

- Nancy Amato, Professor and Director of the Siebel School of Computing and Data Science,
  2026 CDA REU project: "Camera-based Vision-Language-Action (VLA) models for Ag Robots,"
  co-mentor Aganze Mihigo. Link:
  https://digitalag.illinois.edu/education/reu-program/reu-current-projects/
- Yuxiong Wang, Assistant Professor of Computer Science, 2025 CDA REU project:
  "Vision-RAG Agents: Multimodal AI for Agriculture," co-mentor Liuyu Bian.

How BiteCount Auto connects: the VLM instinct in our entry matches what CDA is already
funding in 2025 and 2026. Our entry can frame a phone VLM call as the perception and
reasoning layer on top of the FRESH navigation stack, and cite Amato's VLA project as the
direction the department is heading. Honest note: the VLA project is a 2026 REU project,
not a published result yet. Cite it as direction, not as evidence.

## Thread 6: John Reid, the host institution's autonomy lineage

John Reid, research professor in Computer Science and Agricultural and Biological
Engineering, executive director of the Center for Digital Agriculture.

- 2026 Cyrus Hall McCormick-Jerome Increase Case Gold Medal, American Society of
  Agricultural and Biological Engineers, presented at the 2026 ASABE Annual International
  Meeting in Indianapolis. The award cites establishing computer vision guidance and
  autonomous systems as foundational technologies that moved agricultural mechanization
  from research into worldwide practice. Link:
  https://aces.illinois.edu/news/john-reid-receives-prestigious-engineering-award
- In the mid-1990s, Reid's team at UIUC with Case IH field-tested some of the earliest
  autonomous tractors for production agriculture at the University of Illinois South Farms.
  He then spent 2001 to 2020 at John Deere, where he was named a John Deere Technical
  Fellow in 2017 and served as Director of Product Technology and Innovation from 2006 to
  2020. He returned to Illinois in 2022. His stated focus now is how automation and
  autonomy can benefit small and medium-sized agricultural enterprises.
- 2024 book chapter: "Autonomous navigation and path planning for agricultural robots,"
  in Advances in agri-food robotics, Burleigh Dodds.
- Campus lead for the NSF Center for Research on Programmable Plant Systems (CROPPS),
  renewed Oct 28, 2026 with a PROVED $22.5M NSF grant for five more years. Link:
  https://www.seedquest.com/news.php?type=news&id_article=172226

How BiteCount Auto connects: the hackathon is hosted by Reid's center. The entry's framing
(a phone-based system for the farm that cannot afford a big-iron retrofit) matches Reid's
stated focus on small and medium enterprises. Name him on the UIUC slide.

## Thread 7: AIFARMS, CropWizard, AI AgriBench

- AIFARMS (AI Institute for Future Agricultural Resilience, Management, and
  Sustainability): PROVED $20M USDA institute, co-directed by Vikram Adve (CDA
  co-director). Four thrusts: autonomy for labor shortages, animal agriculture efficiency
  and welfare, crop environmental resilience, soil health.
- CropWizard: GenAI for agriculture, built on the UIUC.Chat stack. In a 90-day proof of
  concept with Microsoft and Ernst and Young, Bayer reported its agronomy chat tool was
  40 percent more accurate than out-of-the-box ChatGPT, per Tami Craig Schilling (former
  Bayer VP for agronomic digital innovation) on the Illinois Extension Closing Market
  Report, Nov 2025. Link:
  https://extension.illinois.edu/podcasts/closing-market-report/special-transforming-farming-through-ai
- AI AgriBench: a public benchmarking service for ag AI chatbots and advisory tools, led
  by the Center for Digital Agriculture, announced Jan 28, 2026. Link:
  http://digitalag.illinois.edu/category/aifarms/

How BiteCount Auto connects: the decision layer (what to treat, whether it is worth it)
is an AI advisory problem, and AI AgriBench is the department's own answer to "how do you
trust an ag AI." Our honesty slide (PROVED vs COMPUTED labels, grouped splits, stated
limits) is the same trust instinct applied to a robot. Cite AI AgriBench when judges ask
how a farmer should trust the system.

## Thread 8: Acoustic insect sensing, UIUC-adjacent

- buzzdetect, Hearon et al., 2025, Journal of Insect Science, doi 10.1093/jisesa/ieaf104:
  an open-source deep learning tool for automated bioacoustic pollinator monitoring,
  detecting honey bee flight buzzes in audio. First author Luke Hearon did his MS in
  Entomology at UIUC from 2020 to 2023 (advisor Carla Caceres); the buzzdetect work itself
  is from the Ohio State Bee Lab, where he is now a PhD student. Label this carefully: it
  is UIUC-rooted, not UIUC-published. Link: https://doi.org/10.1093/jisesa/ieaf104
- ECE 445 Senior Design, UIUC Grainger: "Actions to Mosquitoes," an undergraduate project
  for a device that detects mosquitoes by wingbeat sound and reacts only when one
  approaches. A course project, not a publication, but it shows acoustic insect detection
  is already a UIUC student idea. Link:
  https://courses.grainger.illinois.edu/ece445zjui/project.asp?id=11956
- Pied Piper (Chet Udell): a vibrational sonic trap for treehoppers using a contact
  microphone, a vibration exciter, and a camera. NOT verified as UIUC work, and Udell's
  affiliation in the source found is not UIUC. Do not present it as UIUC research. It
  belongs on the prior-art slide, not the UIUC slide. Link:
  https://www.chetudell.com/piedpiperinst

How BiteCount Auto connects: bioacoustic insect ID has UIUC roots through Hearon, and our
wingbeat classifier is the same family of methods applied to pest species. Name buzzdetect
on the research slide.

## Thread 9: Small-farm robotics, horseradish and laser weeding

PI: Sunoj Shajahan, Assistant Professor, Agricultural and Biological Engineering. PhD
student Sandesh Poudel.

- 2025 CDA REU project: "Robotic Mechanical Weed Management in Horseradish Farm"
  (Shajahan, co-mentor Poudel).
- 2026 CDA REU project: "Lab Testing of Laser Weeding Prototype and Performance
  Evaluation" (Shajahan).
- Pagadala, Poudel, Rathi, Sunoj, and Reid (2026), Frontiers in Agronomy 8:1777087,
  doi 10.3389/fagro.2026.1777087: evaluation of YOLO-based weed detection models on
  commercial horseradish fields in Southern Illinois. Link:
  https://doi.org/10.3389/fagro.2026.1777087

How BiteCount Auto connects: small specialty-crop farms are exactly where a phone-based
system beats a big-iron retrofit, and the horseradish work is the department's own proof
that small-farm robotics is a live research direction here.

## Thread 10: The need testimony, pest economics and decision context

- iSEE Critical Conversation, March 5-6, 2026, Illini Center Chicago: "Balancing the
  Intended and Unintended Effects of Managing Pests." PROVED: 50 participants from USDA,
  Bayer, Syngenta, Corteva Agriscience, FieldWatch, American Farmland Trust, the Nature
  Conservancy, Nestle, and others. Takeaways in the report: targeted spraying drones
  reduce drift; AI can optimize pesticide choice and timing and prevent excessive use;
  pest management models need updating for modern conditions. Link:
  https://isee.illinois.edu/wp-content/uploads/2026/05/CC-Balancing-Effects-of-Managing-Pests_report_v5.pdf
- David Bullock, Data-Intensive Farm Management (DIFM) project: on-farm experiments plus
  data science for farm management decisions. CDA feature, March 30, 2026. Link:
  http://digitalag.illinois.edu/category/aifarms/

How BiteCount Auto connects: the iSEE conversation is the need testimony. The university
itself convened industry and farmers in March 2026 and concluded targeted application is
the direction. Quote it on the need slide.

## Prior art the judges might name

Name each of these first, before the judges do, with the honest line.

1. CropNav, CropFollow++, CROW, LeCropFollow (FRESH, Chowdhary group): the under-canopy
   navigation canon. Our line: we do not claim a better row follower. We add a sensor
   integrity layer and an acoustic mission layer on top of their stack.
2. TerraSentia and EarthSense: the commercial under-canopy robot, validated at 198,249
   plots. Our line: the phone is a sensing head, not a rival robot. TerraSentia is a
   platform our software could one day run on.
3. John Deere See and Spray and the autonomous tractor: targeted application incumbents,
   from the lineage Reid helped build. Our line: See and Spray is a premium retrofit for
   big iron. Ours is the zero marginal hardware tier for the farm that cannot afford it.
   Never quote an unverified See and Spray price.
4. Camiletti Disease-Area Estimator: the hotspot-map pattern for disease. Our line: same
   pattern, pest side, acoustic sensing, and a robot that acts on the map.
5. A-SPIDS and ASPID (Stevens Institute, DHS-funded): the jar-mode prior art. Piezo
   sensors in an insulated container, 99.4 percent detection at 80 dBA. Already covered in
   docs/research/research-report.md. Our line: validate against their public dataset and
   report the phone vs piezo gap as a result.
6. HumBug (mosquito wingbeat phone app, Sinka et al. 2021): the wingbeat-mode prior art.
   Already covered in docs/research/research-report.md. Our line: name it first; the
   honest novelty is on-device classification plus the decision layer.

## The single strongest piggyback

Thread 1, the FRESH under-canopy navigation lineage, anchored on the under-canopy SLAM
dataset (IJRR 2024) and CropFollow++ (RSS 2024), with LeCropFollow (June 2026) as proof
the line is still moving. Reasons: it is the direct Challenge 1 lineage, it is UIUC, it
is current, the dataset is public and citable, and the differentiation is clean. FRESH
solved row following without GPS. We solve the next failure mode: what the robot does
when a sensor dies mid-row, and where it should go once it knows where it is.

One-slide version for the pitch: "Illinois wrote the book on under-canopy robot
navigation. TerraSentia proved it at 198,249 plots. Camiletti proved hotspot mapping plus
ROI math is how Illinois farmers decide. We put the two together on a phone: hear the
pest, map the hotspot, drive the robot to it even when a sensor dies, spray only that
spot."

## What to say on stage, verbatim

- "The FRESH group at Illinois taught robots to navigate under the canopy without GPS.
  We build on their work."
- "Professor Camiletti maps disease hotspots from satellites and prices the treatment.
  We map pest hotspots from sound, and send the robot to them."
- "TerraSentia proved a small cheap robot works at industrial scale. Our phone is the
  same idea, one step further down the cost curve."

## Sources

- FRESH under-canopy SLAM dataset: https://doi.org/10.1177/02783649231215372
- CropFollow++ RSS 2024: https://www.roboticsproceedings.org/rss20/p023.html
- CROW JIRS 2025: https://doi.org/10.1007/s10846-025-02219-2
- LeCropFollow arXiv 2026: https://arxiv.org/abs/2606.31941v1
- Sivakumar publication page: https://www.arunnarenthiran.com/
- TerraSentia phenotyping, Communications Biology 2025: https://www.nature.com/articles/s42003-025-07890-7
- Siebel news on the phenotyping paper: https://siebelschool.illinois.edu/news/commm%20biology/chowdhary
- Gasparino thesis 2025: https://www.ideals.illinois.edu/items/136729
- Camiletti $2M announcement, Sept 16, 2026: https://aces.illinois.edu/news/college-aces-extension-deepen-research-partnership-2m-investment
- CDA funded projects (NRI, I-FARM, AIFARMS): https://digitalag.illinois.edu/?p=2247
- CDA REU mentors and projects 2024 to 2026: https://digitalag.illinois.edu/education/reu-program/reu-current-projects/
- HCA Lab publications: https://thehcalab.web.illinois.edu/publications/
- Reid ASABE medal, 2026: https://aces.illinois.edu/news/john-reid-receives-prestigious-engineering-award
- CROPPS $22.5M renewal, Oct 28, 2026: https://www.seedquest.com/news.php?type=news&id_article=172226
- CropWizard and AI AgriBench: https://extension.illinois.edu/podcasts/closing-market-report/special-transforming-farming-through-ai
- CDA news archive: http://digitalag.illinois.edu/category/aifarms/
- iSEE pest management report, March 2026: https://isee.illinois.edu/wp-content/uploads/2026/05/CC-Balancing-Effects-of-Managing-Pests_report_v5.pdf
- buzzdetect 2025: https://doi.org/10.1093/jisesa/ieaf104
- Horseradish YOLO paper 2026: https://doi.org/10.3389/fagro.2026.1777087
- Illinois Soybean RCR 2025 findings: https://fieldadvisor.org/wp-content/uploads/2026/07/ISSR-2025-Full.pdf
