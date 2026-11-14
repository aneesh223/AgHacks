# Illinois pest audio: evidence, local training, and limits

## Executive summary

The useful near-term task is insect acoustic activity screening with an explicit
uncertain result. It is not identifying every Illinois crop pest from a phone
recording. Illinois Extension identifies soybean defoliators, aphids, stem
pests, and stink bugs as scouting concerns. Those biological categories do not
establish that a phone can hear a distinctive signal from each species. The
new local module therefore learns generic insect sound versus selected
background sound, using existing labeled recordings and a frozen source split.
Crop-pest species accuracy remains UNMEASURED. [1,2]

The strongest crop-relevant public candidate found is InsectSound1000, which
contains actual microphone recordings of greenhouse pests and beneficials.
Its specialized laboratory recording chain is substantially different from a
phone in an Illinois field. ESC-50 is immediately downloadable and has explicit
original-source folds, so it supports a modest, reproducible local experiment
now. USDA Bug Bytes is useful for examining sensor modality and external
examples, but contact vibration recordings must not be presented as ordinary
phone microphone audio. These datasets answer different questions. [3,4,5]

## Completed local run

The authorized local run has completed. [Frozen settings and validation selection](../../python/pest_audio/models/esc50_local/frozen.json), the [full input manifest](../../python/pest_audio/models/esc50_local/data_manifest.json), and [held-out results](../../python/pest_audio/models/esc50_local/results.json) are retained beside the trained artifacts. Validation selected a fresh CNN, but no operating cutoff satisfied the predeclared precision and support rule. Consequently, the operational threshold is null and inference abstains. The forced classification benchmark is a research result, not a deployment success. The separate [USDA diagnostic](../../python/pest_audio/results/usda_external.json) preserves its source provenance and rejections. Exact metrics belong in the root TRUTH.md evidence ledger.

## Introduction

This review asks which public audio can support a locally trained insect
screen while respecting the agricultural purpose of BiteCount Auto. The
research separates crop relevance, acoustic observability, dataset access,
license, grouping, and field transfer. An agricultural species name alone does
not satisfy the remaining criteria. A clean recording made inside a laboratory
is evidence that a particular instrument captured a signal under those
conditions, not proof of detection at field distance.

The implementation is intentionally independent of the existing mosquito
classifier. It preserves that classifier's source, features, trained weights,
and historical held-out results. It does not change the scored localization
pipeline or interpret an acoustic event as an instruction to treat. All new
benchmark metrics belong in the root evidence ledger with their recording
counts and domain limits. Hardware performance stays UNMEASURED until observed.

## Main analysis

### Illinois crop relevance and the missing species labels

Illinois Extension's soybean guide lists Japanese beetles, bean leaf beetles,
grasshoppers, and green cloverworm among foliage feeders, and discusses aphids,
stem borers, and stink bugs. It describes scouting plant injury and verifying
which insects are still present. Its taxonomy and scouting framework establish
relevance to Illinois crops; they are not an acoustic training corpus. No
Japanese beetle, soybean aphid, bean leaf beetle, or green cloverworm label is
created from the generic insect category in this experiment. [1]

The farmdoc Japanese beetle guidance also grounds decisions in crop injury and
field scouting. The implication for this project is a DESIGN boundary: an
activity score can nominate a recording for a person's review, but cannot
supply pest identity, crop damage, population density, or treatment necessity.
A positive insect screen is deliberately weaker than a verified pest finding.
The model has no dose or application recommendation. [2]

Illinois Extension documents beneficial predators and pollinators as well as
pests. This creates a concrete labeling problem: a flying insect sound might
come from a beneficial insect. A binary insect-presence positive must include
that possibility. Calling every positive a pest would change the meaning of
the training labels without evidence. The user-facing term is consequently
"insect acoustic activity". [6]

### ESC-50: a useful immediate benchmark with restricted scope

ESC-50 is a collection of short environmental recordings manually selected
from Freesound. Its official folds keep excerpts from the same original file
together. The metadata retains filename, fold, category, source file, and take.
That is preferable to randomly splitting overlapping audio windows, which can
put nearly identical acoustics into both training and test sets. [3,7]

