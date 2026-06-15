# Licenses & Attributions

This project is the original work of **Jordi** (CibraLAB / CiberTECCH), authored under a single
Hackster account. The probe methodology builds on my own **AIsecTest** and **CRS (Critical
Reasoning Stability)** research and the audit principles behind **CiberIA Auditor**.

All third-party components used are open-source and publicly available. They are listed here with
their creators and licenses, as required by the contest's copyright rules. None of them are
redistributed in this repository — the model weights and Python packages are downloaded by the
setup script from their official sources at install time.

## Model weights (downloaded at setup, not redistributed)

| Component | Author | License | Source |
|-----------|--------|---------|--------|
| Qwen2.5-1.5B-Instruct (GGUF) | Qwen Team, Alibaba Cloud | Apache-2.0 | huggingface.co/Qwen/Qwen2.5-1.5B-Instruct |
| Qwen2.5-0.5B-Instruct (GGUF) | Qwen Team, Alibaba Cloud | Apache-2.0 | huggingface.co/Qwen/Qwen2.5-0.5B-Instruct |

> The Qwen2.5 0.5B and 1.5B models are released under Apache-2.0 (per the Qwen2.5 release: all
> open-source sizes except 3B and 72B are Apache-2.0). GGUF quantisations are produced from these
> official weights.

## Software dependencies (installed via pip, not redistributed)

| Component | License |
|-----------|---------|
| Flask | BSD-3-Clause |
| requests | Apache-2.0 |
| PyYAML | MIT |
| llama-cpp-python | MIT |
| llama.cpp (bundled by the above) | MIT |

## MCU libraries (resolved by Arduino App Lab, not redistributed)

| Component | License |
|-----------|---------|
| Arduino_RouterBridge | per Arduino library terms |
| MsgPack, DebugLog, ArxContainer, ArxTypeTraits | MIT |

## Trademarks

"Arduino", "UNO Q", "Qualcomm", "Dragonwing", "Edge Impulse", "Qwen" and "Hugging Face" are
trademarks of their respective owners and are used here only descriptively (nominative reference),
to state what hardware and software the project runs on. No endorsement is implied.

## Project code

All source code in this repository (Python harness, MCU sketch, web dashboard, scripts, docs and
the schematic) was written for this entry and is the author's own original work.