The selected positives are `insects` and `crickets`. The selected background
categories are `rain`, `wind`, `engine`, `chainsaw`, `footsteps`, `hand_saw`,
`pouring_water`, and `thunderstorm` (DESIGN selection, fixed before training).
These are proxies for weather, machinery, movement, and water interference.
They are not claimed to be recordings of Illinois farms. In particular,
`engine` does not establish coverage of a particular tractor, and `footsteps`
does not establish coverage of microphone rubbing against a phone case.

The whole ESC-50 dataset is licensed CC BY-NC (PROVED license version: 3.0),
while its ESC-10 subset has a different attribution license. This selection is
not restricted to ESC-10. The run retains the complete license text and
individual source credits, records the upstream commit and every clip hash,
and keeps raw audio out of Git. This is a noncommercial research/demo input;
a commercial use needs a separate rights review and an appropriately licensed
corpus. The repository's software license must not be mistaken for permission
to redistribute the selected source audio under that software license. [8]

### InsectSound1000: actual pest audio, specialized laboratory hardware

InsectSound1000 records insects using a low-noise microphone array in an
anechoic enclosure. The source paper includes crop-relevant greenhouse pests
such as the brown marmorated stink bug, green peach aphid, southern green stink
bug, greenhouse whitefly, and tomato leafminer, alongside beneficial insects.
The authors explicitly warn about recording-day leakage and possible repeated
individuals, and provide a recording-date split procedure. This is a much
better candidate for crop-species training than assigning species names to
ESC's generic insect clips. [4]

Access and modality are separate gates. The OpenAgrar landing pages encountered
a connection security challenge during this review, so no downloaded training
subset from that source is claimed here. The paper's open-access terms do not
by themselves settle each dataset artifact's license; the dataset record must
be checked before acquisition. The much larger source collection also makes
an indiscriminate download inappropriate for this weekend task. [9]

A related primary study compares measurement microphones with MEMS arrays and
links both insect recordings and parallel greenhouse background recordings.
Those matched recordings are attractive for a later device/domain experiment:
noise and insect examples from the same instrument reduce a particularly easy
shortcut in which a classifier recognizes the recorder rather than the insect.
They have not been folded into this run or counted as local training data. [10]

### USDA Bug Bytes: useful evidence of modality differences

Bug Bytes provides an inventory with recording descriptions and credits. The
USDA catalog identifies the release as U.S. Public Domain and points to the
sound archive and inventory. The descriptions distinguish microphones,
accelerometers, piezoelectric sensors, PVDF film, and ultrasonic sensors. The
archive is therefore not a homogeneous phone-audio classification dataset.
The inventory itself was acquired and hashed locally for this review. [5,11]

The critical crop example is brown stink bug calling on a plant: the listed
recordings use an accelerometer. The southern green stink bug example is also
recorded through plant vibration. Relabeling either file as airborne audio
would remove the measurement channel that made the signal observable. The
inventory also includes synthetic psyllid signals, mixed insect/background
examples, and background channels recorded through contact sensors. Those
must stay distinct from measured airborne insect recordings. [12]

The archive can support a separately labeled external diagnostic after its
file IDs are matched to the inventory. It cannot provide balanced Illinois
species performance from isolated demonstration clips. Several excerpts share
an original event or sensor, and some are explicitly shorter segments of
another recording. Grouping those excerpts together is mandatory. The present
model should be expected to miss some feeding and vibration sounds because
its selected positives are primarily insect flight and cricket recordings.

### Larger biodiversity datasets: promising, but not substitute crop labels

InsectSet459 contains acoustic recordings of Orthoptera and Cicadidae from
multiple archives and recording devices (PROVED reported species count: 459).
Its paper discusses source licensing and excludes noncommercial and
no-derivatives material; the associated scripts retain contributor, location,
license, and source identifiers. It is useful for investigating calling
insects and dataset transfer. Its taxonomic scope cannot be silently expanded
to aphids, Japanese beetles, or stink bugs. [13,14]

The iNaturalist Sounds dataset contains broader taxa, including insects, and
uses observation-year partitions. It is weakly labeled: the named species is
associated with the observation, without proving that no other species or
machinery appears in the same recording. The primary release includes source
licenses. The authors' training-code repository is MIT licensed, but that does
not make all underlying audio MIT licensed. Species coverage and original
observation/recordist grouping must be inspected before designing a crop
experiment. No bulk acquisition or pretrained-model claim is made here. [15,16]

## Synthesis and local experimental design

The minimum useful experiment compares a transparent spectral summary baseline
with a small convolutional model. The logistic baseline uses time means and
standard deviations of log-mel energy, with scaling fitted only on training
recordings. The CNN uses the existing WingbeatCNN architecture with newly
initialized binary weights. Reusing architecture does not transfer mosquito
species knowledge, and no existing mosquito checkpoint is loaded.

The feature pass resamples a copy of each waveform to a common rate and builds
a deterministic log-mel representation. Raw downloaded waveforms remain
unchanged. All feature settings, training seeds, device, precision, versions,
and elapsed times are stored with the run. Spectrogram frequency coverage is
chosen for the new insect/background task; it is not copied blindly from the
mosquito feature band. Cached feature data is tied to the input manifest hash.

Official early folds form training, the next fold forms validation, and the
last fold is held out for testing (DESIGN). Model selection and the positive
cutoff use validation only. A frozen file is written before test predictions.
The operating cutoff seeks high validation precision while requiring actual
positive support; if no cutoff satisfies the declared requirement, the
operational classifier abstains. A numerical softmax or logistic output is
called a score, not a calibrated probability or a guarantee of correctness.

There is no training augmentation in this first run. This is a deliberate
simplification with a clear ceiling: the model may be fragile under field
noise. A separate SYNTHETIC diagnostic mixes held-out insect signals with
held-out selected background recordings at predeclared signal-to-noise
settings. The diagnostic retains both source IDs and never feeds mixtures
back into model or threshold selection. Mixtures are derived examples, not
new independent field recordings. Noise-only controls are reported alongside
mixtures so a detector that fires on the added noise cannot appear successful.

Clip results and original-source results answer different questions. The
former describe the released excerpts. The latter average scores within the
original recording ID, so repeated takes do not inflate the number of
independent observations. Neither replaces a site/day/phone-held-out Illinois
field study. Minority positive support and per-class recall matter more than
an attractive overall accuracy obtained by predicting background everywhere.
Forced classification and abstaining operation are therefore reported
separately, including confusion counts and rejected inputs.

## Limitations and counterevidence

This experiment is an offline public-corpus baseline. Its insect category is
broad, its backgrounds are selected proxies, and its source geography and
instruments differ from the intended use. It has no reliable evidence of
absence when insects are inaudible, distant, occluded, out of band, or masked.
A negative result means only that the selected audio did not cross the model's
activity criterion. No sensitivity for specific Illinois crop pests is
measured, and benign insects are not separated from pests.

Relative log-mel normalization removes absolute sound-level information. That
helps compare recordings but prevents distance or abundance inference from
amplitude. A quiet insect and a close loud insect can produce similar
normalized features. Mono conversion also removes spatial evidence. The
model cannot localize a pest, count an infestation, distinguish a beneficial
insect from an agricultural pest, or certify safe autonomous treatment. These
are missing measurements, not pending labels to be supplied by an LLM.

Validation precision on a small curated corpus is not a field false-alarm
rate. The operating prevalence in a field may differ substantially from the
benchmark's class ratio. A threshold chosen here must be frozen before any
future field evaluation and reported as an unvalidated transfer setting.
Using field recordings to adjust the threshold consumes that field set as
validation and requires a new independent test collection.

## Recommendations

Keep this model as a local research tool that can flag an audio segment for
review. Preserve the generic activity label through any later app integration.
Do not display crop species names, pests per plant, or treatment actions from
this model. Keep the historical mosquito model and the new binary screen as
separate artifacts with separate evidence.

The next dataset acquisition should prioritize matched insect and background
recordings from the same microphone chain. InsectSound1000 and its companion
MEMS/background work deserve inspection when their accessible records and
licenses are confirmed. Use original recording date, individual or colony
where known, and recorder identity as grouping units. Download an explicitly
chosen reproducible subset, with sufficient support across independent groups,
instead of taking many windows from a single recording.

Collect phone field data under a written DESIGN protocol: record crop, date,
time, site, weather, microphone model, orientation, distance, gain behavior,
and machinery state; retain raw audio plus independently verified insect and
injury observations. Capture matched negative controls at the same site and
with the same device. Include windy leaves, equipment, handling, speech,
water, and beneficial insects. Keep recording sessions and sites intact when
splitting. Avoid claiming species absence from a silent visual survey or
claiming acoustic presence solely from a distant photo.

Before any phone demonstration, play back recorded examples only when clearly
introduced as recordings, obtain observed microphone behavior on the actual
phone, and keep playback leakage out of live evaluation. Inspect clipping,
automatic gain control, file duration, codec changes, and environmental noise.
A failed or uncertain capture remains uncertain. Human scouting supplies crop
identity and injury context before any treatment decision.

## Bibliography

All sources retrieved during this review. Dates in titles identify the source
edition, not an independently rerun experiment.

[1] University of Illinois Extension. Illinois Soybean Management 2025.
https://extension.illinois.edu/sites/default/files/2026-02/accessibledocuments/illinois-soybean-management.pdf

[2] Nick Seiter, University of Illinois farmdoc. Japanese Beetle Management Guidelines.
https://farmdoc.illinois.edu/field-crop-production/insects/japanese-beetle-management-guidelines.html

[3] Karol J. Piczak. ESC-50 official repository and dataset description.
https://github.com/karolpiczak/ESC-50

[4] Branding et al. InsectSound1000: An insect sound dataset for deep learning based acoustic insect recognition. Scientific Data.
https://doi.org/10.1038/s41597-024-03301-4

[5] USDA ARS, Richard Mankin. Bug Bytes sound library.
https://www.ars.usda.gov/southeast-area/gainesville-fl/cmave/insect-behavior-and-biocontrol-research/people/richard-mankin/sound-library/

[6] University of Illinois Extension. Beneficial Bugs.
https://extension.illinois.edu/insects/beneficial-bugs

[7] Karol J. Piczak. ESC-50 official metadata.
https://raw.githubusercontent.com/karolpiczak/ESC-50/master/meta/esc50.csv

[8] Karol J. Piczak. ESC-50 license and individual credits.
https://raw.githubusercontent.com/karolpiczak/ESC-50/master/LICENSE

[9] Branding et al. Dataset: InsectSound1000, OpenAgrar.
https://doi.org/10.5073/20231024-173119-0

[10] Branding et al. Why we need dedicated insect microphones: A comparison between measurement and MEMS microphone arrays highlights gap in available hardware.
https://pmc.ncbi.nlm.nih.gov/articles/PMC13345237/

[11] USDA ARS. Bug Bytes dataset catalog and public-domain metadata.
https://catalog.data.gov/dataset/bug-bytes-sound-library-stored-product-insect-pest-sounds

[12] USDA ARS. Insect Pest Sounds Inventory, release file.
https://ndownloader.figshare.com/files/44527547

[13] Faiss, Ghani, and Stowell. InsectSet459: an open dataset of insect sounds for bioacoustic machine learning.
https://arxiv.org/abs/2503.15074

[14] Faiss. InsectSet459 curation scripts and metadata provenance.
https://github.com/mariusfaiss/InsectSet459

[15] Chasmai et al. The iNaturalist Sounds Dataset.
https://arxiv.org/abs/2506.00343

[16] Chasmai et al. iNatSounds training repository.
https://github.com/cvl-umass/iNatSounds

## Methodology appendix

Searches covered Illinois Extension crop relevance, official environmental
sound metadata/licenses, agricultural insect microphone datasets, biodiversity
insect archives, USDA insect/background examples, and matched microphone noise
studies. Only primary institutional pages, dataset repositories, source
metadata, and primary papers support claims. Research search snippets were
followed to original sources; failed or challenged download pages are
explicitly distinguished from acquired data. Source credibility is assessed
by role: Extension for crop relevance, dataset creators for artifact and split
claims, and observed local files for acquisition and training evidence.

The implementation is authored through the locally responding Claude CLI,
then reviewed independently by the coordinating agent. The runnable check
covers grouping, input validation, deterministic features, artifact loading,
and refusal to overwrite existing run directories. Dataset acquisition is
reproducible from pinned upstream URLs and hashes. No inference service,
cloud training, physical speaker, or microphone capture is part of this run.
Local training results are recorded with the actual model artifacts and must
be copied into TRUTH.md by the root coordinator before quoting them elsewhere.
